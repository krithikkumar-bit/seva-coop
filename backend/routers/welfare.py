"""Welfare, insurance & e-Shram portability router (Code on Social Security 2020)."""
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from sqlalchemy.orm import Session

from audit import record_audit
from database import get_db
from ratelimit import limiter
import models, schemas, security

router = APIRouter(prefix="/welfare", tags=["welfare"])


def _ensure_welfare(db: Session, worker_user_id: int) -> models.WelfareRecord:
    rec = db.query(models.WelfareRecord).filter_by(worker_id=worker_user_id).first()
    if not rec:
        prof = db.query(models.WorkerProfile).filter_by(user_id=worker_user_id).first()
        rec = models.WelfareRecord(
            worker_id=worker_user_id,
            eshram_id=f"ES-{worker_user_id:06d}",
            insurance_policy_no=f"COOP-INS-{worker_user_id:05d}",
            insurance_status="active" if (prof and prof.verification_status == "verified") else "pending",
            welfare_balance=0.0,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
    return rec


def _serialize(db: Session, rec: models.WelfareRecord) -> dict:
    u = db.get(models.User, rec.worker_id)
    prof = db.query(models.WorkerProfile).filter_by(user_id=rec.worker_id).first()
    soc = prof.society if (prof and prof.society) else None
    return {
        "id": rec.id,
        "worker_id": rec.worker_id,
        "worker_name": u.full_name if u else "Worker",
        "society_name": soc.name if soc else None,
        "skill_level": prof.skill_level if prof else "Certified",
        "eshram_id": rec.eshram_id,
        "insurance_policy_no": rec.insurance_policy_no,
        "insurance_provider": rec.insurance_provider,
        "coverage_amount": rec.coverage_amount,
        "insurance_status": rec.insurance_status,
        "welfare_balance": round(rec.welfare_balance or 0.0, 2),
        "last_contribution_at": rec.last_contribution_at.isoformat() if rec.last_contribution_at else None,
    }


@router.get("/me")
@limiter.limit("60/minute")
def my_welfare(
    request: Request,
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    rec = _ensure_welfare(db, user.id)
    out = _serialize(db, rec)
    entries = (
        db.query(models.LedgerEntry)
        .filter_by(worker_id=user.id)
        .order_by(models.LedgerEntry.created_at.desc())
        .limit(20)
        .all()
    )
    out["recent_contributions"] = [
        {
            "booking_id": e.booking_id,
            "gross_amount": e.gross_amount,
            "worker_wage": e.worker_wage,
            "coop_fee": e.coop_fee,
            "welfare_contribution": e.welfare_contribution,
            "created_at": e.created_at.isoformat(),
        }
        for e in entries
    ]
    return out


@router.put("/me")
@limiter.limit("20/minute")
def update_my_eshram(
    request: Request,
    payload: schemas.WelfareUpdate,
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    """Allow artisan to link/update their e-Shram UAN ID cleanly."""
    rec = _ensure_welfare(db, user.id)
    if payload.eshram_id is not None:
        rec.eshram_id = payload.eshram_id
    record_audit(
        db,
        actor_id=user.id,
        actor_role="worker",
        action="ESHRAM_UPDATED",
        target_type="welfare",
        target_id=rec.id,
        detail="Worker updated e-Shram portability reference",
    )
    db.commit()
    db.refresh(rec)
    return _serialize(db, rec)


@router.get("/records")
@limiter.limit("60/minute")
def all_welfare_records(
    request: Request,
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Federation Admin overview of worker insurance, e-Shram & welfare fund ledger."""
    profs = db.query(models.WorkerProfile).limit(200).all()
    out = []
    for p in profs:
        rec = _ensure_welfare(db, p.user_id)
        out.append(_serialize(db, rec))
    total_pool = round(sum(r["welfare_balance"] for r in out), 2)
    return {"total_welfare_pool": total_pool, "records": out}


@router.put("/{worker_user_id}")
@limiter.limit("30/minute")
def admin_update_welfare(
    request: Request,
    payload: schemas.WelfareUpdate,
    worker_user_id: int = Path(..., ge=1),
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    prof = db.query(models.WorkerProfile).filter_by(user_id=worker_user_id).first()
    if not prof:
        raise HTTPException(404, "Worker profile not found")
    rec = _ensure_welfare(db, worker_user_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)
    record_audit(
        db,
        actor_id=user.id,
        actor_role="admin",
        action="WELFARE_POLICY_UPDATED",
        target_type="welfare",
        target_id=worker_user_id,
        detail=f"status={rec.insurance_status}, policy={rec.insurance_policy_no}",
    )
    db.commit()
    db.refresh(rec)
    return _serialize(db, rec)

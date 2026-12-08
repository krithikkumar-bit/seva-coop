"""Federation & Society Admin router — societies, assisted onboarding, verification, Hungarian batch allocation, fairness evaluation & audit logs."""
import secrets
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from audit import record_audit, verify_hash_chains
from database import get_db
from matching import batch_allocate_pending, evaluate_fairness_vs_nearest, simulate_dispatch
from ratelimit import limiter
import models, schemas, security
from routers.workers import make_gate_pass_code, serialize as worker_serialize
from routers.bookings import booking_dict

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats")
@limiter.limit("60/minute")
def stats(
    request: Request,
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    revenue = float(db.query(func.coalesce(func.sum(models.Payment.amount), 0.0)).scalar() or 0.0)
    wage_sum = float(db.query(func.coalesce(func.sum(models.Payment.worker_wage), 0.0)).scalar() or 0.0)
    coop_sum = float(db.query(func.coalesce(func.sum(models.Payment.coop_fee), 0.0)).scalar() or 0.0)
    welfare_sum = float(db.query(func.coalesce(func.sum(models.Payment.welfare_contribution), 0.0)).scalar() or 0.0)

    return {
        "customers": db.query(models.User).filter_by(role="customer").count(),
        "workers_total": db.query(models.WorkerProfile).count(),
        "workers_verified": db.query(models.WorkerProfile).filter_by(verification_status="verified").count(),
        "workers_pending": db.query(models.WorkerProfile).filter_by(verification_status="pending").count(),
        "societies_count": db.query(models.CooperativeSociety).count(),
        "grievances_open": db.query(models.Grievance).filter(models.Grievance.status != "RESOLVED").count(),
        "bookings_total": db.query(models.Booking).count(),
        "bookings_active": db.query(models.Booking).filter(
            models.Booking.status.in_(["PENDING", "ACCEPTED", "IN_PROGRESS"])
        ).count(),
        "bookings_completed": db.query(models.Booking).filter_by(status="COMPLETED").count(),
        "revenue": round(revenue, 2),
        "coop_fee": round(coop_sum if coop_sum else revenue * 0.05, 2),
        "welfare_fund": round(welfare_sum if welfare_sum else revenue * 0.05, 2),
        "worker_payout": round(wage_sum if wage_sum else revenue * 0.90, 2),
    }


@router.get("/societies")
@limiter.limit("60/minute")
def list_societies(
    request: Request,
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(models.CooperativeSociety).order_by(models.CooperativeSociety.id.asc()).all()
    out = []
    for s in rows:
        out.append({
            "id": s.id,
            "name": s.name,
            "registration_no": s.registration_no,
            "zone": s.zone,
            "city": s.city,
            "contact_phone": s.contact_phone,
            "coop_fee_pct": s.coop_fee_pct,
            "welfare_rate_pct": s.welfare_rate_pct,
            "member_count": db.query(models.WorkerProfile).filter_by(society_id=s.id).count(),
        })
    return out


@router.post("/societies")
@limiter.limit("20/hour")
def create_society(
    request: Request,
    payload: schemas.SocietyCreate,
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(models.CooperativeSociety).filter(
        (models.CooperativeSociety.name == payload.name)
        | (models.CooperativeSociety.registration_no == payload.registration_no)
    ).first():
        raise HTTPException(400, "Society with this name or registration number already exists")
    soc = models.CooperativeSociety(**payload.model_dump())
    db.add(soc)
    db.flush()
    record_audit(
        db, actor_id=user.id, actor_role="admin", action="SOCIETY_CREATED",
        target_type="society", target_id=soc.id, detail=f"{soc.name} ({soc.zone})",
    )
    db.commit()
    db.refresh(soc)
    return {
        "id": soc.id, "name": soc.name, "registration_no": soc.registration_no,
        "zone": soc.zone, "city": soc.city, "contact_phone": soc.contact_phone,
        "coop_fee_pct": soc.coop_fee_pct, "welfare_rate_pct": soc.welfare_rate_pct, "member_count": 0,
    }


@router.get("/workers")
@limiter.limit("60/minute")
def all_workers(
    request: Request,
    status: Optional[str] = Query(default=None, max_length=20),
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    if status and status not in ("pending", "verified", "rejected"):
        raise HTTPException(400, "Invalid status filter — must be pending, verified, or rejected")
    q = db.query(models.WorkerProfile)
    if status:
        q = q.filter_by(verification_status=status)
    return [worker_serialize(p, include_phone=True, include_id_proof=True, include_gate_pass=True) for p in q.limit(500).all()]


@router.post("/workers/onboard")
@limiter.limit("30/hour")
def society_assisted_onboard(
    request: Request,
    payload: schemas.SocietyWorkerOnboard,
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Society-assisted digital inclusion onboarding for cooperative artisans (Slide 2 Goal #4 & Slide 5 #1)."""
    if (
        db.query(models.User).filter(func.lower(models.User.email) == payload.email).first()
        or db.query(models.User).filter(models.User.phone == payload.phone).first()
    ):
        raise HTTPException(400, "An account with this email or phone already exists.")

    allowed = {s.name for s in db.query(models.Service).all()} | schemas.VALID_SKILLS
    for sk in payload.skills:
        if sk not in allowed:
            raise HTTPException(422, f"Invalid skill '{sk}'")

    soc_id = payload.society_id
    if soc_id is not None:
        if not db.get(models.CooperativeSociety, soc_id):
            raise HTTPException(400, "Cooperative society not found")
    else:
        default_soc = db.query(models.CooperativeSociety).first()
        soc_id = default_soc.id if default_soc else None

    new_user = models.User(
        full_name=payload.full_name,
        phone=payload.phone,
        email=payload.email,
        password_hash=security.hash_password(payload.password or secrets.token_urlsafe(16)),
        role="worker",
        language=payload.language,
    )
    db.add(new_user)
    try:
        db.flush()
        prof = models.WorkerProfile(
            user_id=new_user.id,
            society_id=soc_id,
            skills=",".join(payload.skills),
            skill_level=payload.skill_level,
            experience_years=payload.experience_years,
            hourly_rate=payload.hourly_rate,
            address=payload.address,
            zone=payload.zone,
            lat=payload.lat,
            lng=payload.lng,
            id_proof_no=payload.id_proof_no,
            bio=payload.bio,
            verification_status="verified" if payload.auto_verify else "pending",
            gate_pass_code=make_gate_pass_code(new_user.id) if payload.auto_verify else "",
        )
        db.add(prof)
        db.add(models.WelfareRecord(
            worker_id=new_user.id,
            eshram_id=payload.eshram_id or f"ES-{new_user.id:06d}",
            insurance_policy_no=payload.insurance_policy_no or f"COOP-INS-{new_user.id:05d}",
            insurance_status="active" if payload.auto_verify else "pending",
        ))
        record_audit(
            db, actor_id=user.id, actor_role="admin", action="SOCIETY_ASSISTED_ONBOARDING",
            target_type="worker", target_id=new_user.id,
            detail=f"Onboarded {new_user.full_name} ({payload.skill_level}) into society_id={soc_id}",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "Could not onboard artisan — duplicate email or phone.")
    db.refresh(prof)
    return worker_serialize(prof, include_phone=True, include_id_proof=True, include_gate_pass=True)


@router.post("/workers/{profile_id}/verify")
@limiter.limit("60/minute")
def verify_worker(
    request: Request,
    body: schemas.VerifyBody,
    profile_id: int = Path(..., ge=1),
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    p = db.get(models.WorkerProfile, profile_id)
    if not p:
        raise HTTPException(404, "Profile not found")
    p.verification_status = body.status
    if body.status == "verified" and not p.gate_pass_code:
        p.gate_pass_code = make_gate_pass_code(p.user_id)
    elif body.status == "rejected":
        p.gate_pass_code = ""
    if body.skill_level:
        p.skill_level = body.skill_level
    if body.society_id is not None:
        if not db.get(models.CooperativeSociety, body.society_id):
            raise HTTPException(400, "Society not found")
        p.society_id = body.society_id
    wrec = db.query(models.WelfareRecord).filter_by(worker_id=p.user_id).first()
    if wrec and body.status == "verified":
        wrec.insurance_status = "active"
    record_audit(
        db, actor_id=user.id, actor_role="admin", action="WORKER_VERIFICATION_UPDATED",
        target_type="worker_profile", target_id=p.id,
        detail=f"status={p.verification_status}, skill_level={p.skill_level}",
    )
    db.commit()
    return worker_serialize(p, include_phone=True, include_id_proof=True, include_gate_pass=True)


@router.get("/bookings")
@limiter.limit("60/minute")
def all_bookings(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(models.Booking)
        .order_by(models.Booking.created_at.desc())
        .limit(limit)
        .all()
    )
    return [booking_dict(db, b, viewer_role="admin") for b in rows]


@router.post("/batch-allocate")
@limiter.limit("20/minute")
def run_hungarian_batch(
    request: Request,
    unassigned_only: bool = Query(default=True),
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Run optimal Hungarian 1-to-1 batch allocation over pending bookings (Slide 5 #5 & Slide 7 #4)."""
    result = batch_allocate_pending(db, unassigned_only=unassigned_only)
    record_audit(
        db, actor_id=user.id, actor_role="admin", action="HUNGARIAN_BATCH_ALLOCATION",
        target_type="bookings", target_id="batch",
        detail=f"Assigned {result['assigned_count']} of {result['pending_count']} pending jobs",
    )
    db.commit()
    return result


@router.get("/fairness-eval")
@limiter.limit("30/minute")
def fairness_evaluation(
    request: Request,
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Evaluate F-Aware Fair Score + Hungarian against Nearest-Worker Baseline (Slide 3 & Slide 8)."""
    return evaluate_fairness_vs_nearest(db)


@router.post("/simulate-dispatch")
@limiter.limit("30/minute")
def dispatch_simulation(
    request: Request,
    payload: schemas.DispatchSimRequest,
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Run live 2D spatial simulation comparing Nearest-Worker Greedy vs F-Aware + Hungarian."""
    return simulate_dispatch(
        db,
        scenario=payload.scenario,
        num_requests=payload.num_requests,
        zone_filter=payload.zone,
    )


@router.get("/ledger-integrity")
@limiter.limit("30/minute")
def ledger_integrity(
    request: Request,
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Verify unbroken SHA-256 hash links across LedgerEntry and AuditLog tables."""
    return verify_hash_chains(db)


@router.get("/audit-logs")
@limiter.limit("60/minute")
def get_audit_logs(
    request: Request,
    limit: int = Query(default=80, ge=1, le=200),
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(models.AuditLog).order_by(models.AuditLog.id.desc()).limit(limit).all()
    out = []
    for r in rows:
        actor = db.get(models.User, r.actor_id) if r.actor_id else None
        out.append({
            "id": r.id,
            "actor_name": actor.full_name if actor else "System",
            "actor_role": r.actor_role,
            "action": r.action,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "detail": r.detail,
            "prev_hash": r.prev_hash or "",
            "entry_hash": r.entry_hash or "",
            "created_at": r.created_at.isoformat(),
        })
    return out

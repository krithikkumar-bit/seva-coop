"""Grievance redressal router — two-tier workflow (Society -> Federation)."""
import datetime as dt
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from sqlalchemy.orm import Session

from audit import record_audit
from database import get_db
from ratelimit import limiter
import models, schemas, security

router = APIRouter(prefix="/grievances", tags=["grievances"])


def _serialize(db: Session, g: models.Grievance) -> dict:
    raiser = db.get(models.User, g.raised_by_id)
    against = db.get(models.User, g.against_user_id) if g.against_user_id else None
    b = db.get(models.Booking, g.booking_id) if g.booking_id else None
    soc = db.get(models.CooperativeSociety, g.society_id) if g.society_id else None
    return {
        "id": g.id,
        "ticket_code": g.ticket_code,
        "booking_id": g.booking_id,
        "booking_code": b.code if b else None,
        "service_name": b.service.name if b and b.service else None,
        "raised_by_id": g.raised_by_id,
        "raised_by_name": raiser.full_name if raiser else "Member",
        "raised_by_role": raiser.role if raiser else "customer",
        "against_user_id": g.against_user_id,
        "against_name": against.full_name if against else None,
        "society_name": soc.name if soc else None,
        "category": g.category,
        "description": g.description,
        "level": g.level,
        "status": g.status,
        "resolution_note": g.resolution_note,
        "created_at": g.created_at.isoformat(),
        "updated_at": g.updated_at.isoformat(),
    }


@router.post("")
@limiter.limit("20/hour")
def create_grievance(
    request: Request,
    payload: schemas.GrievanceCreate,
    user: models.User = Depends(security.require_roles("customer", "worker", "admin")),
    db: Session = Depends(get_db),
):
    against_id = None
    society_id = None
    if payload.booking_id is not None:
        b = db.get(models.Booking, payload.booking_id)
        if not b:
            raise HTTPException(404, "Booking not found")
        if user.role != "admin" and user.id not in (b.customer_id, b.worker_id):
            raise HTTPException(403, "Not allowed to file a grievance for this booking")
        against_id = b.worker_id if user.id == b.customer_id else b.customer_id
        if b.worker_id:
            prof = db.query(models.WorkerProfile).filter_by(user_id=b.worker_id).first()
            society_id = prof.society_id if prof else None
    elif user.role == "worker":
        prof = db.query(models.WorkerProfile).filter_by(user_id=user.id).first()
        society_id = prof.society_id if prof else None

    g = models.Grievance(
        ticket_code=f"GRV-{uuid.uuid4().hex[:6].upper()}",
        booking_id=payload.booking_id,
        raised_by_id=user.id,
        against_user_id=against_id,
        society_id=society_id,
        category=payload.category,
        description=payload.description,
        level="society",
        status="OPEN",
    )
    db.add(g)
    db.flush()
    record_audit(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="GRIEVANCE_FILED",
        target_type="grievance",
        target_id=g.ticket_code,
        detail=f"Category={g.category}, level=society",
    )
    db.commit()
    db.refresh(g)
    return _serialize(db, g)


@router.get("")
@limiter.limit("60/minute")
def list_grievances(
    request: Request,
    level: Optional[str] = Query(default=None, max_length=20),
    status: Optional[str] = Query(default=None, max_length=20),
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(models.Grievance)
    if user.role != "admin":
        q = q.filter(models.Grievance.raised_by_id == user.id)
    if level in ("society", "federation"):
        q = q.filter(models.Grievance.level == level)
    if status in ("OPEN", "ESCALATED", "RESOLVED"):
        q = q.filter(models.Grievance.status == status)
    rows = q.order_by(models.Grievance.created_at.desc()).limit(100).all()
    return [_serialize(db, g) for g in rows]


@router.post("/{grievance_id}/escalate")
@limiter.limit("30/minute")
def escalate_grievance(
    request: Request,
    body: schemas.GrievanceAction,
    grievance_id: int = Path(..., ge=1),
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    """Escalate unresolved society grievance to Federation Admin level (Slide 5 Step #10)."""
    g = db.get(models.Grievance, grievance_id)
    if not g:
        raise HTTPException(404, "Grievance not found")
    if user.role != "admin" and g.raised_by_id != user.id:
        raise HTTPException(403, "Not allowed")
    if g.status == "RESOLVED":
        raise HTTPException(400, "Resolved grievances cannot be escalated")

    g.level = "federation"
    g.status = "ESCALATED"
    if body.resolution_note:
        g.resolution_note = body.resolution_note
    g.updated_at = dt.datetime.utcnow()
    record_audit(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="GRIEVANCE_ESCALATED_TO_FEDERATION",
        target_type="grievance",
        target_id=g.ticket_code,
        detail=body.resolution_note or "Escalated from society council to federation",
    )
    db.commit()
    return _serialize(db, g)


@router.post("/{grievance_id}/resolve")
@limiter.limit("30/minute")
def resolve_grievance(
    request: Request,
    body: schemas.GrievanceAction,
    grievance_id: int = Path(..., ge=1),
    user: models.User = Depends(security.require_roles("admin")),
    db: Session = Depends(get_db),
):
    g = db.get(models.Grievance, grievance_id)
    if not g:
        raise HTTPException(404, "Grievance not found")
    g.status = "RESOLVED"
    g.resolution_note = body.resolution_note or "Resolved by cooperative committee."
    g.resolved_by_id = user.id
    g.updated_at = dt.datetime.utcnow()
    record_audit(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="GRIEVANCE_RESOLVED",
        target_type="grievance",
        target_id=g.ticket_code,
        detail=g.resolution_note,
    )
    db.commit()
    return _serialize(db, g)

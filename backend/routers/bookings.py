import hmac
import secrets
import uuid
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from audit import record_audit
from database import get_db
from ratelimit import limiter
import models, schemas, security
from matching import rank_workers, best_worker
from routers.workers import serialize as worker_serialize

router = APIRouter(prefix="/bookings", tags=["bookings"])


def _gen_otp() -> str:
    return f"{secrets.randbelow(9000) + 1000}"


def _parse_excluded(raw: str) -> set[int]:
    return {int(x) for x in (raw or "").split(",") if x.strip().isdigit()}


def booking_dict(db, b: models.Booking, viewer_role: str = None):
    cust = db.get(models.User, b.customer_id)
    wrk = db.get(models.User, b.worker_id) if b.worker_id else None
    wrk_prof = (
        db.query(models.WorkerProfile).filter_by(user_id=b.worker_id).first()
        if b.worker_id
        else None
    )
    pay = db.query(models.Payment).filter_by(booking_id=b.id).first()
    cust_rating = db.query(models.Rating).filter_by(booking_id=b.id).first()
    wrk_rating = db.query(models.CustomerRating).filter_by(booking_id=b.id).first()

    show_worker_phone = wrk and b.status in ("ACCEPTED", "IN_PROGRESS", "COMPLETED")
    show_customer_phone = cust and b.status in ("ACCEPTED", "IN_PROGRESS")
    is_customer_or_admin = viewer_role in ("customer", "admin")

    out = {
        "id": b.id,
        "code": b.code,
        "service_id": b.service_id,
        "service_name": b.service.name if b.service else "Service",
        "icon": b.service.icon if b.service else "🛠️",
        "customer_id": b.customer_id,
        "customer_name": cust.full_name if cust else None,
        "customer_phone": cust.phone if show_customer_phone else None,
        "worker_id": b.worker_id,
        "worker_name": wrk.full_name if wrk else None,
        "worker_phone": wrk.phone if show_worker_phone else None,
        "worker_skill_level": wrk_prof.skill_level if wrk_prof else None,
        "worker_society": wrk_prof.society.name if wrk_prof and wrk_prof.society else None,
        "scheduled_at": b.scheduled_at.isoformat(),
        "address": b.address,
        "zone": b.zone or "Central",
        "lat": b.lat,
        "lng": b.lng,
        "notes": b.notes,
        "is_emergency": b.is_emergency,
        "status": b.status,
        "estimated_cost": b.estimated_cost,
        "final_cost": b.final_cost,
        "paid": bool(pay),
        "rated": bool(wrk_rating) if viewer_role == "worker" else bool(cust_rating),
        "customer_rated": bool(cust_rating),
        "worker_rated": bool(wrk_rating),
        "created_at": b.created_at.isoformat(),
    }
    if is_customer_or_admin:
        out["checkin_otp"] = b.checkin_otp
        out["checkout_otp"] = b.checkout_otp
    return out


def get_booking(db, booking_id: int) -> models.Booking:
    b = db.get(models.Booking, booking_id)
    if not b:
        raise HTTPException(404, "Booking not found")
    return b


@router.post("")
@limiter.limit("30/minute")
def create_booking(
    request: Request,
    payload: schemas.BookingCreate,
    user: models.User = Depends(security.require_roles("customer", "admin")),
    db: Session = Depends(get_db),
):
    svc = db.get(models.Service, payload.service_id)
    if not svc:
        raise HTTPException(404, "Service not found")

    when = payload.scheduled_at or (dt.datetime.utcnow() + dt.timedelta(hours=2))
    est = round(svc.base_price * (1.25 if payload.is_emergency else 1.0), 2)
    b = models.Booking(
        code=uuid.uuid4().hex[:8].upper(),
        customer_id=user.id,
        service_id=svc.id,
        scheduled_at=when,
        address=payload.address,
        zone=payload.zone,
        lat=payload.lat,
        lng=payload.lng,
        notes=payload.notes,
        is_emergency=payload.is_emergency,
        checkin_otp=_gen_otp(),
        checkout_otp=_gen_otp(),
        estimated_cost=est,
    )
    if payload.worker_id:
        prof = db.query(models.WorkerProfile).filter_by(user_id=payload.worker_id).first()
        if not prof or prof.verification_status != "verified":
            raise HTTPException(400, "Selected worker is not available")
        if svc.name.lower() not in [s.lower() for s in prof.skills_list]:
            raise HTTPException(400, "Selected worker does not offer this service")
        b.worker_id = payload.worker_id
    else:
        best = best_worker(db, svc.name, payload.lat, payload.lng)
        if best:
            b.worker_id = best.user_id

    db.add(b)
    try:
        db.flush()
        record_audit(
            db,
            actor_id=user.id,
            actor_role=user.role,
            action="BOOKING_CREATED",
            target_type="booking",
            target_id=b.id,
            detail=f"Service={svc.name}, worker_id={b.worker_id}, zone={b.zone}",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Could not create booking, please try again.")
    db.refresh(b)
    return booking_dict(db, b, viewer_role=user.role)


@router.get("/mine")
@limiter.limit("60/minute")
def my_bookings(
    request: Request,
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(models.Booking)
    if user.role == "customer":
        q = q.filter(models.Booking.customer_id == user.id)
    elif user.role == "worker":
        q = q.filter(models.Booking.worker_id == user.id)
    rows = q.order_by(models.Booking.created_at.desc()).limit(200).all()
    return [booking_dict(db, b, viewer_role=user.role) for b in rows]


@router.get("/{booking_id}")
@limiter.limit("60/minute")
def get_one(
    request: Request,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    b = get_booking(db, booking_id)
    if user.role != "admin" and user.id not in (b.customer_id, b.worker_id):
        raise HTTPException(403, "Not allowed")
    return booking_dict(db, b, viewer_role=user.role)


@router.get("/{booking_id}/matches")
@limiter.limit("60/minute")
def matches(
    request: Request,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    b = get_booking(db, booking_id)
    if user.id != b.customer_id and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    excluded = _parse_excluded(b.rejected_worker_ids)
    ranked = rank_workers(
        db,
        b.service.name if b.service else "",
        b.lat,
        b.lng,
        limit=10,
        exclude_worker_ids=excluded,
    )
    return [{"score": s, "distance_km": d, **worker_serialize(p, include_phone=False)} for p, s, d in ranked]


@router.post("/{booking_id}/assign")
@limiter.limit("30/minute")
def assign(
    request: Request,
    body: schemas.AssignBody,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    b = get_booking(db, booking_id)
    if user.id != b.customer_id and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    if b.status != "PENDING":
        raise HTTPException(400, f"Cannot assign in status {b.status}")
    prof = db.query(models.WorkerProfile).filter_by(user_id=body.worker_id).first()
    if not prof or prof.verification_status != "verified":
        raise HTTPException(400, "Worker not available")
    if b.service and b.service.name.lower() not in [s.lower() for s in prof.skills_list]:
        raise HTTPException(400, "Worker does not offer this service")
    b.worker_id = body.worker_id
    record_audit(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="BOOKING_ASSIGNED",
        target_type="booking",
        target_id=b.id,
        detail=f"Assigned worker_id={body.worker_id}",
    )
    db.commit()
    return booking_dict(db, b, viewer_role=user.role)


def _worker_action(db, user, booking_id, allowed_from, to_status=None):
    prof = db.query(models.WorkerProfile).filter_by(user_id=user.id).first()
    if not prof or prof.verification_status != "verified":
        raise HTTPException(403, "Verified worker status required")
    b = get_booking(db, booking_id)
    if b.worker_id != user.id:
        raise HTTPException(403, "Not your job")
    if b.status not in allowed_from:
        raise HTTPException(400, f"Invalid transition from {b.status}")
    if to_status:
        b.status = to_status
    return b


@router.post("/{booking_id}/accept")
@limiter.limit("30/minute")
def accept(
    request: Request,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    b = _worker_action(db, user, booking_id, ["PENDING"], "ACCEPTED")
    if not b.checkin_otp:
        b.checkin_otp = _gen_otp()
    if not b.checkout_otp:
        b.checkout_otp = _gen_otp()
    record_audit(
        db, actor_id=user.id, actor_role="worker", action="BOOKING_ACCEPTED",
        target_type="booking", target_id=b.id, detail="Worker accepted job",
    )
    db.commit()
    return booking_dict(db, b, viewer_role="worker")


@router.post("/{booking_id}/reject")
@limiter.limit("30/minute")
def reject(
    request: Request,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    """Decline job and automatically reassign the next-best verified candidate (Slide 5 Step #6)."""
    b = _worker_action(db, user, booking_id, ["PENDING"])
    excluded = _parse_excluded(b.rejected_worker_ids)
    excluded.add(user.id)
    b.rejected_worker_ids = ",".join(str(x) for x in sorted(excluded))

    svc_name = b.service.name if b.service else ""
    next_best = best_worker(db, svc_name, b.lat, b.lng, exclude_worker_ids=excluded) if svc_name else None
    b.worker_id = next_best.user_id if next_best else None
    b.status = "PENDING"
    record_audit(
        db,
        actor_id=user.id,
        actor_role="worker",
        action="BOOKING_REJECTED_AUTO_REASSIGNED" if next_best else "BOOKING_REJECTED",
        target_type="booking",
        target_id=b.id,
        detail=f"Auto-reassigned to worker_id={b.worker_id}" if next_best else "No fallback candidate available",
    )
    db.commit()
    out = booking_dict(db, b, viewer_role="worker")
    out["reassigned_to_worker_id"] = b.worker_id
    return out


@router.post("/{booking_id}/start")
@limiter.limit("20/minute")
def start(
    request: Request,
    body: schemas.OtpVerifyBody,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    """Check-in using the customer's 4-digit check-in OTP (Slide 5 Step #7)."""
    b = _worker_action(db, user, booking_id, ["ACCEPTED"])
    if not b.checkin_otp or not hmac.compare_digest(body.otp.strip(), b.checkin_otp):
        raise HTTPException(400, "Invalid check-in OTP. Ask the customer for their 4-digit check-in code.")
    b.status = "IN_PROGRESS"
    record_audit(
        db, actor_id=user.id, actor_role="worker", action="JOB_OTP_CHECKIN",
        target_type="booking", target_id=b.id, detail="Verified check-in OTP at doorstep",
    )
    db.commit()
    return booking_dict(db, b, viewer_role="worker")


@router.post("/{booking_id}/complete")
@limiter.limit("20/minute")
def complete(
    request: Request,
    body: schemas.CompleteBody,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    """Check-out using the customer's 4-digit check-out OTP and finalize job bill."""
    b = _worker_action(db, user, booking_id, ["IN_PROGRESS"])
    if not b.checkout_otp or not hmac.compare_digest(body.otp.strip(), b.checkout_otp):
        raise HTTPException(400, "Invalid check-out OTP. Ask the customer for their 4-digit check-out code.")
    if body.final_cost is not None:
        max_allowed = max(round(b.estimated_cost * 5, 2), 10000.0)
        if body.final_cost > max_allowed:
            raise HTTPException(400, f"Final cost cannot exceed ₹{int(max_allowed)}")
        b.final_cost = round(body.final_cost, 2)
    else:
        b.final_cost = b.estimated_cost
    b.status = "COMPLETED"
    prof = db.query(models.WorkerProfile).filter_by(user_id=user.id).first()
    if prof:
        prof.jobs_done += 1
    record_audit(
        db, actor_id=user.id, actor_role="worker", action="JOB_OTP_CHECKOUT",
        target_type="booking", target_id=b.id, detail=f"Final bill={b.final_cost}",
    )
    db.commit()
    return booking_dict(db, b, viewer_role="worker")


@router.post("/{booking_id}/cancel")
@limiter.limit("30/minute")
def cancel(
    request: Request,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    b = get_booking(db, booking_id)
    if user.id != b.customer_id and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    if b.status not in ("PENDING", "ACCEPTED"):
        raise HTTPException(400, f"Cannot cancel in status {b.status}")
    b.status = "CANCELLED"
    record_audit(
        db, actor_id=user.id, actor_role=user.role, action="BOOKING_CANCELLED",
        target_type="booking", target_id=b.id, detail="Booking cancelled",
    )
    db.commit()
    return booking_dict(db, b, viewer_role=user.role)

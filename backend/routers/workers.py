"""Workers router — phone numbers & ID proofs protected from public endpoints, plus verifiable QR gate-pass lookup."""
import hashlib
import hmac
import re
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from sqlalchemy.orm import Session

from database import get_db
from ratelimit import limiter
import models, schemas, security
from matching import rank_workers

router = APIRouter(prefix="/workers", tags=["workers"])
_GATE_PASS_RE = re.compile(r"^SC-(\d{1,8})-([A-F0-9]{10})$")


def make_gate_pass_code(user_id: int) -> str:
    tag = hmac.new(
        security.SECRET_KEY.encode("utf-8"),
        f"gatepass:{int(user_id)}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:10].upper()
    return f"SC-{int(user_id):04d}-{tag}"


def verify_gate_pass_hmac(gate_code: str) -> Optional[int]:
    cleaned = (gate_code or "").strip().upper()
    m = _GATE_PASS_RE.match(cleaned)
    if not m:
        return None
    uid = int(m.group(1))
    expected = make_gate_pass_code(uid)
    if not hmac.compare_digest(expected, cleaned):
        return None
    return uid


def serialize(
    p: models.WorkerProfile,
    score=None,
    dist=None,
    include_phone: bool = False,
    include_id_proof: bool = False,
    include_gate_pass: bool = False,
):
    """Serialize a worker profile. Phone and ID proof are only included for authorized admin/self views."""
    result = {
        "profile_id": p.id,
        "user_id": p.user_id,
        "name": p.user.full_name,
        "skills": p.skills_list,
        "skill_level": p.skill_level or "Certified",
        "society_id": p.society_id,
        "society_name": p.society.name if p.society else None,
        "zone": p.zone or "Central",
        "experience_years": p.experience_years,
        "hourly_rate": p.hourly_rate,
        "bio": p.bio,
        "address": p.address,
        "availability": p.availability,
        "verification_status": p.verification_status,
        "avg_rating": p.avg_rating,
        "jobs_done": p.jobs_done,
        "score": score,
        "distance_km": dist,
    }
    if include_phone:
        result["phone"] = p.user.phone
    if include_id_proof:
        result["id_proof_no"] = p.id_proof_no
    if include_gate_pass:
        result["gate_pass_code"] = p.gate_pass_code or make_gate_pass_code(p.user_id)
    return result


@router.get("")
@limiter.limit("60/minute")
def list_workers(
    request: Request,
    service: Optional[str] = Query(default=None, max_length=100),
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lng: Optional[float] = Query(default=None, ge=-180, le=180),
    db: Session = Depends(get_db),
):
    if service:
        ranked = rank_workers(db, service, lat, lng, limit=50)
        return [serialize(p, s, d) for p, s, d in ranked]
    profs = (
        db.query(models.WorkerProfile)
        .filter_by(verification_status="verified")
        .limit(100)
        .all()
    )
    return [serialize(p) for p in profs]


@router.get("/me")
@limiter.limit("60/minute")
def my_profile(
    request: Request,
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    p = db.query(models.WorkerProfile).filter_by(user_id=user.id).first()
    if not p:
        raise HTTPException(404, "Worker profile not found")
    return serialize(p, include_phone=True, include_id_proof=True, include_gate_pass=True)


@router.put("/me")
@limiter.limit("20/minute")
def update_me(
    request: Request,
    payload: schemas.WorkerUpdate,
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    p = db.query(models.WorkerProfile).filter_by(user_id=user.id).first()
    if not p:
        raise HTTPException(404, "Worker profile not found")
    data = payload.model_dump(exclude_unset=True)
    if isinstance(data.get("skills"), list):
        allowed = {s.name for s in db.query(models.Service).all()} | schemas.VALID_SKILLS
        for sk in data["skills"]:
            if sk not in allowed:
                raise HTTPException(422, f"Invalid skill '{sk}'")
        data["skills"] = ",".join(data["skills"])
    for k, v in data.items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return serialize(p, include_phone=True, include_id_proof=True, include_gate_pass=True)


@router.get("/verify/{gate_code}")
@limiter.limit("60/minute")
def verify_gate_pass(
    request: Request,
    gate_code: str = Path(..., min_length=8, max_length=32),
    db: Session = Depends(get_db),
):
    """Privacy-safe public RWA Gate-Pass QR verification — never exposes phone, email, address, or ID proof."""
    uid = verify_gate_pass_hmac(gate_code)
    if uid is None:
        raise HTTPException(404, "Invalid or unverified artisan gate pass")
    p = (
        db.query(models.WorkerProfile)
        .filter_by(user_id=uid, verification_status="verified")
        .first()
    )
    if not p:
        raise HTTPException(404, "Invalid or unverified artisan gate pass")
    expected_code = p.gate_pass_code or make_gate_pass_code(p.user_id)
    if not hmac.compare_digest(expected_code.upper(), gate_code.strip().upper()):
        raise HTTPException(404, "Gate pass revoked or invalid")
    return {
        "verified": True,
        "gate_pass_code": expected_code,
        "name": p.user.full_name,
        "skill_level": p.skill_level or "Certified",
        "society_name": p.society.name if p.society else "SevaCoop Federated Guild",
        "society_registration_no": p.society.registration_no if p.society else "COOP-FED",
        "zone": p.zone or "Central",
        "skills": p.skills_list,
        "avg_rating": p.avg_rating,
        "jobs_done": p.jobs_done,
        "availability": p.availability,
    }


@router.get("/{user_id}")
@limiter.limit("60/minute")
def public_worker(
    request: Request,
    user_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
):
    """Public verified worker profile — phone number and unverified profiles excluded."""
    p = (
        db.query(models.WorkerProfile)
        .filter_by(user_id=user_id, verification_status="verified")
        .first()
    )
    if not p:
        raise HTTPException(404, "Worker not found")
    return serialize(p)

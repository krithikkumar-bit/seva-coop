"""
Auth router — rate-limited login/register, constant-time bcrypt passwords, revocable JWT tokens.
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from audit import record_audit
from database import get_db
from ratelimit import limiter
import models, schemas, security

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=schemas.Token)
@limiter.limit("10/hour")
def register(request: Request, payload: schemas.WorkerCreate, db: Session = Depends(get_db)):
    if (
        db.query(models.User).filter(func.lower(models.User.email) == payload.email).first()
        or db.query(models.User).filter(models.User.phone == payload.phone).first()
    ):
        raise HTTPException(400, "An account with this email or phone already exists.")

    society_id = payload.society_id
    if payload.role == "worker":
        allowed = {s.name for s in db.query(models.Service).all()} | schemas.VALID_SKILLS
        for sk in payload.skills:
            if sk not in allowed:
                raise HTTPException(422, f"Invalid skill '{sk}'")
        if society_id is not None:
            if not db.get(models.CooperativeSociety, society_id):
                raise HTTPException(400, "Selected cooperative society not found")
        else:
            default_soc = db.query(models.CooperativeSociety).first()
            society_id = default_soc.id if default_soc else None

    user = models.User(
        full_name=payload.full_name,
        phone=payload.phone,
        email=payload.email,
        password_hash=security.hash_password(payload.password),
        role=payload.role,
        language=payload.language,
    )
    db.add(user)
    try:
        db.flush()
        if payload.role == "worker":
            db.add(models.WorkerProfile(
                user_id=user.id,
                society_id=society_id,
                skills=",".join(payload.skills),
                skill_level="Apprentice" if payload.experience_years < 3 else "Certified",
                experience_years=payload.experience_years,
                hourly_rate=payload.hourly_rate,
                address=payload.address,
                zone=payload.zone,
                lat=payload.lat,
                lng=payload.lng,
                id_proof_no=payload.id_proof_no,
                bio=payload.bio,
                verification_status="pending",
            ))
            db.add(models.WelfareRecord(
                worker_id=user.id,
                eshram_id=payload.eshram_id,
                insurance_policy_no=f"COOP-INS-{user.id:05d}",
                insurance_status="pending",
            ))
        record_audit(
            db,
            actor_id=user.id,
            actor_role=user.role,
            action="USER_REGISTERED",
            target_type="user",
            target_id=user.id,
            detail=f"Registered {user.role} account ({user.language})",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "An account with this email or phone already exists.")

    db.refresh(user)
    return {
        "access_token": security.create_token(user.id, user.role),
        "user": schemas.UserOut.model_validate(user),
    }


@router.post("/login", response_model=schemas.Token)
@limiter.limit("5/minute")
@limiter.limit("30/hour")
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    role: Optional[str] = Query(default=None, max_length=20),
    db: Session = Depends(get_db),
):
    email = form.username.strip().lower()[:254]
    user = db.query(models.User).filter(func.lower(models.User.email) == email).first()
    candidate_hash = user.password_hash if user else security.DUMMY_PASSWORD_HASH
    password_ok = security.verify_password(form.password, candidate_hash)
    if not user or not password_ok:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if role and user.role != role:
        role_labels = {"customer": "Customer", "worker": "Artisan", "admin": "Federation Admin"}
        actual_label = role_labels.get(user.role, user.role.title())
        article = "an" if actual_label[0].lower() in "aeiou" else "a"
        raise HTTPException(
            status_code=403,
            detail=f"This account is registered as {article} {actual_label}. Please switch to the {actual_label.upper()} portal node to log in.",
        )
    return {
        "access_token": security.create_token(user.id, user.role),
        "user": schemas.UserOut.model_validate(user),
    }


@router.post("/logout")
@limiter.limit("10/minute")
def logout(
    request: Request,
    token: str = Depends(security.oauth2),
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    security.revoke_token(token, db)
    return {"status": "logged_out"}


@router.get("/me", response_model=schemas.UserOut)
@limiter.limit("60/minute")
def me(request: Request, user: models.User = Depends(security.get_current_user)):
    return user

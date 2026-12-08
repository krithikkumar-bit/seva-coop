import datetime as dt
import hashlib
import hmac
import os
import time

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from audit import next_ledger_hashes, record_audit
from database import get_db
from ratelimit import limiter
import models, schemas, security

try:
    import razorpay
except ImportError:
    razorpay = None

router = APIRouter(prefix="/payments", tags=["payments"])

WORKER_WAGE_PCT = 0.90     # 90% direct payout to worker
COOP_OPS_PCT = 0.05        # 5% cooperative society operational fee
WELFARE_FUND_PCT = 0.05    # 5% worker welfare & social security reserve (total reserve = 10%)

RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
ALLOW_MOCK_PAYMENTS = os.getenv("ALLOW_MOCK_PAYMENTS", "1").strip() == "1"


def is_razorpay_configured() -> bool:
    return bool(
        RAZORPAY_KEY_ID
        and RAZORPAY_KEY_SECRET
        and not RAZORPAY_KEY_ID.startswith("rzp_test_placeholder")
        and razorpay is not None
    )


def _sign_mock_order(order_id: str, booking_id: int, amount_paise: int) -> str:
    msg = f"{order_id}|{booking_id}|{amount_paise}"
    return hmac.new(security.SECRET_KEY.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()


def get_razorpay_client():
    if not is_razorpay_configured():
        return None
    return razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))


def _compute_split(db: Session, b: models.Booking, amount: float) -> tuple[float, float, float, int | None]:
    prof = db.query(models.WorkerProfile).filter_by(user_id=b.worker_id).first() if b.worker_id else None
    soc = prof.society if (prof and prof.society) else None
    coop_pct = soc.coop_fee_pct if soc else COOP_OPS_PCT
    welfare_pct = soc.welfare_rate_pct if soc else WELFARE_FUND_PCT
    wage_pct = max(0.0, 1.0 - coop_pct - welfare_pct)

    worker_wage = round(amount * wage_pct, 2)
    coop_fee = round(amount * coop_pct, 2)
    welfare_contribution = round(amount - worker_wage - coop_fee, 2)
    return worker_wage, coop_fee, welfare_contribution, (soc.id if soc else None)


def _record_ledger_and_welfare(
    db: Session,
    p: models.Payment,
    b: models.Booking,
    society_id: int | None,
    worker_wage: float,
    coop_fee: float,
    welfare_contribution: float,
    actor: models.User,
):
    prev_hash, entry_hash = next_ledger_hashes(
        db,
        payment_id=p.id,
        booking_id=b.id,
        worker_id=b.worker_id,
        society_id=society_id,
        gross_amount=p.amount,
        worker_wage=worker_wage,
        coop_fee=coop_fee,
        welfare_contribution=welfare_contribution,
    )
    db.add(models.LedgerEntry(
        payment_id=p.id,
        booking_id=b.id,
        worker_id=b.worker_id,
        society_id=society_id,
        gross_amount=p.amount,
        worker_wage=worker_wage,
        coop_fee=coop_fee,
        welfare_contribution=welfare_contribution,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    ))
    db.flush()
    if b.worker_id:
        wrec = db.query(models.WelfareRecord).filter_by(worker_id=b.worker_id).first()
        if not wrec:
            wrec = models.WelfareRecord(
                worker_id=b.worker_id,
                insurance_policy_no=f"COOP-INS-{b.worker_id:05d}",
                insurance_status="active",
                welfare_balance=0.0,
            )
            db.add(wrec)
            db.flush()
        wrec.welfare_balance = round((wrec.welfare_balance or 0.0) + welfare_contribution, 2)
        wrec.last_contribution_at = dt.datetime.utcnow()

    record_audit(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="PAYMENT_LEDGER_RECORDED",
        target_type="payment",
        target_id=p.invoice_no,
        detail=f"Gross={p.amount}, wage={worker_wage}, coop={coop_fee}, welfare={welfare_contribution}",
    )


@router.get("/config")
@limiter.limit("60/minute")
def get_payment_config(request: Request):
    configured = is_razorpay_configured()
    return {
        "key_id": RAZORPAY_KEY_ID if configured else "rzp_test_mock_mode",
        "currency": "INR",
        "is_configured": configured,
    }


@router.post("/create-order")
@limiter.limit("20/minute")
def create_order(
    request: Request,
    payload: schemas.RazorpayOrderCreate,
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    b = db.query(models.Booking).filter(models.Booking.id == payload.booking_id).first()
    if not b:
        raise HTTPException(404, "Booking not found")
    if b.customer_id != user.id and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    if b.status != "COMPLETED":
        raise HTTPException(400, "Booking must be completed before payment")
    if db.query(models.Payment).filter_by(booking_id=b.id).first():
        raise HTTPException(400, "Booking has already been paid")

    amount = b.final_cost if b.final_cost is not None else b.estimated_cost
    amount_paise = int(round(amount * 100))

    mock_sig = None
    if is_razorpay_configured():
        try:
            client = get_razorpay_client()
            order = client.order.create(data={
                "amount": amount_paise,
                "currency": "INR",
                "receipt": f"rcpt_{b.code}",
                "notes": {
                    "booking_id": str(b.id),
                    "booking_code": b.code,
                    "service": b.service.name if b.service else "Service",
                },
            })
            order_id = order["id"]
        except Exception:
            raise HTTPException(502, "Payment gateway unavailable. Please try again.")
    else:
        if not ALLOW_MOCK_PAYMENTS:
            raise HTTPException(503, "Online payment gateway is not configured")
        order_id = f"order_mock_{b.id}_{int(time.time())}"
        mock_sig = _sign_mock_order(order_id, b.id, amount_paise)

    res = {
        "order_id": order_id,
        "amount": amount,
        "amount_paise": amount_paise,
        "currency": "INR",
        "key_id": RAZORPAY_KEY_ID if is_razorpay_configured() else "rzp_test_mock_mode",
        "booking_code": b.code,
        "service_name": b.service.name if b.service else "Service",
        "customer_name": user.full_name,
        "customer_email": user.email,
        "customer_phone": user.phone or "",
        "is_mock": not is_razorpay_configured(),
    }
    if mock_sig:
        res["mock_signature"] = mock_sig
    return res


@router.post("/verify")
@limiter.limit("20/minute")
def verify_payment(
    request: Request,
    payload: schemas.RazorpayVerify,
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    b = db.query(models.Booking).filter(models.Booking.id == payload.booking_id).with_for_update().first()
    if not b:
        raise HTTPException(404, "Booking not found")
    if b.customer_id != user.id and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    if b.status != "COMPLETED":
        raise HTTPException(400, "Booking not completed yet")
    if db.query(models.Payment).filter_by(booking_id=b.id).first():
        raise HTTPException(400, "Already paid")

    amount = b.final_cost if b.final_cost is not None else b.estimated_cost
    amount_paise = int(round(amount * 100))

    if is_razorpay_configured():
        msg = f"{payload.razorpay_order_id}|{payload.razorpay_payment_id}"
        expected_sig = hmac.new(
            RAZORPAY_KEY_SECRET.encode("utf-8"),
            msg.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected_sig, payload.razorpay_signature):
            raise HTTPException(400, "Payment verification failed: invalid signature")
    else:
        if not ALLOW_MOCK_PAYMENTS:
            raise HTTPException(503, "Online payment verification requires Razorpay configuration")
        expected_prefix = f"order_mock_{b.id}_"
        if not payload.razorpay_order_id.startswith(expected_prefix):
            raise HTTPException(400, "Invalid mock order reference")
        expected_mock_sig = _sign_mock_order(payload.razorpay_order_id, b.id, amount_paise)
        if not hmac.compare_digest(expected_mock_sig, payload.razorpay_signature):
            raise HTTPException(400, "Mock payment verification failed: invalid signature")

    wage, coop_fee, welfare_contrib, society_id = _compute_split(db, b, amount)
    p = models.Payment(
        booking_id=b.id,
        invoice_no=f"INV-{b.code}",
        amount=amount,
        worker_wage=wage,
        coop_fee=coop_fee,
        welfare_contribution=welfare_contrib,
        method=payload.method or "razorpay",
        transaction_id=payload.razorpay_payment_id,
        status="PAID",
    )
    db.add(p)
    try:
        db.flush()
        _record_ledger_and_welfare(db, p, b, society_id, wage, coop_fee, welfare_contrib, user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "Already paid")
    db.refresh(p)

    return {
        "status": "PAID",
        "invoice_no": p.invoice_no,
        "amount": amount,
        "method": p.method,
        "transaction_id": p.transaction_id,
        "worker_payout": wage,
        "coop_fee": coop_fee,
        "welfare_contribution": welfare_contrib,
    }


@router.post("/pay")
@limiter.limit("20/minute")
def pay(
    request: Request,
    payload: schemas.PayCreate,
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    b = db.query(models.Booking).filter(models.Booking.id == payload.booking_id).with_for_update().first()
    if not b:
        raise HTTPException(404, "Booking not found")
    if b.customer_id != user.id and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    if b.status != "COMPLETED":
        raise HTTPException(400, "Booking not completed yet")
    if db.query(models.Payment).filter_by(booking_id=b.id).first():
        raise HTTPException(400, "Already paid")

    amount = b.final_cost if b.final_cost is not None else b.estimated_cost
    wage, coop_fee, welfare_contrib, society_id = _compute_split(db, b, amount)
    p = models.Payment(
        booking_id=b.id,
        invoice_no=f"INV-{b.code}",
        amount=amount,
        worker_wage=wage,
        coop_fee=coop_fee,
        welfare_contribution=welfare_contrib,
        method=payload.method,
    )
    db.add(p)
    try:
        db.flush()
        _record_ledger_and_welfare(db, p, b, society_id, wage, coop_fee, welfare_contrib, user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "Already paid")
    db.refresh(p)
    return {
        "status": "PAID",
        "invoice_no": p.invoice_no,
        "amount": amount,
        "method": p.method,
        "worker_payout": wage,
        "coop_fee": coop_fee,
        "welfare_contribution": welfare_contrib,
    }


@router.get("/invoice/{booking_id}")
@limiter.limit("60/minute")
def invoice(
    request: Request,
    booking_id: int = Path(..., ge=1),
    user: models.User = Depends(security.get_current_user),
    db: Session = Depends(get_db),
):
    b = db.get(models.Booking, booking_id)
    if not b:
        raise HTTPException(404, "Not found")
    if user.id not in (b.customer_id, b.worker_id) and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    p = db.query(models.Payment).filter_by(booking_id=b.id).first()
    if not p:
        raise HTTPException(404, "Invoice not generated yet")
    wage = p.worker_wage if p.worker_wage else round(p.amount * WORKER_WAGE_PCT, 2)
    coop_fee = p.coop_fee if p.coop_fee else round(p.amount * COOP_OPS_PCT, 2)
    welfare = p.welfare_contribution if p.welfare_contribution else round(p.amount - wage - coop_fee, 2)
    return {
        "invoice_no": p.invoice_no,
        "paid_at": p.paid_at.isoformat(),
        "method": p.method,
        "transaction_id": p.transaction_id,
        "amount": p.amount,
        "worker_payout": wage,
        "coop_fee": coop_fee,
        "welfare_contribution": welfare,
        "booking": {
            "code": b.code,
            "service": b.service.name if b.service else "Service",
            "scheduled_at": b.scheduled_at.isoformat(),
            "customer": (cust.full_name if (cust := db.get(models.User, b.customer_id)) else "Customer"),
            "worker": (wrk.full_name if b.worker_id and (wrk := db.get(models.User, b.worker_id)) else None),
        },
    }


@router.get("/ledger")
@limiter.limit("60/minute")
def ledger(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    user: models.User = Depends(security.require_roles("worker", "admin")),
    db: Session = Depends(get_db),
):
    """Transparent 3-way split payment ledger (wage, coop fee, welfare contribution)."""
    q = db.query(models.LedgerEntry)
    if user.role == "worker":
        q = q.filter(models.LedgerEntry.worker_id == user.id)
    entries = q.order_by(models.LedgerEntry.id.desc()).limit(limit).all()
    out = []
    for e in entries:
        b = db.get(models.Booking, e.booking_id)
        p = db.get(models.Payment, e.payment_id)
        soc = db.get(models.CooperativeSociety, e.society_id) if e.society_id else None
        wrk = db.get(models.User, e.worker_id) if e.worker_id else None
        out.append({
            "id": e.id,
            "invoice_no": p.invoice_no if p else f"INV-{e.booking_id}",
            "booking_code": b.code if b else "",
            "service": b.service.name if b and b.service else "Service",
            "worker_name": wrk.full_name if wrk else None,
            "society_name": soc.name if soc else None,
            "gross_amount": e.gross_amount,
            "worker_wage": e.worker_wage,
            "coop_fee": e.coop_fee,
            "welfare_contribution": e.welfare_contribution,
            "prev_hash": e.prev_hash or "",
            "entry_hash": e.entry_hash or "",
            "created_at": e.created_at.isoformat(),
        })
    return out


@router.get("/worker/earnings")
@limiter.limit("60/minute")
def earnings(
    request: Request,
    user: models.User = Depends(security.require_roles("worker")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(models.Payment, models.Booking)
        .join(models.Booking, models.Payment.booking_id == models.Booking.id)
        .filter(models.Booking.worker_id == user.id)
        .limit(500)
        .all()
    )
    total = sum(p.amount for p, _ in rows)
    total_wage = sum((p.worker_wage or round(p.amount * WORKER_WAGE_PCT, 2)) for p, _ in rows)
    total_coop = sum((p.coop_fee or round(p.amount * COOP_OPS_PCT, 2)) for p, _ in rows)
    total_welfare = sum((p.welfare_contribution or round(p.amount * WELFARE_FUND_PCT, 2)) for p, _ in rows)
    return {
        "total_earned": round(total_wage, 2),
        "gross": round(total, 2),
        "coop_fee": round(total_coop, 2),
        "welfare_contribution": round(total_welfare, 2),
        "paid_jobs": len(rows),
        "items": [
            {
                "invoice_no": p.invoice_no,
                "amount": p.amount,
                "payout": p.worker_wage or round(p.amount * WORKER_WAGE_PCT, 2),
                "coop_fee": p.coop_fee or round(p.amount * COOP_OPS_PCT, 2),
                "welfare_contribution": p.welfare_contribution or round(p.amount * WELFARE_FUND_PCT, 2),
                "service": b.service.name if b.service else "Service",
                "date": p.paid_at.isoformat()[:10],
            }
            for p, b in rows
        ],
    }

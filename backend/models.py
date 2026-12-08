import datetime as dt
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    full_name = Column(String, nullable=False)
    phone = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, nullable=True)
    password_hash = Column(String, nullable=False)
    role = Column(String, default="customer")  # customer | worker | admin
    language = Column(String, default="en")
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class Service(Base):
    __tablename__ = "services"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True)
    name_hi = Column(String, default="")
    icon = Column(String, default="🛠️")
    description = Column(Text, default="")
    base_price = Column(Float, default=299)


class CooperativeSociety(Base):
    __tablename__ = "cooperative_societies"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    registration_no = Column(String, unique=True, nullable=False)
    zone = Column(String, default="Central")  # North | South | East | West | Central
    city = Column(String, default="Bengaluru")
    contact_phone = Column(String, default="")
    coop_fee_pct = Column(Float, default=0.05)       # 5% cooperative operations fee
    welfare_rate_pct = Column(Float, default=0.05)   # 5% worker welfare & social security fund
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class WorkerProfile(Base):
    __tablename__ = "worker_profiles"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)
    user = relationship("User")
    society_id = Column(Integer, ForeignKey("cooperative_societies.id"), nullable=True)
    society = relationship("CooperativeSociety")
    skills = Column(String, default="")  # comma-separated service names
    skill_level = Column(String, default="Certified")  # Apprentice | Certified | Master
    experience_years = Column(Float, default=0)
    hourly_rate = Column(Float, default=300)
    bio = Column(Text, default="")
    address = Column(String, default="")
    zone = Column(String, default="Central")
    lat = Column(Float, default=0.0)
    lng = Column(Float, default=0.0)
    availability = Column(String, default="available")  # available | busy | offline
    verification_status = Column(String, default="pending")  # pending | verified | rejected
    gate_pass_code = Column(String, default="")
    id_proof_no = Column(String, default="")
    rating_sum = Column(Float, default=0.0)
    rating_count = Column(Integer, default=0)
    jobs_done = Column(Integer, default=0)

    @property
    def skills_list(self):
        return [s.strip() for s in (self.skills or "").split(",") if s.strip()]

    @property
    def avg_rating(self):
        return round(self.rating_sum / self.rating_count, 2) if self.rating_count else 0.0


class Booking(Base):
    __tablename__ = "bookings"
    id = Column(Integer, primary_key=True)
    code = Column(String, unique=True)
    customer_id = Column(Integer, ForeignKey("users.id"))
    worker_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    service_id = Column(Integer, ForeignKey("services.id"))
    service = relationship("Service")
    scheduled_at = Column(DateTime)
    address = Column(String)
    zone = Column(String, default="Central")
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    notes = Column(Text, default="")
    is_emergency = Column(Boolean, default=False)
    status = Column(String, default="PENDING")
    # PENDING -> ACCEPTED -> IN_PROGRESS -> COMPLETED / CANCELLED
    checkin_otp = Column(String, default="")
    checkout_otp = Column(String, default="")
    rejected_worker_ids = Column(String, default="")
    estimated_cost = Column(Float, default=0)
    final_cost = Column(Float, nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"), unique=True)
    invoice_no = Column(String, unique=True)
    amount = Column(Float)
    worker_wage = Column(Float, default=0.0)
    coop_fee = Column(Float, default=0.0)
    welfare_contribution = Column(Float, default=0.0)
    method = Column(String, default="upi")  # upi | card | cash | razorpay
    status = Column(String, default="PAID")
    paid_at = Column(DateTime, default=dt.datetime.utcnow)
    transaction_id = Column(String, nullable=True)


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    id = Column(Integer, primary_key=True)
    payment_id = Column(Integer, ForeignKey("payments.id"), unique=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"))
    worker_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    society_id = Column(Integer, ForeignKey("cooperative_societies.id"), nullable=True)
    gross_amount = Column(Float, default=0.0)
    worker_wage = Column(Float, default=0.0)
    coop_fee = Column(Float, default=0.0)
    welfare_contribution = Column(Float, default=0.0)
    prev_hash = Column(String, default="")
    entry_hash = Column(String, default="")
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class WelfareRecord(Base):
    __tablename__ = "welfare_records"
    id = Column(Integer, primary_key=True)
    worker_id = Column(Integer, ForeignKey("users.id"), unique=True)
    eshram_id = Column(String, default="")
    insurance_policy_no = Column(String, default="")
    insurance_provider = Column(String, default="Ayushman Bharat / Co-op Group Policy")
    coverage_amount = Column(Float, default=200000.0)
    insurance_status = Column(String, default="active")  # active | pending | expired
    welfare_balance = Column(Float, default=0.0)
    last_contribution_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class Rating(Base):
    __tablename__ = "ratings"
    id = Column(Integer, primary_key=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"), unique=True)
    customer_id = Column(Integer, ForeignKey("users.id"))
    worker_id = Column(Integer, ForeignKey("users.id"))
    stars = Column(Integer)
    comment = Column(Text, default="")
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class CustomerRating(Base):
    """Two-way rating: worker evaluates household/customer after job completion."""
    __tablename__ = "customer_ratings"
    id = Column(Integer, primary_key=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"), unique=True)
    worker_id = Column(Integer, ForeignKey("users.id"))
    customer_id = Column(Integer, ForeignKey("users.id"))
    stars = Column(Integer)
    comment = Column(Text, default="")
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class Grievance(Base):
    """Two-tier grievance redressal flow: Society -> Federation escalation."""
    __tablename__ = "grievances"
    id = Column(Integer, primary_key=True)
    ticket_code = Column(String, unique=True, nullable=False)
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=True)
    raised_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    against_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    society_id = Column(Integer, ForeignKey("cooperative_societies.id"), nullable=True)
    category = Column(String, default="quality")  # quality | pricing | safety | payout | behaviour | other
    description = Column(Text, nullable=False)
    level = Column(String, default="society")      # society | federation
    status = Column(String, default="OPEN")        # OPEN | ESCALATED | RESOLVED
    resolution_note = Column(Text, default="")
    resolved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)
    updated_at = Column(DateTime, default=dt.datetime.utcnow)


class AuditLog(Base):
    """Immutable audit log for security, verification, OTP visits, payouts & grievances."""
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_role = Column(String, default="system")
    action = Column(String, nullable=False)
    target_type = Column(String, default="")
    target_id = Column(String, default="")
    detail = Column(Text, default="")
    prev_hash = Column(String, default="")
    entry_hash = Column(String, default="")
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"
    jti = Column(String, primary_key=True)
    expires_at = Column(DateTime, nullable=False)

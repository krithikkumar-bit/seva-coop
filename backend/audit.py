"""Audit logging & SHA-256 tamper-evident hash-chaining helpers."""
import datetime as dt
import hashlib
import models

GENESIS_HASH = "0" * 64


def _sha256(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_audit_hash(
    prev_hash: str,
    actor_id,
    actor_role: str,
    action: str,
    target_type: str,
    target_id: str,
    detail: str,
) -> str:
    payload = "|".join([
        prev_hash or GENESIS_HASH,
        str(actor_id if actor_id is not None else "sys"),
        str(actor_role or "system"),
        str(action or ""),
        str(target_type or ""),
        str(target_id or ""),
        str(detail or ""),
    ])
    return _sha256(f"AUDIT|{payload}")


def compute_ledger_hash(
    prev_hash: str,
    payment_id: int,
    booking_id: int,
    worker_id,
    society_id,
    gross_amount: float,
    worker_wage: float,
    coop_fee: float,
    welfare_contribution: float,
) -> str:
    payload = "|".join([
        prev_hash or GENESIS_HASH,
        str(payment_id),
        str(booking_id),
        str(worker_id if worker_id is not None else "none"),
        str(society_id if society_id is not None else "none"),
        f"{float(gross_amount or 0.0):.2f}",
        f"{float(worker_wage or 0.0):.2f}",
        f"{float(coop_fee or 0.0):.2f}",
        f"{float(welfare_contribution or 0.0):.2f}",
    ])
    return _sha256(f"LEDGER|{payload}")


def record_audit(
    db,
    *,
    actor_id=None,
    actor_role: str = "system",
    action: str,
    target_type: str = "",
    target_id="",
    detail: str = "",
):
    prev_row = db.query(models.AuditLog).order_by(models.AuditLog.id.desc()).first()
    prev_hash = (prev_row.entry_hash or GENESIS_HASH) if prev_row else GENESIS_HASH

    act = action[:80]
    role = actor_role or "system"
    ttype = target_type[:40]
    tid = str(target_id)[:60]
    det = (detail or "")[:1000]
    ehash = compute_audit_hash(prev_hash, actor_id, role, act, ttype, tid, det)

    entry = models.AuditLog(
        actor_id=actor_id,
        actor_role=role,
        action=act,
        target_type=ttype,
        target_id=tid,
        detail=det,
        prev_hash=prev_hash,
        entry_hash=ehash,
    )
    db.add(entry)
    db.flush()
    return entry


def next_ledger_hashes(
    db,
    *,
    payment_id: int,
    booking_id: int,
    worker_id,
    society_id,
    gross_amount: float,
    worker_wage: float,
    coop_fee: float,
    welfare_contribution: float,
) -> tuple[str, str]:
    prev_row = db.query(models.LedgerEntry).order_by(models.LedgerEntry.id.desc()).first()
    prev_hash = (prev_row.entry_hash or GENESIS_HASH) if prev_row else GENESIS_HASH
    entry_hash = compute_ledger_hash(
        prev_hash,
        payment_id,
        booking_id,
        worker_id,
        society_id,
        gross_amount,
        worker_wage,
        coop_fee,
        welfare_contribution,
    )
    return prev_hash, entry_hash


def verify_hash_chains(db) -> dict:
    """Verify unbroken SHA-256 hash links across LedgerEntry and AuditLog tables."""
    ledger_rows = db.query(models.LedgerEntry).order_by(models.LedgerEntry.id.asc()).all()
    ledger_broken = []
    expected_prev = GENESIS_HASH
    ledger_head = GENESIS_HASH
    for r in ledger_rows:
        if not r.entry_hash:
            # Pre-chaining historical row before feature activation
            expected_prev = GENESIS_HASH
            continue
        calc = compute_ledger_hash(
            r.prev_hash or GENESIS_HASH,
            r.payment_id,
            r.booking_id,
            r.worker_id,
            r.society_id,
            r.gross_amount,
            r.worker_wage,
            r.coop_fee,
            r.welfare_contribution,
        )
        if r.prev_hash != expected_prev or r.entry_hash != calc:
            ledger_broken.append(r.id)
        expected_prev = r.entry_hash
        ledger_head = r.entry_hash

    audit_rows = db.query(models.AuditLog).order_by(models.AuditLog.id.asc()).all()
    audit_broken = []
    expected_prev_a = GENESIS_HASH
    audit_head = GENESIS_HASH
    for a in audit_rows:
        if not a.entry_hash:
            expected_prev_a = GENESIS_HASH
            continue
        calc_a = compute_audit_hash(
            a.prev_hash or GENESIS_HASH,
            a.actor_id,
            a.actor_role,
            a.action,
            a.target_type,
            a.target_id,
            a.detail,
        )
        if a.prev_hash != expected_prev_a or a.entry_hash != calc_a:
            audit_broken.append(a.id)
        expected_prev_a = a.entry_hash
        audit_head = a.entry_hash

    return {
        "ledger_valid": len(ledger_broken) == 0,
        "ledger_entries_checked": len(ledger_rows),
        "ledger_broken_ids": ledger_broken,
        "ledger_head_hash": ledger_head,
        "audit_valid": len(audit_broken) == 0,
        "audit_entries_checked": len(audit_rows),
        "audit_broken_ids": audit_broken,
        "audit_head_hash": audit_head,
        "checked_at": dt.datetime.utcnow().isoformat(),
    }

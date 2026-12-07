"""Audit logging helper for cooperative governance & security traceability."""
import models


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
    entry = models.AuditLog(
        actor_id=actor_id,
        actor_role=actor_role or "system",
        action=action[:80],
        target_type=target_type[:40],
        target_id=str(target_id)[:60],
        detail=(detail or "")[:1000],
    )
    db.add(entry)
    return entry

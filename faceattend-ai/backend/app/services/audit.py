from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.models import AuditLog, User


def write_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: Optional[str | int] = None,
    actor: Optional[User] = None,
    reason: Optional[str] = None,
    before_state: Optional[dict[str, Any]] = None,
    after_state: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    log = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_email=actor.email if actor else "system",
        actor_role=actor.role.name if actor and actor.role else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        reason=reason,
        before_state=before_state,
        after_state=after_state,
        ip_address=ip_address,
    )
    db.add(log)
    return log

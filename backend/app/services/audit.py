import uuid

from sqlalchemy.orm import Session

from app.models import AuditLog


def record(db: Session, user_id: uuid.UUID, action: str, entity_id: uuid.UUID) -> None:
    """Note who did what. Never pass names, file names or resume content."""
    entity_type = action.split(".")[0]
    db.add(AuditLog(user_id=user_id, action=action, entity_type=entity_type, entity_id=entity_id))

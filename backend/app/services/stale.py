from sqlalchemy import ColumnElement, update
from sqlalchemy.orm import Session

from app.models import MatchResult


def mark_scores(db: Session, which: ColumnElement[bool]) -> None:
    """Remember that something these scores depend on has changed."""
    db.execute(
        update(MatchResult).where(which, MatchResult.is_current).values(is_stale=True),
        execution_options={"synchronize_session": False},
    )

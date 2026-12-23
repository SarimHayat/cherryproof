"""How much each comparison counts, as chosen by the recruiter."""

import uuid
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from talentmatch_nlp.matching import Weights

from app.models import ScoringSettings
from app.services import audit


def get_weights(db: Session, user_id: uuid.UUID) -> Weights:
    saved = db.scalar(select(ScoringSettings).where(ScoringSettings.user_id == user_id))
    if saved is None:
        return Weights()
    return Weights(saved.skills, saved.semantic, saved.experience, saved.tfidf)


def set_weights(db: Session, user_id: uuid.UUID, weights: Weights) -> None:
    values = asdict(weights)
    db.execute(
        insert(ScoringSettings)
        .values(user_id=user_id, **values)
        .on_conflict_do_update(index_elements=["user_id"], set_=values),
        execution_options={"populate_existing": True},
    )
    db.expire_all()
    audit.record(db, user_id, "scoring.changed", user_id)
    db.commit()

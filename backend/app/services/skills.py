from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from talentmatch_nlp.extraction import canonical_skill

from app.models import Skill


def get_or_create(db: Session, names: Iterable[str]) -> list[Skill]:
    """Return one skill per name. "js" and "JavaScript" give the same one."""
    wanted: dict[str, tuple[str, str]] = {}
    for name in names:
        known = canonical_skill(name)
        display, category = (known.name, known.category) if known else (name.strip(), "other")
        wanted.setdefault(display.lower(), (display, category))
    if not wanted:
        return []

    def existing() -> dict[str, Skill]:
        found = db.scalars(select(Skill).where(func.lower(Skill.name).in_(wanted)))
        return {skill.name.lower(): skill for skill in found}

    missing = sorted(set(wanted) - set(existing()))
    if missing:
        rows = [{"name": wanted[key][0], "category": wanted[key][1]} for key in missing]
        # Another request may add the same skill at the same moment. That is fine.
        db.execute(insert(Skill).on_conflict_do_nothing(), rows)
    found = existing()
    return [found[key] for key in wanted]

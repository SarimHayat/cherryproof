"""Counts for the analytics page. Everything is counted from real rows when it is asked for."""

import uuid
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import ColumnElement, cast, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.models import (
    Application,
    Candidate,
    ComponentName,
    Importance,
    Job,
    JobStatus,
    MatchComponent,
    MatchResult,
)
from app.schemas.analytics import (
    ExperienceBand,
    JobApplicants,
    JobCounts,
    MatchingOverview,
    Overview,
    Period,
    ScoreBand,
    SkillCoverage,
)
from app.services import candidates, matching, scoring

SHOWN = 10  # rows in a bar chart. More become hard to compare
BANDS = ((0, 2), (2, 5), (5, 10), (10, None))  # the same as in the candidate filter
MAX_WEEKS, MAX_MONTHS = 14, 24


def overview(db: Session, owner_id: uuid.UUID) -> Overview:
    months = candidates.months_worked_by(db, [Candidate.owner_id == owner_id])
    known = [total / 12 for total in months.values() if total]
    skills = candidates.skill_counts(db, owner_id)
    jobs = _applicants_per_job(db, owner_id)
    unit, trend = _trend(_applications_by_day(db, owner_id), candidates.today())
    return Overview(
        candidates=len(months),
        jobs=JobCounts(**{s.value: sum(job.status == s for job in jobs) for s in JobStatus}),
        applications=sum(job.applicants for job in jobs),
        skills=sorted(skills, key=lambda skill: -skill.candidates)[:SHOWN],
        experience=[
            ExperienceBand(
                from_years=low,
                to_years=high,
                candidates=sum(low <= years and (high is None or years < high) for years in known),
            )
            for low, high in BANDS
        ],
        unknown_experience=len(months) - len(known),
        applicants_per_job=jobs[:SHOWN],
        jobs_not_shown=max(0, len(jobs) - SHOWN),
        period=unit,
        trend=trend,
    )


def _applicants_per_job(db: Session, owner_id: uuid.UUID) -> list[JobApplicants]:
    applicants = func.count(Application.id)
    rows = db.execute(
        select(Job.id, Job.title, Job.status, applicants)
        .outerjoin(Application, Application.job_id == Job.id)
        .where(Job.owner_id == owner_id)
        .group_by(Job.id)
        .order_by(applicants.desc(), func.lower(Job.title), Job.id)
    )
    return [
        JobApplicants(job_id=key, title=title, status=status, applicants=count)
        for key, title, status, count in rows
    ]


def _applications_by_day(db: Session, owner_id: uuid.UUID) -> Counter[date]:
    day = func.date(func.timezone("UTC", Application.applied_at))
    rows = db.execute(
        select(day, func.count()).join(Job).where(Job.owner_id == owner_id).group_by(day)
    )
    return Counter({when: count for when, count in rows})


def _start(unit: str, day: date) -> date:
    if unit == "week":
        return day - timedelta(days=day.weekday())
    return day.replace(day=1) if unit == "month" else day.replace(month=1, day=1)


def _trend(per_day: Counter[date], today: date) -> tuple[str, list[Period]]:
    """Group by week, month or year, depending on how long ago the first one was."""
    if not per_day:
        return "week", []
    first, last = min(per_day), max(*per_day, today)
    if (last - first).days < MAX_WEEKS * 7:
        unit, step = "week", 7
    elif (last - first).days < MAX_MONTHS * 30:
        unit, step = "month", 31
    else:
        unit, step = "year", 366
    totals: Counter[date] = Counter()
    for day, count in per_day.items():
        totals[_start(unit, day)] += count
    periods, start = [], _start(unit, first)
    while start <= last:
        periods.append(Period(start=start, applications=totals[start]))
        start = _start(unit, start + timedelta(days=step))  # the first day of the next period
    return unit, periods


def matching_overview(
    db: Session, owner_id: uuid.UUID, job_id: uuid.UUID | None
) -> MatchingOverview:
    conditions = [Job.owner_id == owner_id, MatchResult.is_current]
    if job_id:
        conditions.append(Job.id == job_id)
    fresh = matching.up_to_date(scoring.get_weights(db, owner_id))
    # Rounded first, so that a score shown as 80% is also counted as 80%.
    band = func.least(func.floor(func.round(MatchResult.final_score * 100) / 10), 9)
    rows = db.execute(
        select(band, func.count(), func.count().filter(~fresh))
        .join(Job, Job.id == MatchResult.job_id)
        .where(*conditions)
        .group_by(band)
    ).all()
    counts = {int(key): count for key, count, _ in rows}
    coverage = _coverage(db, conditions)
    return MatchingOverview(
        scores=sum(counts.values()),
        outdated=sum(old for *_, old in rows),
        distribution=[
            ScoreBand(
                from_percent=n * 10,
                to_percent=100 if n == 9 else n * 10 + 9,
                scores=counts.get(n, 0),
            )
            for n in range(10)
        ],
        coverage=coverage[:SHOWN],
        requirements=len(coverage),
    )


def _coverage(db: Session, conditions: list[ColumnElement[bool]]) -> list[SkillCoverage]:
    """Read from the saved explanations, so it always agrees with what each match page shows."""
    check = func.jsonb_array_elements(MatchComponent.explanation["checks"]).table_valued("value")
    value = cast(check.c.value, JSONB)
    requirement = value["requirement"].astext
    people = func.count(MatchResult.candidate_id.distinct())
    rows = db.execute(
        select(requirement, people.filter(value["found"].astext.is_not(None)), people)
        .select_from(MatchComponent)
        .join(MatchResult, MatchResult.id == MatchComponent.match_result_id)
        .join(Job, Job.id == MatchResult.job_id)
        .join(check, value["importance"].astext == Importance.REQUIRED.value)
        .where(*conditions, MatchComponent.component == ComponentName.SKILLS)
        .group_by(requirement)
    )
    found = [
        SkillCoverage(requirement=name, found=having, candidates=total)
        for name, having, total in rows
    ]
    return sorted(
        found, key=lambda item: (item.found / item.candidates, -item.candidates, item.requirement)
    )

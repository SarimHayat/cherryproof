"""Answers a recruiter's question from stored records.

Every sentence is built here from database rows. Nothing is written by a language model, and each
record in an answer links to the candidate, score or job it comes from.
"""

import math
import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, replace

from cherryproof_nlp.matching.skills import standard_name
from cherryproof_nlp.questions import Question, search_form, understand
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Candidate, ComponentName, Job, MatchResult, WorkExperience
from app.schemas.assistant import (
    Answer,
    AssistantQuestion,
    CandidateSearch,
    Choice,
    Fact,
    Record,
)
from app.schemas.dates import to_partial
from app.schemas.matching import MatchDetail
from app.services import analytics, candidates, matching, scoring
from app.services.question_model import QuestionModel

SHOWN = 10
TOP = 5
COMPARED = 3  # when the question does not name anyone
CHOICES = 10
NOT_PROOF = "“Not found” means the resume does not show it. The person may still have the skill."
NOT_ADVICE = "Scores measure overlap with the job description. They are not hiring recommendations."
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
PARTS = {
    ComponentName.SKILLS: ("Skills", "Which of the job's skills the resume shows."),
    ComponentName.SEMANTIC: ("Meaning", "How close the resume is in meaning, in other words too."),
    ComponentName.EXPERIENCE: ("Experience", "Years in relevant jobs, as far as the skills match."),
    ComponentName.TFIDF: ("Shared words", "How many distinctive words both texts share."),
}


class _Unclear(Exception):  # noqa: N818 (not an error: the recruiter has to choose)
    """The question can only be answered after the recruiter says more."""

    def __init__(self, text: str, choices: Iterable[Choice] = ()):
        super().__init__(text)
        self.text, self.choices = text, list(choices)


@dataclass(frozen=True)
class _Context:
    db: Session
    owner_id: uuid.UUID
    question: Question
    earlier_job: uuid.UUID | None
    earlier_people: tuple[uuid.UUID, ...]


def answer(
    db: Session, owner_id: uuid.UUID, asked: AssistantQuestion, model: QuestionModel | None = None
) -> Answer:
    jobs = db.execute(select(Job.id, Job.title).where(Job.owner_id == owner_id)).all()
    people = db.execute(
        select(Candidate.id, Candidate.full_name).where(Candidate.owner_id == owner_id)
    ).all()
    question = understand(
        asked.question,
        {str(key): title for key, title in jobs},
        {str(key): name or "" for key, name in people},
        [skill.name for skill in candidates.skill_counts(db, owner_id)],
    )
    # Ids of someone else's records, or of deleted ones, are ignored.
    own_jobs, own_people = {key for key, _ in jobs}, {key for key, _ in people}
    context = _Context(
        db,
        owner_id,
        question,
        asked.job_id if asked.job_id in own_jobs else None,
        tuple(dict.fromkeys(key for key in asked.candidate_ids if key in own_people)),
    )
    result = _reply(context)
    if model and _needs_help(question, result):
        db.commit()  # do not keep a transaction open while the model thinks
        if reading := model.read(asked.question, question):
            question = reading
            result = _reply(replace(context, question=question))
            result.read_by_model = True
    if question.ignored and question.intent not in ("unknown", "hiring"):
        result.notes.append(f"I did not use these words: {_quoted(question.ignored)}.")
    # What the conversation is about stays the same until an answer changes it.
    result.job_id = result.job_id or context.earlier_job
    result.candidate_ids = result.candidate_ids or list(context.earlier_people)
    return result


def _needs_help(question: Question, result: Answer) -> bool:
    if question.personal or question.change:
        return False
    guessed = not (question.skills or question.jobs or question.min_years or question.under_years)
    found_nothing = question.intent == "find" and bool(question.words) and not result.records
    return question.intent == "unknown" or (guessed and found_nothing)


def _reply(context: _Context) -> Answer:
    try:
        return _answer(context)
    except _Unclear as unclear:
        return Answer(intent=context.question.intent, text=unclear.text, choices=unclear.choices)


def _answer(context: _Context) -> Answer:
    question = context.question
    if question.change:
        return Answer(
            intent="unknown",
            text="I can only look things up. I cannot change, send or delete anything, "
            "and I do not decide about candidates.",
        )
    if question.personal:
        return Answer(
            intent="unknown",
            text="I do not look for or compare people by age, gender, family, religion, "
            "nationality, health or other personal characteristics. "
            "Ask about skills, experience or a job.",
        )
    if question.intent == "hiring":
        return _hiring(context)
    if question.without:
        skills = _listed(question.skills)
        return Answer(
            intent="find",
            text=f"I can find candidates whose resume shows {skills}, but not those without it.",
            notes=[
                "A skill that is not in a resume may still be there, so that list would mislead."
            ],
        )
    replies = {
        "find": _find,
        "check": _check,
        "compare": _compare,
        "rank": _rank,
        "summarize": _summarize,
        "missing": _missing,
        "explain": _explain,
        "common_skills": _common_skills,
        "jobs": _jobs,
    }
    if question.intent == "unknown":
        return Answer(
            intent="unknown",
            text="I did not understand that. I can find and compare candidates, summarize their "
            "experience, explain scores and show which required skills are often not found. "
            "I cannot see the hiring board.",
        )
    return replies[question.intent](context)


# Which job and which people the question is about


def _job(context: _Context, *, needed: bool = True) -> Job | None:
    keys = [uuid.UUID(key) for key in context.question.jobs]
    if len(keys) > 1:
        if context.earlier_job not in keys:
            raise _Unclear(
                "Several jobs fit that name. Which one do you mean?", _jobs_for(context, keys)
            )
        keys = [context.earlier_job]
    if not keys and needed:
        keys = [context.earlier_job] if context.earlier_job else []
    if keys:
        return context.db.get(Job, keys[0])
    if not needed:
        return None
    choices = _jobs_for(context)
    if not choices:
        raise _Unclear("There are no jobs yet. Add a job first, then ask again.")
    if len(choices) == 1:
        return context.db.get(Job, choices[0].job_id)
    raise _Unclear("Which job do you mean?", choices)


def _jobs_for(context: _Context, keys: list[uuid.UUID] | None = None) -> list[Choice]:
    query = select(Job).where(Job.owner_id == context.owner_id)
    if keys is not None:
        query = query.where(Job.id.in_(keys))
    newest = query.order_by(Job.created_at.desc(), Job.id).limit(CHOICES)
    return [
        Choice(
            label=job.title,
            detail=f"{job.status.value.capitalize()}, added {_day(job.created_at)}",
            job_id=job.id,
        )
        for job in context.db.scalars(newest)
    ]


def _people(context: _Context, *, needed: bool = True) -> list[Candidate]:
    """`needed` asks the recruiter who is meant when the question and conversation do not say."""
    question = context.question
    keys = [uuid.UUID(key) for key in question.people]
    for group in question.unclear_people:
        options = [uuid.UUID(key) for key in group]
        chosen = [key for key in context.earlier_people if key in options]
        if not chosen:
            raise _Unclear(
                "Several candidates have that name. Which one do you mean?",
                _people_to_choose(context, options[:CHOICES]),
            )
        keys.append(chosen[0])
    if not keys and (question.earlier_people or needed):
        keys = list(context.earlier_people)
    if not keys and needed:
        if question.ignored:
            name = " ".join(question.ignored)
            raise _Unclear(
                f"I found no candidate called “{name}”. Write the name as in the profile."
            )
        newest = context.db.scalars(
            select(Candidate.id)
            .where(Candidate.owner_id == context.owner_id)
            .order_by(Candidate.created_at.desc(), Candidate.id)
            .limit(CHOICES)
        ).all()
        if not newest:
            raise _Unclear("There are no candidates yet. Upload resumes first, then ask again.")
        raise _Unclear(
            "Which candidate do you mean? Choose one of the newest, or ask again with a name.",
            _people_to_choose(context, newest),
        )
    return _load(context, keys)


def _names_a_stranger(question: Question) -> bool:
    """A capital letter in a word that was not understood suggests someone who was not found."""
    return any(word[0].isupper() for word in question.ignored)


def _people_to_choose(context: _Context, keys: Iterable[uuid.UUID]) -> list[Choice]:
    return [
        Choice(
            label=about.full_name or "Name not found",
            detail=_position(about.latest_title, about.latest_company),
            candidate_id=about.id,
        )
        for about in map(candidates.summary, _load(context, list(keys)))
    ]


def _load(context: _Context, keys: list[uuid.UUID]) -> list[Candidate]:
    """In the order they were asked for."""
    found = {
        person.id: person
        for person in context.db.scalars(
            select(Candidate)
            .where(Candidate.id.in_(keys), Candidate.owner_id == context.owner_id)
            .options(selectinload(Candidate.skills), selectinload(Candidate.work_experience))
        )
    }
    return [found[key] for key in dict.fromkeys(keys) if key in found]


# Answers


def _find(context: _Context) -> Answer:
    question = context.question
    job = _job(context, needed=False)
    earlier = context.earlier_people if question.earlier_people else ()
    if (
        job
        and not question.applicants
        and not (question.skills or question.words or question.min_years or question.under_years)
    ):
        return _rank(context)  # "find candidates for this job"
    wanted = candidates.Filters(
        text=" ".join(map(search_form, question.words)),
        skills=question.skills,
        min_years=question.min_years,
        under_years=question.under_years,
        job_id=job.id if job and question.applicants else None,
        any_skill=question.any_skill,
        among=earlier or None,
        most_experience=question.most_experience,
    )
    page = candidates.list_page(context.db, context.owner_id, wanted, SHOWN, 0)
    notes = []
    if not page.total and question.words and (question.skills or wanted.by_experience):
        words = _quoted(question.words)
        notes.append(f"Nobody's profile also mentions {words}, so I left that out.")
        question, wanted = replace(question, words=()), replace(wanted, text="")
        page = candidates.list_page(context.db, context.owner_id, wanted, SHOWN, 0)
    asked = _criteria(question, job)
    if question.earlier_people and not earlier:
        notes.append("No candidates were mentioned before this, so I looked at all of them.")
    if question.applicants and not job:
        notes.append("Name a job to see only the people who applied for it.")
    if job and not question.applicants:
        notes.append(
            f"This searches all candidates. Ask who fits best for {job.title} to rank them."
        )
    if question.skills and wanted.by_experience:
        notes.append("Years count all work experience, not only the years with these skills.")
    if page.unknown_experience:
        some = _count(page.unknown_experience, "candidate")
        notes.append(f"{some} left out, because no usable job dates were found.")
    if page.total > len(page.items):
        first = "most experienced" if question.most_experience else "newest"
        notes.append(f"These are the {first} {len(page.items)}.")
    if not page.total and question.skills:
        notes.append(NOT_PROOF)
    scope = "of these candidates" if earlier else "candidates"
    if page.total == 1:
        scope = scope.replace("candidates", "candidate") if not earlier else scope
    people = _load(context, [item.id for item in page.items])
    simple = not (wanted.by_experience or question.any_skill or earlier or question.most_experience)
    return Answer(
        intent="find",
        text=f"{page.total or 'No'} {scope} {asked}".strip() + "."
        if asked
        else f"You have {_count(page.total, 'candidate')}.",
        notes=notes,
        records=[
            _person(
                person, _evidence(person, question.skills) + _roles_with(person, question.words)
            )
            for person in people
        ],
        search=CandidateSearch(q=wanted.text, skills=list(wanted.skills), job_id=wanted.job_id)
        if simple and page.total
        else None,
        job_id=job.id if job else None,
        candidate_ids=[person.id for person in people],
    )


def _criteria(question: Question, job: Job | None) -> str:
    """What was searched for, so that a misunderstanding is easy to see."""
    parts = []
    if question.skills:
        parts.append(f"with {_listed(question.skills, 'or' if question.any_skill else 'and')}")
    if question.min_years is not None and question.under_years is not None:
        parts.append(f"with {question.min_years:g} to {question.under_years:g} years of experience")
    elif question.min_years is not None:
        parts.append(f"with at least {_years(question.min_years)} of experience")
    elif question.under_years is not None:
        parts.append(f"with less than {_years(question.under_years)} of experience")
    if question.words:
        parts.append(f"whose profile mentions {_quoted(question.words)}")
    if question.applicants and job:
        parts.append(f"who applied for {job.title}")
    return ", ".join(parts)


def _check(context: _Context) -> Answer:
    """Does this person have this skill?"""
    people, skills = _people(context), context.question.skills
    records = [_person(person, _evidence(person, skills, missing=True)) for person in people]
    facts = [fact for record in records for fact in record.facts]
    found = sum(fact.found is True for fact in facts)
    if len(facts) == 1:
        verb = "shows" if found else "does not show"
        text = f"The resume of {records[0].title} {verb} {skills[0]}."
    elif len(people) == 1:
        text = f"The resume of {records[0].title} shows {found} of these {len(skills)} skills."
    else:
        having = sum(all(fact.found for fact in record.facts) for record in records)
        text = f"{having} of these {len(people)} candidates have {_listed(skills)}."
    return Answer(
        intent="check",
        text=text,
        notes=[NOT_PROOF] if found < len(facts) else [],
        records=records,
        candidate_ids=[person.id for person in people],
    )


def _rank(context: _Context) -> Answer:
    job = _job(context)
    only = context.question.applicants
    ranking = matching.ranking(context.db, job, TOP, 0, applicants_only=only)
    who = "applicants" if only else "candidates"
    if not ranking.items:
        return Answer(
            intent="rank",
            text=f"There are no scores for {job.title} yet. "
            "Open the job and match candidates first.",
            records=[_job_record(job)],
            job_id=job.id,
        )
    return Answer(
        intent="rank",
        text=f"These {len(ranking.items)} of {ranking.total} scored {who} overlap most "
        f"with {job.title}."
        if ranking.total > 1
        else f"One of your {who} has a score for {job.title}.",
        notes=[NOT_ADVICE, *_to_score(ranking.to_score)],
        records=[
            Record(
                title=item.candidate_name or "Name not found",
                detail=f"{_percent(item.score)} relevant" + (", out of date" * item.is_outdated),
                share=item.score,
                facts=[
                    Fact(
                        text=f"{item.required_skills_found} of {item.required_skills} "
                        "required skills found"
                    )
                ]
                if item.required_skills
                else [],
                candidate_id=item.candidate_id,
                match_id=item.id,
            )
            for item in ranking.items
        ],
        job_id=job.id,
        candidate_ids=[item.candidate_id for item in ranking.items],
    )


def _compare(context: _Context) -> Answer:
    job = _job(context)
    people = _people(context, needed=_names_a_stranger(context.question))
    notes = []
    if len(people) == 1:
        raise _Unclear(f"Who should {people[0].full_name or 'this candidate'} be compared with?")
    if not people:
        best = matching.ranking(
            context.db, job, COMPARED, 0, applicants_only=context.question.applicants
        )
        people = _load(context, [item.candidate_id for item in best.items])
        if len(people) < 2:
            return _rank(context)
        notes.append(f"You named nobody, so these are the {len(people)} highest scores.")
    if len(people) > 4:
        people = people[:4]
        notes.append("Only the first four are compared.")
    compared = matching.compare(context.db, job, people).candidates
    records = []
    for person in compared:
        if person.match:
            records.append(_scored(person.match, _skill_facts(person.match, "required")))
        else:
            records.append(
                Record(
                    title=person.full_name or "Name not found",
                    detail="No up-to-date score. Match candidates for this job first.",
                    candidate_id=person.id,
                )
            )
    scored = [person.match for person in compared if person.match]
    names = _listed([record.title for record in records])
    text = f"{names}, measured on what {job.title} asks for."
    if len(scored) == len(compared):
        first, second = sorted((match.score for match in scored), reverse=True)[:2]
        top = max(scored, key=lambda match: match.score)
        if _percent(first) == _percent(second):
            text = f"For {job.title}, the highest scores are equal: {_percent(first)}."
        else:
            text = (
                f"For {job.title}, {top.candidate_name or 'Name not found'} has the highest score: "
                f"{_percent(first)}, against {_percent(second)} for the next one."
            )
    return Answer(
        intent="compare",
        text=text,
        notes=[*notes, NOT_ADVICE, NOT_PROOF],
        records=records,
        job_id=job.id,
        candidate_ids=[person.id for person in people],
    )


def _summarize(context: _Context) -> Answer:
    people = _people(context, needed=False)
    job = _job(context, needed=False)
    notes = []
    if not people and job:
        best = matching.ranking(context.db, job, COMPARED, 0)
        people = _load(context, [item.candidate_id for item in best.items])
        if not people:
            return _rank(context)
        notes.append(f"You named nobody, so these are the highest scores for {job.title}.")
    people = people or _people(context)
    if len(people) > COMPARED:
        notes.append(f"Only the first {COMPARED} are summarized.")
        people = people[:COMPARED]
    records = []
    for person in people:
        match = _newest_match(context, person, job) if job else None
        if job and not match:
            notes.append(
                f"{_name(person)} has no score for {job.title}, so relevance is not shown."
            )
        records.append(_summary(person, match))
    return Answer(
        intent="summarize",
        text=f"This is what is stored about {_listed([_name(person) for person in people])}."
        if not job
        else f"This is the experience of {_listed([_name(p) for p in people])}, "
        f"with what counts for {job.title}.",
        notes=notes,
        records=records,
        job_id=job.id if job else None,
        candidate_ids=[person.id for person in people],
    )


def _summary(person: Candidate, match: MatchDetail | None) -> Record:
    facts = []
    for role in candidates.newest_first(person.work_experience):
        text = _role(role)
        if match:
            text += _relevance(role, match)
        facts.append(Fact(text=text, quote=_quote(role.evidence, role.title)))
    if not facts:
        facts.append(Fact(text="No jobs were found in this resume."))
    facts += [
        Fact(
            text="Education: "
            + ", ".join(filter(None, (item.degree, item.field_of_study, item.institution))),
        )
        for item in candidates.newest_first(person.education)
    ]
    if skills := sorted((item.skill.name for item in person.skills), key=str.lower):
        facts.append(Fact(text=f"Skills: {', '.join(skills)}"))
    record = _person(person, facts)
    record.match_id = match.id if match else None
    return record


def _relevance(role: WorkExperience, match: MatchDetail) -> str:
    """Whether the matching engine counted this job, and why."""
    for check in match.experience.checks:
        for item in check.roles:
            if (item.title, item.company) == (role.title, role.company) and item.counts:
                share = "Counts in full" if item.counts == 1 else "Counts for half"
                why = "shows" if item.reason == "skill" else "is close to"
                return f". {share}, because it {why} {item.match}"
    return ". Not counted as relevant" if match.experience.checks else ""


def _missing(context: _Context) -> Answer:
    question = context.question
    if question.people or question.unclear_people or question.earlier_people:
        return _explain(context, only_missing=True)
    job = _job(context, needed=False)
    where = f"for {job.title}" if job else "for all your jobs"
    overview = analytics.matching_overview(context.db, context.owner_id, job.id if job else None)
    coverage = overview.coverage
    if question.skills:
        names = {standard_name(name) for name in question.skills}
        coverage = [
            item
            for item in coverage
            if names & {standard_name(part) for part in re.split(r" or |, ", item.requirement)}
        ]
    if not coverage:
        return Answer(
            intent="missing",
            text=f"There are no scored candidates and required skills {where} to count yet.",
            notes=["Match candidates for a job first. This counts the saved results."],
            job_id=job.id if job else None,
        )
    rarest = coverage[0]
    if rarest.found == rarest.candidates:
        text = f"Every scored candidate shows all required skills {where}."
    else:
        text = f"{rarest.requirement} is the required skill that is found least often {where}."
    return Answer(
        intent="missing",
        text=text,
        notes=[NOT_PROOF, f"Counted in {_count(overview.scores, 'saved score')}."],
        records=[
            Record(
                title=item.requirement,
                detail=f"Not found for {item.candidates - item.found} of "
                f"{_count(item.candidates, 'scored candidate')}",
                share=1 - item.found / item.candidates,
            )
            for item in coverage[:TOP]
        ],
        job_id=job.id if job else None,
    )


def _explain(context: _Context, *, only_missing: bool = False) -> Answer:
    question = context.question
    named = question.people or question.unclear_people
    people = _people(context, needed=False)
    stranger = _names_a_stranger(question)
    if not (people or named or question.jobs or stranger or context.earlier_people):
        return _how_scores_work(context)
    people = people or _people(context)
    if len(people) > 1:
        raise _Unclear(
            "Whose score do you mean?", _people_to_choose(context, [person.id for person in people])
        )
    [person] = people
    match = _match_to_explain(context, person)
    missing = [check for check in match.skills.checks if check.found is None]
    required = [check for check in missing if check.importance == "required"]
    about = {"job_id": match.job_id, "candidate_ids": [person.id]}
    if only_missing:
        text = (
            f"{_count(len(required), 'required skill')} for {match.job_title} "
            f"{'was' if len(required) == 1 else 'were'} not found in the resume of {_name(person)}."
        )
        facts = [
            Fact(text=f"{check.requirement} ({check.importance})", found=False) for check in missing
        ]
        return Answer(
            intent="missing", text=text, notes=[NOT_PROOF], records=[_scored(match, facts)], **about
        )
    notes = [NOT_ADVICE]
    if match.is_outdated:
        notes.append("Something has changed since this score was calculated, so it is out of date.")
    return Answer(
        intent="explain",
        text=f"{_name(person)} scores {_percent(match.score)} for {match.job_title}. "
        "The parts below add up to that score.",
        notes=notes,
        records=[_scored(match, []), *_score_parts(match)],
        **about,
    )


def _match_to_explain(context: _Context, person: Candidate) -> MatchDetail:
    job = _job(context, needed=False)
    job_id = job.id if job else context.earlier_job
    if job_id and (match := _newest_match(context, person, context.db.get(Job, job_id))):
        return match
    if job:
        raise _Unclear(f"{_name(person)} has no score for {job.title} yet. Match candidates first.")
    scored = context.db.execute(
        select(MatchResult.id, Job)
        .join(Job)
        .where(MatchResult.candidate_id == person.id, MatchResult.is_current)
        .order_by(MatchResult.created_at.desc(), Job.id)
        .limit(CHOICES)
    ).all()
    if not scored:
        raise _Unclear(f"{_name(person)} has no score yet. Open a job and match candidates first.")
    if len(scored) > 1:
        raise _Unclear(
            f"{_name(person)} has scores for several jobs. Which one do you mean?",
            [Choice(label=found.title, job_id=found.id) for _, found in scored],
        )
    return matching.find(context.db, context.owner_id, scored[0][0])


def _score_parts(match: MatchDetail) -> list[Record]:
    records = []
    for part in match.components:
        if part.score is None or not part.weight:
            continue
        label, about = PARTS[part.name]
        points, most = part.score * part.weight * 100, part.weight * 100
        facts = [Fact(text=about)]
        if part.name == ComponentName.SKILLS:
            facts = _skill_facts(match)
        elif part.name == ComponentName.EXPERIENCE:
            facts = [
                Fact(
                    text=f"{check.requirement}: {check.relevant_years:.1f} relevant years found, "
                    f"{check.needed_years:g} asked"
                )
                for check in match.experience.checks
            ]
            if (share := match.experience.skills_score) is not None and share < 1:
                facts.append(
                    Fact(
                        text=f"The years count for {_percent(share)}: that much of the skills match"
                    )
                )
        elif part.name == ComponentName.SEMANTIC:
            closest = sorted(match.semantic.pairs, key=lambda pair: -pair.similarity)[:2]
            facts += [
                Fact(
                    text=f"{pair.requirement}: {_percent(pair.similarity)} alike", quote=pair.resume
                )
                for pair in closest
                if pair.resume
            ]
        records.append(
            Record(
                title=label,
                detail=f"{points:.1f} of {most:.0f} points",
                share=part.score,
                facts=facts,
                match_id=match.id,
            )
        )
    return records


def _how_scores_work(context: _Context) -> Answer:
    weights = scoring.get_weights(context.db, context.owner_id)
    return Answer(
        intent="explain",
        text="A score is the sum of the parts below, each with its own weight. "
        "Name a candidate and a job to see how their score was calculated.",
        notes=["You can change the weights under Scoring weights.", NOT_ADVICE],
        records=[
            Record(
                title=PARTS[name][0],
                detail=f"{getattr(weights, name.value)}% of the score",
                share=getattr(weights, name.value) / 100,
                facts=[Fact(text=PARTS[name][1])],
            )
            for name in ComponentName
            if getattr(weights, name.value)
        ],
    )


def _hiring(context: _Context) -> Answer:
    """These are not looked up here. An answer from the scores would look like one, and mislead."""
    jobs = context.question.jobs
    return Answer(
        intent="hiring",
        text="I cannot see the hiring board: who you shortlisted, contacted or hired, "
        "their interviews, or your notes. The dashboard shows the interviews of this week "
        "and who to follow up with.",
        notes=["To see whose resume overlaps most with a job, ask who fits best for it."],
        job_id=uuid.UUID(jobs[0]) if len(jobs) == 1 else None,
    )


def _common_skills(context: _Context) -> Answer:
    counts = candidates.skill_counts(context.db, context.owner_id)
    common = sorted(counts, key=lambda skill: -skill.candidates)[:SHOWN]
    if not common:
        return Answer(
            intent="common_skills", text="No candidate has any skills in their profile yet."
        )
    return Answer(
        intent="common_skills",
        text=f"{common[0].name} is the most common skill among your candidates.",
        records=[
            Record(title=skill.name, detail=_count(skill.candidates, "candidate"))
            for skill in common
        ],
    )


def _jobs(context: _Context) -> Answer:
    query = select(Job).where(Job.owner_id == context.owner_id)
    total = context.db.scalar(select(func.count()).select_from(query.subquery()))
    newest = context.db.scalars(query.order_by(Job.created_at.desc(), Job.id).limit(SHOWN))
    return Answer(
        intent="jobs",
        text=f"You have {_count(total, 'job')}.",
        notes=[f"These are the newest {SHOWN}."] if total > SHOWN else [],
        records=[_job_record(job) for job in newest],
    )


# Building blocks


def _newest_match(context: _Context, person: Candidate, job: Job) -> MatchDetail | None:
    match_id = context.db.scalar(
        select(MatchResult.id).where(
            MatchResult.job_id == job.id,
            MatchResult.candidate_id == person.id,
            MatchResult.is_current,
        )
    )
    return matching.find(context.db, context.owner_id, match_id) if match_id else None


def _person(person: Candidate, facts: list[Fact]) -> Record:
    about = candidates.summary(person)
    worked = "Experience unknown"
    if about.total_months:
        worked = f"{'About ' * about.total_is_approximate}{_months(about.total_months)} worked"
    position = _position(about.latest_title, about.latest_company)
    return Record(
        title=_name(person),
        detail=". ".join(filter(None, (position, about.location, worked))),
        facts=facts,
        candidate_id=person.id,
    )


def _evidence(person: Candidate, skills: Iterable[str], *, missing: bool = False) -> list[Fact]:
    """The line of the resume that shows each skill."""
    held = {standard_name(item.skill.name): item for item in person.skills}
    facts = []
    for name in skills:
        if item := held.get(standard_name(name)):
            by_hand = "" if item.evidence else " (added by hand)"
            facts.append(
                Fact(text=f"{name}{by_hand}", quote=_quote(item.evidence, name), found=True)
            )
        elif missing:
            facts.append(Fact(text=name, found=False))
    return facts


def _roles_with(person: Candidate, words: Iterable[str]) -> list[Fact]:
    wanted = [search_form(word).lower() for word in words]
    return [
        Fact(text=_role(role), quote=_quote(role.evidence, role.title))
        for role in candidates.newest_first(person.work_experience)
        if any(word in f"{role.title} {role.company}".lower() for word in wanted)
    ]


def _skill_facts(match: MatchDetail, importance: str | None = None) -> list[Fact]:
    return [
        Fact(
            text=check.requirement
            + (f" (found {check.found})" if check.found not in (None, check.requirement) else "")
            + ("" if importance else f", {check.importance}"),
            quote=_quote(check.evidence, check.found),
            found=check.found is not None,
        )
        for check in match.skills.checks
        if importance in (None, check.importance)
    ]


def _scored(match: MatchDetail, facts: list[Fact]) -> Record:
    return Record(
        title=match.candidate_name or "Name not found",
        detail=f"{_percent(match.score)} relevant to {match.job_title}",
        share=match.score,
        facts=facts,
        candidate_id=match.candidate_id,
        match_id=match.id,
    )


def _job_record(job: Job) -> Record:
    return Record(title=job.title, detail=job.status.value.capitalize(), job_id=job.id)


def _to_score(count: int) -> list[str]:
    if not count:
        return []
    return [
        f"{_count(count, 'candidate')} without an up-to-date score. Match again to include them."
    ]


def _name(person: Candidate) -> str:
    return person.full_name or "Name not found"


def _position(title: str | None, company: str | None) -> str | None:
    return ", ".join(filter(None, (title, company))) or None


def _role(role: WorkExperience) -> str:
    start = _month(to_partial(role.start_date, role.date_precision))
    end = "present" if role.is_current else _month(to_partial(role.end_date, role.date_precision))
    period = " to ".join(filter(None, (start, end)))
    return ", ".join(filter(None, (role.title, role.company, period)))


def _quote(evidence: str | None, already_shown: str | None) -> str | None:
    """A quote that only repeats the text next to it adds nothing."""
    return None if evidence == already_shown else evidence


def _percent(share: float) -> str:
    return f"{math.floor(share * 100 + 0.5)}%"  # rounds halves up, as the screens do


def _count(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


def _years(years: float) -> str:
    return f"{years:g} year{'' if years == 1 else 's'}"


def _months(months: int) -> str:
    years, rest = divmod(months, 12)
    return " ".join(
        _count(number, word) for number, word in ((years, "year"), (rest, "month")) if number
    )


def _month(value: str | None) -> str | None:
    if not value or "-" not in value:
        return value
    year, month = value.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def _day(moment) -> str:
    return f"{moment.day} {MONTHS[moment.month - 1]} {moment.year}"


def _quoted(words: Iterable[str]) -> str:
    return _listed([f"“{word}”" for word in words])


def _listed(items: Iterable[str], word: str = "and") -> str:
    *first, last = items
    return f"{', '.join(first)} {word} {last}" if first else last

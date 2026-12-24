from alembic import command
from app.models import Base
from sqlalchemy import CheckConstraint, inspect, text

from .conftest import alembic_config

EXPECTED_TABLES = {
    "users", "refresh_tokens", "audit_logs", "jobs", "job_requirements",
    "job_requirement_skills", "candidates",
    "resumes", "skills", "skill_aliases", "candidate_skills", "education", "work_experience",
    "applications", "candidate_decisions", "hiring_progress", "hiring_entries",
    "embeddings", "match_results", "match_components", "scoring_settings",
    "message_texts",
}  # fmt: skip


def test_all_planned_tables_exist(engine):
    assert set(inspect(engine).get_table_names()) - {"alembic_version"} == EXPECTED_TABLES


def test_migrations_run_down_and_up_again(engine):
    with engine.connect() as connection, connection.begin() as transaction:
        config = alembic_config(connection)
        command.downgrade(config, "base")
        assert set(inspect(connection).get_table_names()) <= {"alembic_version"}
        command.upgrade(config, "head")
        assert set(inspect(connection).get_table_names()) >= EXPECTED_TABLES
        transaction.rollback()


def test_models_and_migrations_agree(engine):
    with engine.connect() as connection:
        command.check(alembic_config(connection))  # raises if a migration is missing


def test_every_check_constraint_is_in_the_database(engine):
    # Checked by name separately, in case autogenerate overlooks CHECK constraints.
    expected = {
        str(constraint.name)
        for table in Base.metadata.tables.values()
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    with engine.connect() as connection:
        actual = set(
            connection.scalars(text("SELECT conname FROM pg_constraint WHERE contype = 'c'"))
        )
    assert len(expected) > 10
    assert expected <= actual


def test_every_foreign_key_is_indexed(engine):
    # Without an index, each delete or join scans the whole child table.
    inspector = inspect(engine)
    missing = []
    for table in EXPECTED_TABLES:
        leading = {index["column_names"][0] for index in inspector.get_indexes(table)}
        leading.add(inspector.get_pk_constraint(table)["constrained_columns"][0])
        for key in inspector.get_foreign_keys(table):
            if key["constrained_columns"][0] not in leading:
                missing.append((table, key["constrained_columns"]))
    assert missing == []


def test_a_requirement_keeps_its_skill_when_alternatives_are_introduced(engine):
    with engine.connect() as connection, connection.begin() as transaction:
        config = alembic_config(connection)
        command.downgrade(config, "0002")
        for statement in (
            "INSERT INTO users (id, email, password_hash, full_name) "
            "VALUES (gen_random_uuid(), 'a@example.com', 'x', 'Ana')",
            "INSERT INTO skills (id, name, category) VALUES (gen_random_uuid(), 'SQL', 'database')",
            "INSERT INTO jobs (id, owner_id, title, description, status) "
            "SELECT gen_random_uuid(), id, 'Analyst', 'SQL', 'draft' FROM users",
            "INSERT INTO job_requirements (id, job_id, kind, importance, text, skill_id, source) "
            "SELECT gen_random_uuid(), jobs.id, 'skill', 'required', 'SQL', skills.id, 'extracted' "
            "FROM jobs, skills",
        ):
            connection.execute(text(statement))
        names = text(
            "SELECT skills.name FROM job_requirement_skills JOIN skills ON skills.id = skill_id"
        )
        command.upgrade(config, "head")
        assert connection.scalars(names).all() == ["SQL"]
        command.downgrade(config, "0002")
        old = text("SELECT count(*) FROM job_requirements WHERE skill_id IS NOT NULL")
        assert connection.scalar(old) == 1
        transaction.rollback()

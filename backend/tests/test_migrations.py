from alembic import command
from app.models import Base
from sqlalchemy import CheckConstraint, inspect, text

from .conftest import alembic_config

EXPECTED_TABLES = {
    "users", "refresh_tokens", "audit_logs", "jobs", "job_requirements", "candidates",
    "resumes", "skills", "skill_aliases", "candidate_skills", "education", "work_experience",
    "applications", "embeddings", "match_results", "match_components",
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
        for key in inspector.get_foreign_keys(table):
            if key["constrained_columns"][0] not in leading:
                missing.append((table, key["constrained_columns"]))
    assert missing == []

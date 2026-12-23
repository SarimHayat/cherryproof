"""The NLP engine must stay usable without the web app, for notebooks and evaluation."""

import ast
from pathlib import Path

import talentmatch_nlp

FORBIDDEN = {"app", "alembic", "fastapi", "psycopg", "sqlalchemy"}


def imported_packages(source: str) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


def test_checker_notices_a_forbidden_import():
    source = "def f():\n    from sqlalchemy.orm import Session\n    import app.models"
    assert imported_packages(source) & FORBIDDEN == {"sqlalchemy", "app"}


def test_nlp_engine_does_not_depend_on_the_web_app():
    files = list(Path(talentmatch_nlp.__file__).parent.rglob("*.py"))
    assert files
    offenders = {
        str(file): found
        for file in files
        if (found := imported_packages(file.read_text("utf-8")) & FORBIDDEN)
    }
    assert offenders == {}

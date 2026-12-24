"""The wording of messages to candidates."""

import pytest
from app.models import AuditLog, MessageKind, MessageText
from sqlalchemy import func, select

from .helpers import sign_in

URL = "/api/v1/settings/messages"
OWN = {"subject": "Come and meet us", "body": "Hi [Name],\n\nCan you come on [Interview time]?"}


def texts(client, headers):
    response = client.get(URL, headers=headers)
    assert response.status_code == 200, response.text
    return {message["kind"]: message for message in response.json()["messages"]}


def save(client, headers, kind="interview", status=200, **changes):
    response = client.put(f"{URL}/{kind}", headers=headers, json=OWN | changes)
    assert response.status_code == status, response.text
    return response.json()


@pytest.fixture
def ana(client):
    return sign_in(client)


def test_every_kind_has_a_text_from_the_start(client, db, ana):
    found = texts(client, ana)
    assert list(found) == [kind.value for kind in MessageKind]
    for message in found.values():
        assert message["original"] == {key: message[key] for key in ("subject", "body")}
        assert "[Job]" in message["subject"]
        assert message["body"].startswith("Hello [Name],\n\n")
        assert message["body"].endswith("Kind regards,\n[My name]")
    # Only the text for a planned interview can count on a date.
    assert [kind for kind in found if "[Interview time]" in found[kind]["body"]] == ["interview"]
    assert db.scalar(select(func.count()).select_from(MessageText)) == 0


def test_a_changed_text_stays_changed(client, db, ana):
    before = texts(client, ana)
    save(client, ana, subject="Older")
    saved = save(client, ana)
    assert {key: saved[key] for key in OWN} == OWN
    assert saved["original"] == before["interview"]["original"]
    assert texts(client, ana) == before | {"interview": saved}
    assert db.scalar(select(func.count()).select_from(MessageText)) == 1
    logged = select(func.count()).where(AuditLog.action == "messages.changed")
    assert db.scalar(logged) == 2


def test_texts_belong_to_one_recruiter(client, ana):
    before = texts(client, ana)
    ben = sign_in(client, "ben@example.com")
    save(client, ben)
    assert texts(client, ana) == before
    assert texts(client, ben)["interview"]["subject"] == OWN["subject"]


def test_text_pasted_from_elsewhere_is_kept_as_it_is(client, ana):
    # A hard space from a website, a joined emoji and a Persian word with an invisible joiner.
    body = "Hello\u00a0[Name] \U0001f469\u200d\U0001f4bb\n\n\u0645\u06cc\u200c\u0634\u0648\u062f"
    assert save(client, ana, body=body)["body"] == body


@pytest.mark.parametrize(
    "changes",
    [
        {"subject": " "},
        {"subject": "Two\nlines"},
        {"subject": "x" * 201},
        {"body": "\n"},
        {"body": "a\x00b"},
        {"body": "x" * 2001},
        {"kind": "birthday"},
    ],
)
def test_unusable_texts_are_refused(client, ana, changes):
    before = texts(client, ana)
    save(client, ana, status=422, **changes)
    assert texts(client, ana) == before


def test_deleting_the_account_deletes_the_texts(client, db, ana):
    save(client, ana)
    body = {"password": "correct horse battery"}
    url = "/api/v1/auth/delete-account"
    assert client.post(url, headers=ana, json=body).status_code == 204
    assert db.scalar(select(func.count()).select_from(MessageText)) == 0

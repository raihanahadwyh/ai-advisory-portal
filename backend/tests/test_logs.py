"""The query log: what it holds, who can read it, how long it is kept, and what leaves the portal."""

import csv
import io
import logging
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.core.privacy import mask_identifiers
from app.database.models import AuditEvent, QueryLog, User
from app.database.session import get_engine, new_session
from app.services.query_log import delete_expired
from tests.conftest import BACKEND, sign_in

URL = "/api/logs"


@pytest.fixture
def entries(admin, db):
    person = db.scalars(select(User).where(User.role == "public")).one()
    base = {"answer": "", "sources": [], "latency_ms": 5, "details": {}}
    source = {"number": 1, "document": "Guide", "pdf_page": 3, "printed_page": 1}
    day = datetime(2026, 12, 20, 15, 59, tzinfo=UTC)  # 23:59 in Malaysia
    db.add_all(
        [
            QueryLog(**{**base, "kind": "question", "user_id": person.id, "question": "What is AI?", "status": "answered", "language": "en", "answer": "A system", "sources": [source], "created_at": day}),
            QueryLog(**base, kind="question", user_id=person.id, question="=cmd|'/c calc'!A1", status="not_found", language="en", created_at=day + timedelta(minutes=2)),
            QueryLog(**base, kind="recommendation", question="Robot 100% ubat", status="recommended", language="ms"),
            QueryLog(**base, kind="question", user_id=person.id, question="Apa itu AI?", status="error", language="ms"),
        ]
    )  # fmt: skip
    db.commit()
    return admin


@pytest.mark.parametrize(
    ("filters", "found"),
    [
        ({}, 4),
        ({"text": "ai"}, 2),
        ({"text": "100%"}, 1),
        ({"text": "%"}, 1),  # a percent sign is text, not a wildcard
        ({"text": "system"}, 1),  # answers are searched too
        ({"kind": "recommendation"}, 1),
        ({"language": "ms"}, 2),
        ({"status": "not_found"}, 1),
        ({"status": "error", "language": "ms"}, 1),
        ({"date_from": "2026-12-20", "date_to": "2026-12-20"}, 1),  # Malaysian days
        ({"date_from": "2026-12-21", "date_to": "2026-12-21"}, 1),
        ({"review": "open"}, 0),
    ],
)
def test_search_and_filters(entries, filters, found):
    page = entries.get(URL, params=filters).json()
    assert page["total"] == len(page["items"]) == found


def test_unknown_filter_values_are_refused(entries):
    assert entries.get(URL, params={"status": "everything"}).status_code == 422


def test_each_row_has_the_five_things_the_brief_asks_for(entries):
    """User, time, question, answer and sources."""
    row = entries.get(URL, params={"text": "What is AI?"}).json()["items"][0]
    assert row["user"] == "user@test.example" and row["created_at"].startswith("2026-12-20")
    assert (row["question"], row["answer"]) == ("What is AI?", "A system")
    assert (row["sources"][0]["document"], row["sources"][0]["pdf_page"]) == ("Guide", 3)


def test_old_entries_without_a_user_are_still_shown(entries):
    [row] = entries.get(URL, params={"kind": "recommendation"}).json()["items"]
    assert row["user"] == "visitor"


def test_export_follows_the_filters_hides_accounts_and_cannot_run_formulas(entries, db):
    response = entries.get(f"{URL}/export", params={"language": "en"})
    rows = list(csv.DictReader(io.StringIO(response.text.lstrip("\ufeff"))))
    assert response.headers["content-type"].startswith("text/csv") and len(rows) == 2
    assert "@test" not in response.text and rows[0]["account"].startswith("public-")
    assert rows[0]["question"].startswith("'=") and rows[1]["sources"] == "Guide, PDF p. 3"
    [event] = db.scalars(select(AuditEvent).where(AuditEvent.event == "log_export"))
    assert event.details == {"rows": 2, "filters": ["language"]}


def test_only_administrators_reach_the_log(client, entries):
    user = sign_in(client, "PUBLIC")
    for method, path in (("GET", URL), ("GET", f"{URL}/export"), ("POST", f"{URL}/1/review")):
        assert user.request(method, path).status_code == 403


def test_unhelpful_answers_reach_the_review_list(client, entries, db):
    entry = db.scalars(select(QueryLog).where(QueryLog.question == "What is AI?")).one()
    body = {"reference": entry.reference, "helpful": False}
    admin = sign_in(client, "ADMIN")
    assert admin.post("/api/feedback", json=body).status_code == 404  # someone else's answer
    assert sign_in(client, "PUBLIC").post("/api/feedback", json=body).status_code == 204
    admin = sign_in(client, "ADMIN")
    [item] = admin.get(URL, params={"review": "open"}).json()["items"]
    assert item["helpful"] is False
    assert admin.post(f"{URL}/{item['id']}/review", json={"review": "resolved"}).status_code == 204
    assert admin.get(URL, params={"review": "open"}).json()["total"] == 0


def test_old_entries_are_deleted_and_the_count_is_recorded(entries, db):
    old = db.scalars(select(QueryLog).order_by(QueryLog.id)).all()
    old[0].created_at = datetime.now(UTC) - timedelta(days=91)
    old[2].parent_id = old[0].id  # a newer reply to a deleted request must survive
    old[1].created_at = datetime.now(UTC) - timedelta(days=89)
    db.commit()
    with new_session() as other:
        assert delete_expired(other) == 1
    assert entries.get(URL).json()["total"] == 3
    assert db.scalars(select(AuditEvent).where(AuditEvent.event == "log_retention")).one().details["rows"] == 1


@pytest.mark.parametrize(
    ("written", "masked"),
    [
        ("IC 900101 14 5678", "IC [ic-number]"),
        ("call 03-8885 8084", "call [phone]"),
        ("call +60 12-345 6789", "call [phone]"),
        ("page 12-34, RM150,000, 2021-2025, 40 kg", "page 12-34, RM150,000, 2021-2025, 40 kg"),
    ],
)
def test_masking(written, masked):
    assert mask_identifiers(written) == masked


def test_errors_never_carry_a_question_into_the_server_log(client, caplog):
    """SQLAlchemy and tracebacks normally repeat the values of the failed statement."""
    with new_session() as db, pytest.raises(IntegrityError) as failure:
        db.add(QueryLog(kind="question", user_id=999_999, question="my private words", answer="", sources=[],
                        status="error", latency_ms=0, details={}))  # fmt: skip
        db.commit()
    assert "my private words" not in str(failure.value)

    from app.api.deps import current_user
    from app.main import app

    def broken():
        raise RuntimeError("my private words")

    app.dependency_overrides[current_user] = broken
    try:
        with caplog.at_level(logging.INFO):
            response = client.get("/api/auth/me")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 500 and "private" not in response.text
    written = " ".join(str(vars(r)) for r in caplog.records if r.name.startswith("app"))
    assert "private" not in written and "RuntimeError" in written


def test_service_information_is_public_and_invents_no_contact(client):
    client.cookies.clear()
    body = client.get("/api/service").json()
    assert body["contact_email"] is body["contact_phone"] is None
    assert body["log_retention_days"] == 90 and body["products"] == 18 and len(body["purposes"]) == 18


def test_migration_sends_existing_documents_back_to_quarantine():
    """Documents indexed before inspection existed must be inspected, but keep their passages and embeddings."""
    config = Config(BACKEND / "alembic.ini")
    run = lambda sql, **values: connection.execute(text(sql), values)  # noqa: E731
    with get_engine().begin() as connection:
        run("TRUNCATE users, documents, query_logs RESTART IDENTITY CASCADE")
    command.downgrade(config, "0004")
    try:
        with get_engine().begin() as connection:
            run("INSERT INTO users (email, password_hash, role) VALUES ('a@b.c', 'x', 'admin')")
            run(
                "INSERT INTO documents (name, original_filename, storage_name, sha256, size_bytes, page_count, status, uploaded_by)"
                " VALUES ('Old', 'old.pdf', 'old.pdf', 'hash', 1, 1, 'indexed', 1)"
            )
            run("INSERT INTO document_chunks (document_id, pdf_page, chunk_index, text) VALUES (1, 1, 0, 'kept')")
            run(
                "INSERT INTO query_logs (kind, user_id, question, answer, sources, status, latency_ms, details)"
                " VALUES ('question', 1, 'q', 'a', '[]', 'answered', 1, '{}'), ('question', 1, 'q', 'a', '[]', 'answered', 1, '{}')"
            )
    finally:
        command.upgrade(config, "head")
    with get_engine().connect() as connection:
        row = run("SELECT status, classification, approved_at FROM documents").one()
        assert tuple(row) == ("quarantined", "terhad", None)
        assert run("SELECT count(*) FROM document_chunks").scalar() == 1
        assert run("SELECT count(DISTINCT reference) FROM query_logs WHERE length(reference) = 32").scalar() == 2


def test_migration_turns_officers_into_administrators_and_keeps_old_entries():
    config = Config(BACKEND / "alembic.ini")
    run = lambda sql: connection.execute(text(sql))  # noqa: E731
    with get_engine().begin() as connection:
        run("TRUNCATE users, documents, query_logs RESTART IDENTITY CASCADE")
    command.downgrade(config, "0005")
    try:
        with get_engine().begin() as connection:
            for role in ("admin", "officer", "public"):
                run(f"INSERT INTO users (email, password_hash, role) VALUES ('{role}@x.y', 'x', '{role}')")
            run(
                "INSERT INTO query_logs (kind, visitor, reference, question, answer, sources, status, latency_ms, details)"
                " VALUES ('recommendation', 'hash', 'r', 'q', 'a', '[]', 'recommended', 1, '{}')"
            )
    finally:
        command.upgrade(config, "head")
    with get_engine().connect() as connection:
        roles = dict(run("SELECT email, role FROM users").all())
        assert roles == {"admin@x.y": "admin", "officer@x.y": "admin", "public@x.y": "public"}
        assert run("SELECT count(*) FROM query_logs WHERE user_id IS NULL").scalar() == 1
    with pytest.raises(IntegrityError, match="ck_users_role"), get_engine().begin() as connection:
        run("INSERT INTO users (email, password_hash, role) VALUES ('new@x.y', 'x', 'officer')")

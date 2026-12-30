import io
import json

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app import cli
from app.ai.ingestion import sandbox
from app.api.questions import ai_services
from app.core.config import get_settings
from app.core.errors import AppError
from app.database.models import AuditEvent, Document, DocumentChunk, DocumentPage, User
from app.database.session import get_db
from app.main import app
from app.services import documents as service
from tests.conftest import sign_in
from tests.fakes import FakeEmbedder, FakeLlm, draft
from tests.pdfs import BODY, make_pdf

URL = "/api/documents"
ADMIN, BOTH = "admin", "both"
ROUTES = {
    ("GET", URL): ADMIN,
    ("POST", URL): ADMIN,
    ("GET", f"{URL}/searchable"): BOTH,
    ("GET", f"{URL}/1/file"): BOTH,
    ("GET", f"{URL}/1/pages"): ADMIN,
    ("GET", f"{URL}/1/findings"): ADMIN,
    ("GET", f"{URL}/1/history"): ADMIN,
    ("POST", f"{URL}/1/process"): ADMIN,
    ("POST", f"{URL}/1/review"): ADMIN,
    ("POST", f"{URL}/1/blank-pages"): ADMIN,
    ("PATCH", f"{URL}/1"): ADMIN,
    ("DELETE", f"{URL}/1"): ADMIN,
}


def upload(client, content, filename="AI_Guide.pdf", **data):
    data = {"confirmed_open": "true", **data}
    return client.post(URL, files={"file": (filename, content)}, data=data)


def use(llm):
    return lambda: (llm, FakeEmbedder())


def stored_files():
    return list(get_settings().storage_dir.glob("*"))


@pytest.mark.parametrize(("route", "needed"), ROUTES.items())
def test_document_routes_check_the_role_on_the_server(client, route, needed):
    for role, expected in (("ADMIN", True), ("PUBLIC", needed == BOTH)):
        response = sign_in(client, role).request(*route)
        assert (response.status_code != 403) == expected, role
    client.cookies.clear()
    assert client.request(*route).status_code == 401


def test_every_document_route_is_in_the_permission_test():
    actual = {
        (method.upper(), path.replace("{document_id}", "1"))
        for path, methods in app.openapi()["paths"].items() if path.startswith(URL)
        for method in methods
    }  # fmt: skip
    assert actual == set(ROUTES)


def test_upload_is_processed_in_the_background(admin):
    response = upload(admin, make_pdf([BODY], None))
    assert response.status_code == 202 and response.json()["status"] == "quarantined"
    document = admin.get(URL).json()[0]
    assert document["name"] == "AI Guide" and document["status"] == "ready"
    assert document["pages_by_method"] == {"text": 1, "empty": 1}
    pages = admin.get(f"{URL}/{document['id']}/pages").json()
    assert [p["pdf_page"] for p in pages] == [1, 2] and "assess the risk" in pages[0]["text"]


MB = 1024 * 1024


@pytest.mark.parametrize(
    ("content", "filename", "status", "code"),
    [
        (b"hello", "notes.txt", 415, "not_a_pdf"),
        (b"PK\x03\x04 word/document.xml", "renamed_word_file.pdf", 415, "not_a_pdf"),
        (b"", "empty.pdf", 415, "not_a_pdf"),
        (b"%PDF-" + b"0" * MB, "slightly_big.pdf", 413, "too_large"),  # found by measuring the file
        (b"%PDF-" + b"0" * 2 * MB, "big.pdf", 413, "too_large"),  # refused from the stated length
    ],
)
def test_bad_uploads_are_refused_and_leave_nothing_behind(admin, content, filename, status, code):
    response = upload(admin, content, filename)
    error = response.json()["error"]
    assert (response.status_code, error["code"]) == (status, code) and error["request_id"]
    assert admin.get(URL).json() == [] and stored_files() == []


def test_size_message_has_the_real_size_and_the_maximum(admin):
    details = upload(admin, b"%PDF-" + b"0" * (2 * MB + 300 * 1024)).json()["error"]["details"]
    assert details == {"mb": 2.3, "max": 1}
    # Just over the limit never reads as "1 MB and the maximum is 1 MB".
    assert upload(admin, b"%PDF-" + b"0" * MB).json()["error"]["details"] == {"mb": 1.1, "max": 1}


def test_a_file_exactly_at_the_limit_is_accepted(admin):
    content = make_pdf([BODY])
    assert upload(admin, content + b" " * (MB - len(content))).status_code == 202


def test_duplicate_is_refused_even_when_renamed_and_names_the_first(admin):
    content = make_pdf([BODY])
    upload(admin, content, name="First")
    response = upload(admin, content, "other.pdf")
    error = response.json()["error"]
    assert (response.status_code, error["code"], error["details"]) == (409, "duplicate", {"title": "First"})
    assert len(stored_files()) == 1


@pytest.mark.parametrize("sent", [{}, {"confirmed_open": "false"}, {"classification": "terbuka"}])
def test_upload_needs_a_confirmation_that_the_document_is_open(admin, sent):
    """Asked for by the backend too, so calling the API directly is no way round the box."""
    response = admin.post(URL, files={"file": ("a.pdf", make_pdf([BODY]))}, data=sent)
    assert response.status_code == 422 and response.json()["error"]["code"] == "not_confirmed_open"
    assert stored_files() == []


def test_command_line_adds_official_documents_only(admin, db, monkeypatch):
    user = db.scalars(select(User).where(User.role == "admin")).one()
    content = make_pdf([BODY])
    with pytest.raises(AppError, match="nobody confirmed"):
        service.store_upload(db, io.BytesIO(content), "a.pdf", None, user, only_official=True)
    assert stored_files() == []
    monkeypatch.setattr(service, "official_details", lambda _: {"issuer": "JDN", "version": "2025"})
    assert service.store_upload(db, io.BytesIO(content), "a.pdf", None, user, only_official=True).issuer == "JDN"
    other = make_pdf([BODY + " Another document."])
    assert service.store_upload(db, io.BytesIO(other), "b.pdf", None, user).issuer == "JDN"  # --all-open


def test_filename_cannot_choose_the_storage_path(admin):
    assert upload(admin, make_pdf([BODY]), "../../etc/evil.pdf").json()["original_filename"] == "evil.pdf"
    assert [p.parent for p in stored_files()] == [get_settings().storage_dir]


def test_delete_removes_rows_and_file(admin, db):
    document_id = upload(admin, make_pdf([BODY])).json()["id"]
    assert admin.delete(f"{URL}/{document_id}").status_code == 204
    assert db.query(DocumentPage).count() == 0 and stored_files() == []
    assert admin.delete(f"{URL}/{document_id}").status_code == 404


def test_failure_halfway_leaves_no_pages_and_can_be_retried(admin, db, monkeypatch):
    real = sandbox.extract

    def breaks_after_one_page(*args, **kwargs):
        yield next(real(*args, **kwargs))
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(sandbox, "extract", breaks_after_one_page)
    response = upload(admin, make_pdf([BODY], [BODY]))
    document = admin.get(URL).json()[0]
    assert document["error_code"] == "inspection_incomplete" and "secret" not in str(document)
    assert db.query(DocumentPage).count() == 0

    monkeypatch.setattr(sandbox, "extract", real)
    assert admin.post(f"{URL}/{response.json()['id']}/process").status_code == 202
    assert admin.get(URL).json()[0]["status"] == "ready"


@pytest.mark.parametrize(("status", "after"), [("processing", "failed"), ("quarantined", "quarantined")])
def test_restart_marks_interrupted_documents(admin, db, status, after):
    document_id = upload(admin, make_pdf([BODY])).json()["id"]
    document = db.get(Document, document_id)
    document.status, document.stage = status, "embedding"
    db.commit()
    assert admin.delete(f"{URL}/{document_id}").status_code == 409
    service.fail_interrupted(db)
    document = admin.get(URL).json()[0]
    assert (document["status"], document["error_code"], document["stage"]) == (after, "interrupted", None)
    assert service.waiting_for_inspection(db) == ([document_id] if after == "quarantined" else [])


# Who may see what


def test_unconfirmed_older_document_is_never_used_until_it_is_confirmed(client, admin, db, monkeypatch):
    """Terhad entries from before 28 December: not listed, opened, searched or sent to the AI provider, by anyone."""
    embedder = FakeEmbedder()
    monkeypatch.setattr(service, "get_embedder", lambda: embedder)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "set")
    monkeypatch.setattr(get_settings(), "min_similarity", 0)
    ids = {n: upload(admin, make_pdf([f"{n}. {BODY}"]), name=n).json()["id"] for n in ("Open", "Closed")}
    db.get(Document, ids["Closed"]).classification = "terhad"
    db.commit()
    for role in ("ADMIN", "PUBLIC"):
        user = sign_in(client, role)
        assert [d["name"] for d in user.get(f"{URL}/searchable").json()] == ["Open"]
        assert [user.get(f"{URL}/{ids[n]}/file").status_code for n in ("Open", "Closed")] == [200, 404]
        llm = FakeLlm(draft(answerable=False))
        app.dependency_overrides[ai_services] = use(llm)
        try:
            body = user.post("/api/questions", json={"question": "What must agencies assess about AI risk?"}).json()
            asked = user.post(
                "/api/questions", json={"question": "What must agencies assess?", "document_ids": [ids["Closed"]]}
            )
        finally:
            app.dependency_overrides.clear()
        assert "Closed." not in llm.prompts[1][1] and [d["name"] for d in body["searched"]] == ["Open"]
        assert asked.status_code == 404 and "Closed" not in asked.text

    # Reading it again stops before anything is sent for indexing.
    admin, path = sign_in(client, "ADMIN"), f"{URL}/{ids['Closed']}"
    admin.post(f"{path}/process", json={"scope": "read"})
    status = {d["name"]: d["status"] for d in admin.get(URL).json()}
    assert status == {"Open": "searchable", "Closed": "ready"}
    assert db.query(DocumentChunk).filter_by(document_id=ids["Closed"]).count() == 0

    assert admin.patch(path, json={"classification": "terhad"}).status_code == 422
    admin.patch(path, json={"classification": "terbuka"})
    assert {d["name"] for d in admin.get(f"{URL}/searchable").json()} == {"Open", "Closed"}
    assert ("classification", "terbuka") in [(e["event"], e["outcome"]) for e in admin.get(f"{path}/history").json()]


def test_public_user_calling_upload_directly_stores_nothing(public):
    response = upload(public, make_pdf([BODY]))
    assert response.status_code == 403 and stored_files() == []


def test_superseded_document_is_listed_but_never_searched(admin, db, monkeypatch):
    monkeypatch.setattr(service, "get_embedder", FakeEmbedder)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "set")
    document_id = upload(admin, make_pdf([BODY]), version="2023", issuer="JDN").json()["id"]
    assert [d["version"] for d in admin.get(f"{URL}/searchable").json()] == ["2023"]
    changed = admin.patch(f"{URL}/{document_id}", json={"superseded": True, "version": "2023 (old)"}).json()
    assert changed["superseded_at"] and changed["version"] == "2023 (old)" and changed["issuer"] == "JDN"
    assert admin.get(f"{URL}/searchable").json() == [] and len(admin.get(URL).json()) == 1
    history = [(e["event"], e["outcome"]) for e in admin.get(f"{URL}/{document_id}/history").json()]
    assert ("superseded", "yes") in history and ("details_changed", "saved") in history
    admin.patch(f"{URL}/{document_id}", json={"superseded": False})
    assert len(admin.get(f"{URL}/searchable").json()) == 1


def test_deleting_keeps_the_record_of_what_was_deleted(admin, db):
    document_id = upload(admin, make_pdf([BODY])).json()["id"]
    admin.delete(f"{URL}/{document_id}")
    record = db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc())).first()
    assert (record.event, record.document_id) == ("deleted", document_id) and record.sha256 and record.actor_id


def test_uploader_is_shown_without_an_email(admin):
    upload(admin, make_pdf([BODY]))
    assert admin.get(URL).json()[0]["uploaded_by"].startswith("admin-") and "@" not in admin.get(URL).text


def test_health_and_request_id(client):
    response = client.get("/api/health")
    assert response.json() == {"status": "ok", "database": "ok"} and len(response.headers["x-request-id"]) == 32


def test_database_outage_gives_a_controlled_error(client):
    class Broken:
        def execute(self, *_):
            raise OperationalError("SELECT", {}, Exception("host db.internal refused"))

        get = scalar = execute

    app.dependency_overrides[get_db] = lambda: Broken()
    try:
        assert client.get("/api/health").status_code == 503
        response = client.post("/api/auth/login", json={"email": "a@b.c", "password": "x"})
        assert response.status_code == 503 and "internal" not in response.text
    finally:
        app.dependency_overrides.clear()


def test_a_copy_recognised_later_gets_its_details(db, admin):
    upload(admin, make_pdf([BODY]))
    document = db.query(Document).one()
    service.name_known_copies(db)
    assert document.issuer is None  # an unknown file is left alone
    known = json.loads(get_settings().official_documents_file.read_text(encoding="utf-8"))["documents"]
    document.sha256 = next(iter(known))
    db.commit()
    service.name_known_copies(db)
    assert document.issuer == known[document.sha256]["issuer"]


def test_expected_pages_follow_the_copy_in_the_portal():
    data = {"documents": {"a": ["first", "second"]}, "removed_pages": {"second": [10]}}
    case = {"pages": {"a": [8, 10, 84]}}
    assert cli.expected_pages(case, data, {"first": 1}) == {(1, 8), (1, 10), (1, 84)}
    assert cli.expected_pages(case, data, {"second": 2}) == {(2, 8), (2, 83)}

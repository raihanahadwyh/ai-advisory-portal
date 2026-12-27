import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.ai.ingestion import sandbox
from app.api.questions import ai_services
from app.core.config import get_settings
from app.database.models import AuditEvent, Document, DocumentPage
from app.database.session import get_db
from app.main import app
from app.services import documents as service
from tests.conftest import sign_in
from tests.fakes import FakeEmbedder, FakeLlm, draft
from tests.pdfs import BODY, make_pdf

URL = "/api/documents"
ADMIN, OFFICER, ANY = "admin", "officer", "any"
ROUTES = {
    ("GET", URL): OFFICER,
    ("POST", URL): OFFICER,
    ("GET", f"{URL}/searchable"): ANY,
    ("GET", f"{URL}/1/file"): ANY,  # and the classification decides
    ("GET", f"{URL}/1/pages"): ADMIN,
    ("GET", f"{URL}/1/findings"): ADMIN,
    ("GET", f"{URL}/1/history"): ADMIN,
    ("POST", f"{URL}/1/process"): OFFICER,
    ("POST", f"{URL}/1/review"): ADMIN,
    ("POST", f"{URL}/1/blank-pages"): OFFICER,
    ("PATCH", f"{URL}/1"): ADMIN,
    ("DELETE", f"{URL}/1"): ADMIN,
}


def upload(client, content, filename="AI_Guide.pdf", **data):
    return client.post(URL, files={"file": (filename, content, "application/pdf")}, data=data)


def use(llm):
    return lambda: (llm, FakeEmbedder())


def stored_files():
    return list(get_settings().storage_dir.glob("*"))


@pytest.mark.parametrize(("route", "needed"), ROUTES.items())
def test_document_routes_check_the_role_on_the_server(client, route, needed):
    allowed = {"ADMIN": True, "OFFICER": needed != ADMIN, "PUBLIC": needed == ANY}
    for role, expected in allowed.items():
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


@pytest.mark.parametrize(
    ("content", "filename", "status"),
    [
        (b"hello", "notes.txt", 415),
        (b"hello", "fake.pdf", 415),
        (b"", "empty.pdf", 415),
        (b"%PDF-" + b"0" * 1024 * 1024, "big.pdf", 413),
    ],
)
def test_bad_uploads_are_refused_and_leave_nothing_behind(admin, content, filename, status):
    assert upload(admin, content, filename).status_code == status
    assert admin.get(URL).json() == [] and stored_files() == []


def test_duplicate_is_refused_even_when_renamed(admin):
    content = make_pdf([BODY])
    upload(admin, content, name="First")
    response = upload(admin, content, "other.pdf")
    assert response.status_code == 409 and "First" in response.json()["error"]["message"]
    assert len(stored_files()) == 1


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


def test_classification_decides_who_can_search_open_and_list(client, admin, db, monkeypatch):
    monkeypatch.setattr(service, "get_embedder", FakeEmbedder)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "set")
    monkeypatch.setattr(get_settings(), "min_similarity", 0)
    ids = {}
    for name, level in (("Open", "terbuka"), ("Closed", "terhad")):
        ids[name] = upload(admin, make_pdf([f"{name}. {BODY}"]), name=name, classification=level).json()["id"]
    for role, visible in (("ADMIN", {"Open", "Closed"}), ("OFFICER", {"Open", "Closed"}), ("PUBLIC", {"Open"})):
        user = sign_in(client, role)
        assert {d["name"] for d in user.get(f"{URL}/searchable").json()} == visible
        for name, number in ids.items():
            assert (user.get(f"{URL}/{number}/file").status_code == 200) == (name in visible)
        llm = FakeLlm(draft(answerable=False))
        app.dependency_overrides[ai_services] = use(llm)
        try:
            body = user.post("/api/questions", json={"question": "What must agencies assess about AI risk?"}).json()
            asked = user.post(
                "/api/questions", json={"question": "What must agencies assess?", "document_ids": [ids["Closed"]]}
            )
        finally:
            app.dependency_overrides.clear()
        # Neither the model nor the reply may show that a hidden document exists.
        assert ("Closed." in llm.prompts[1][1]) == ("Closed" in visible)
        assert {d["name"] for d in body["searched"]} == visible
        if role == "PUBLIC":
            assert asked.status_code == 404 and "Closed" not in asked.text


def test_only_an_administrator_can_open_a_document_to_everyone(client, db):
    officer = sign_in(client, "OFFICER")
    refused = upload(officer, make_pdf([BODY]), classification="terbuka")
    assert refused.status_code == 403 and stored_files() == []
    assert upload(officer, make_pdf([BODY])).json()["classification"] == "terhad"  # the default is the stricter one


def test_superseded_document_is_listed_but_never_searched(admin, db, monkeypatch):
    monkeypatch.setattr(service, "get_embedder", FakeEmbedder)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "set")
    document_id = upload(admin, make_pdf([BODY]), classification="terbuka", version="2023", issuer="JDN").json()["id"]
    assert [d["version"] for d in admin.get(f"{URL}/searchable").json()] == ["2023"]
    changed = admin.patch(f"{URL}/{document_id}", json={"superseded": True, "version": "2023 (old)"}).json()
    assert changed["superseded_at"] and changed["version"] == "2023 (old)" and changed["issuer"] == "JDN"
    assert admin.get(f"{URL}/searchable").json() == [] and len(admin.get(URL).json()) == 1
    history = [(e["event"], e["outcome"]) for e in admin.get(f"{URL}/{document_id}/history").json()]
    assert ("superseded", "yes") in history and ("details_changed", "saved") in history
    admin.patch(f"{URL}/{document_id}", json={"superseded": False, "classification": "terhad"})
    assert admin.get(f"{URL}/searchable").json()[0]["restricted"] is True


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

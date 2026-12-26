import pytest
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.database.models import Document, DocumentPage, DocumentStatus
from app.database.session import get_db
from app.main import app
from app.services import documents as service
from tests.pdfs import BODY, make_pdf

URL = "/api/documents"
ADMIN_ROUTES = [
    ("GET", URL), ("POST", URL), ("GET", f"{URL}/1/pages"), ("POST", f"{URL}/1/process"), ("DELETE", f"{URL}/1"),
]  # fmt: skip


def upload(client, content, filename="AI_Guide.pdf", **data):
    return client.post(URL, files={"file": (filename, content, "application/pdf")}, data=data)


def stored_files():
    return list(get_settings().storage_dir.glob("*"))


@pytest.fixture(autouse=True)
def empty_storage():
    for path in stored_files():
        path.unlink()


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
def test_only_admins_reach_document_routes(client, public, method, path):
    assert public.request(method, path).status_code == 403
    client.cookies.clear()
    assert client.request(method, path).status_code == 401


def test_every_document_route_is_in_the_permission_test():
    actual = {
        (method.upper(), path.replace("{document_id}", "1"))
        for path, methods in app.openapi()["paths"].items() if path.startswith(URL)
        for method in methods
    }  # fmt: skip
    assert actual == set(ADMIN_ROUTES)


def test_upload_is_processed_in_the_background(admin):
    response = upload(admin, make_pdf([BODY], None))
    assert response.status_code == 202 and response.json()["status"] == "uploaded"
    document = admin.get(URL).json()[0]
    assert document["name"] == "AI Guide" and document["status"] == "extracted"
    assert document["pages_by_method"] == {"text": 1, "empty": 1}
    pages = admin.get(f"{URL}/{document['id']}/pages").json()
    assert [p["pdf_page"] for p in pages] == [1, 2] and "assess the risk" in pages[0]["text"]


@pytest.mark.parametrize(
    ("content", "filename", "status"),
    [
        (b"hello", "notes.txt", 415),
        (b"hello", "fake.pdf", 415),
        (b"", "empty.pdf", 415),
        (b"%PDF-1.7 broken", "broken.pdf", 422),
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
    real = service.extract_pages

    def breaks_after_one_page(*args, **kwargs):
        yield next(real(*args, **kwargs))
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(service, "extract_pages", breaks_after_one_page)
    document_id = upload(admin, make_pdf([BODY], [BODY])).json()["id"]
    document = admin.get(URL).json()[0]
    assert document["status"] == "failed" and "secret" not in document["error"]
    assert db.query(DocumentPage).count() == 0

    monkeypatch.setattr(service, "extract_pages", real)
    assert admin.post(f"{URL}/{document_id}/process").status_code == 202
    assert admin.get(URL).json()[0]["status"] == "extracted"


def test_restart_marks_interrupted_documents_as_failed(admin, db):
    document_id = upload(admin, make_pdf([BODY])).json()["id"]
    db.get(Document, document_id).status = DocumentStatus.PROCESSING
    db.commit()
    assert admin.delete(f"{URL}/{document_id}").status_code == 409
    service.fail_interrupted(db)
    assert "restart" in admin.get(URL).json()[0]["error"]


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

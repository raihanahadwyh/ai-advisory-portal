"""When the AI service is overloaded: the backup model, the time limit and earlier results."""

import json
import socket
import time

import httpx
import httpx2
import pytest
from google import genai
from google.genai import errors, types
from pydantic import BaseModel
from sqlalchemy import select

from app import cli
from app.ai import gemini
from app.ai.gemini import AiError, GeminiEmbedder, GeminiLlm
from app.api.questions import ai_services
from app.api.recommendations import language_model
from app.core.config import get_settings
from app.database.models import QueryLog
from app.main import app
from app.services import documents as service
from tests.conftest import sign_in
from tests.fakes import FakeEmbedder, FakeLlm, draft
from tests.pdfs import BODY, make_pdf
from tests.test_recommender import GOOD, MEDICINE, NEED, reading, reasons

OVERLOADED = errors.APIError(503, {"error": {"message": "secret detail"}})
DAILY = errors.APIError(429, {"error": {"message": "quota", "details": [{"violations": [
    {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}})  # fmt: skip
WRONG_KEY = errors.APIError(403, {"error": {"message": "x"}})


class Reply(BaseModel):
    text: str


class Clock:
    now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Client:
    """Each model has a list of outcomes. The last one repeats."""

    def __init__(self, clock, slow=0.0, **outcomes):
        self.clock, self.slow, self.outcomes, self.asked, self.models = clock, slow, outcomes, [], self

    def generate_content(self, model, contents, config):
        self.asked.append((model, config.http_options.timeout))
        self.clock.now += min(self.slow, config.http_options.timeout / 1000)
        left = self.outcomes[model]
        outcome = left.pop(0) if len(left) > 1 else left[0]
        if isinstance(outcome, Exception):
            raise outcome
        return type("Response", (), {"text": json.dumps({"text": outcome}), "usage_metadata": None})()


def llm(clock, seconds=45, **setup):
    client = Client(clock, **setup)
    return client, GeminiLlm(client, ("main", "backup"), seconds, clock, clock.sleep)


def test_backup_answers_at_once_when_the_main_model_is_overloaded():
    clock = Clock()
    client, model = llm(clock, main=[OVERLOADED], backup=["ok"])
    assert model.generate("i", "c", Reply)[0].text == "ok"
    assert [m for m, _ in client.asked] == ["main", "backup"] and clock.now == 0 and model.name == "backup"
    # The next question does not wait for the main model again. After a minute it is first again.
    again = GeminiLlm(client, ("main", "backup"), 45, clock, clock.sleep)
    again.generate("i", "c", Reply)
    assert client.asked[-1][0] == "backup"
    clock.now += 61
    client.outcomes["main"] = ["ok"]
    later = GeminiLlm(client, ("main", "backup"), 45, clock, clock.sleep)
    later.generate("i", "c", Reply)
    assert later.name == "main"


def test_the_daily_limit_of_one_model_does_not_stop_the_other():
    client, model = llm(Clock(), main=[DAILY], backup=["ok"])
    model.generate("i", "c", Reply)
    model.generate("i", "c", Reply)
    assert [m for m, _ in client.asked] == ["main", "backup", "backup"]  # not asked again in this request


@pytest.mark.parametrize(
    ("main", "backup", "code"),
    [
        (DAILY, DAILY, "ai_daily_limit"),
        (DAILY, OVERLOADED, "ai_unavailable"),
        (OVERLOADED, OVERLOADED, "ai_unavailable"),
        (WRONG_KEY, WRONG_KEY, "ai_unavailable"),
    ],
)
def test_when_both_fail_the_message_fits_and_leaks_nothing(main, backup, code):
    clock = Clock()
    client, model = llm(clock, main=[main], backup=[backup])
    with pytest.raises(AiError) as caught:
        model.generate("i", "c", Reply)
    assert caught.value.code == code and "secret" not in str(caught.value)
    assert len(client.asked) <= 4 and clock.now <= 4


def test_all_calls_of_one_request_share_one_time_limit():
    """The case that took 153 seconds: every call hangs until its own time limit."""
    clock = Clock()
    client, model = llm(clock, slow=999, main=[httpx.ReadTimeout("slow")], backup=[httpx.ReadTimeout("slow")])
    with pytest.raises(AiError):
        model.generate("i", "c", Reply)
    with pytest.raises(AiError):
        model.generate("i", "c", Reply)
    assert clock.now <= 45 and all(10_000 <= timeout <= 20_000 for _, timeout in client.asked)


# Earlier results

QUESTION = "What must agencies assess?"
DOWN = AiError("The AI service reported an error.")


@pytest.fixture
def indexed(client, admin, monkeypatch):
    monkeypatch.setattr(service, "get_embedder", FakeEmbedder)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "set")
    monkeypatch.setattr(get_settings(), "min_similarity", 0)
    admin.post(
        "/api/documents", files={"file": ("a.pdf", make_pdf([BODY]))}, data={"name": "Guide", "confirmed_open": "true"}
    )
    return client


def ask(client, llm, question=QUESTION):
    app.dependency_overrides[ai_services] = lambda: (llm, FakeEmbedder())
    try:
        return client.post("/api/questions", json={"question": question})
    finally:
        app.dependency_overrides.clear()


def answers():
    return FakeLlm(draft(("Agencies must assess the risk.", [(1, "assess the risk")])))


def test_the_same_question_gets_its_earlier_answer_with_its_date(indexed, db):
    first = ask(indexed, answers()).json()
    assert first["status"] == "answered" and first["saved_at"] is None
    # Another user, other capital letters.
    again = ask(sign_in(indexed, "PUBLIC"), FakeLlm(DOWN), QUESTION.upper()).json()
    assert again["statements"] == first["statements"] and again["citations"] == first["citations"]
    assert again["saved_at"] and again["reference"] != first["reference"]
    entry = db.scalars(select(QueryLog).order_by(QueryLog.id.desc())).first()
    assert (entry.status, entry.model) == ("answered", None) and entry.details["saved_from"]
    assert entry.sources and entry.answer


@pytest.mark.parametrize("change", ["question", "documents", "deleted"])
def test_an_earlier_answer_is_not_used_when_something_changed(indexed, db, change):
    ask(indexed, answers())
    question = QUESTION
    if change == "question":
        question = "What must agencies assess first?"
    elif change == "documents":
        indexed.post(
            "/api/documents", files={"file": ("b.pdf", make_pdf([BODY + " More."]))}, data={"confirmed_open": "true"}
        )
    else:
        indexed.delete(f"/api/documents/{indexed.get('/api/documents').json()[0]['id']}")
        assert "reply" not in db.scalars(select(QueryLog)).one().details  # its words left the log too
    response = ask(indexed, FakeLlm(DOWN), question)
    assert response.status_code == 503 or response.json()["status"] == "not_found"


def recommend(client, llm, need=NEED):
    app.dependency_overrides[language_model] = lambda: llm
    try:
        return client.post("/api/recommendations", json={"need": need})
    finally:
        app.dependency_overrides.clear()


def test_the_same_need_is_ranked_again_from_its_earlier_reading(public, db):
    first = recommend(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()
    again = recommend(public, FakeLlm(DOWN)).json()
    assert again["saved_at"] and [p["id"] for p in again["products"]] == [p["id"] for p in first["products"]]
    assert again["requirements"] == first["requirements"] and all(p["reason"] for p in again["products"])
    assert recommend(public, FakeLlm(DOWN), "Something new for the office").status_code == 503


@pytest.mark.parametrize("fault", [httpx.ReadTimeout("slow"), httpx2.ReadTimeout("slow"), httpx2.ConnectError("down")])
def test_network_faults_of_both_libraries_lead_to_the_backup(fault):
    client, model = llm(Clock(), main=[fault], backup=["ok"])
    assert model.generate("", "", Reply)[0].text == "ok" and [m for m, _ in client.asked] == ["main", "backup"]


@pytest.fixture
def stalled_service():
    """A real connection that is accepted but never answered, through Google's own library."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        url = f"http://127.0.0.1:{server.getsockname()[1]}"
        yield genai.Client(api_key="test", http_options=types.HttpOptions(base_url=url))


def test_a_service_that_never_answers_is_reported_as_busy(stalled_service, monkeypatch):
    monkeypatch.setattr(gemini, "CALL_SECONDS", 0.2)
    monkeypatch.setattr(gemini, "SHORTEST_CALL", 0.1)
    model = GeminiLlm(stalled_service, ["main", "backup"], seconds=0.8)
    started = time.monotonic()
    with pytest.raises(AiError) as error:
        model.generate("", "", Reply)
    assert error.value.code == "ai_unavailable" and time.monotonic() - started < 5
    monkeypatch.setattr(gemini.time, "sleep", lambda _: None)
    with pytest.raises(AiError):
        GeminiEmbedder(stalled_service, "e", 768)._embed(["x"], waits=(0,), seconds=0.2)


def test_evaluation_skips_a_question_when_the_service_is_busy(monkeypatch, capsys):
    calls = []

    def busy_once(*args):
        calls.append(args)
        raise AiError("The AI service could not be reached.")

    monkeypatch.setattr(cli, "readable_documents", lambda _: [])
    monkeypatch.setattr(cli, "run_workflow", busy_once)
    monkeypatch.setattr(cli, "get_llm", lambda: None)
    monkeypatch.setattr(cli, "get_embedder", lambda: None)
    data = {"version": "t", "documents": {}, "cases": [
        {"id": f"q{n}", "question": "x", "expect": "answered", "language": "en"} for n in range(9)]}  # fmt: skip
    monkeypatch.setattr(cli.json, "loads", lambda _: data)
    assert cli.evaluate(0, None, False) == 0 and len(calls) == cli.MOST_SKIPPED
    out = capsys.readouterr().out
    assert "Not counted" in out and "STOPPED" in out and "FAIL" not in out

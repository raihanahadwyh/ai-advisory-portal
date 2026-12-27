import json

import pytest
from sqlalchemy import select

from app.ai.gemini import AiError
from app.ai.recommender.catalogue import NeedTag, load_catalogue
from app.ai.recommender.graph import Reasons, Understanding
from app.ai.recommender.ranking import Needs, Requirement, Weights, rank
from app.ai.recommender.texts import TAG_NAMES, shortfall, understood
from app.api.recommendations import language_model
from app.core.config import REPO_ROOT
from app.database.models import ProductRecord, QueryLog
from app.main import app
from tests.conftest import sign_in
from tests.fakes import FakeLlm

URL = "/api/recommendations"
T = NeedTag
PRODUCTS = load_catalogue(REPO_ROOT / "data" / "catalogue.csv", REPO_ROOT / "data" / "product_tags.json")
BY_ID = {p.id: p for p in PRODUCTS}


def ids(needs, weights=None):
    return [m.product.id for m in rank(PRODUCTS, needs, weights)]


def exact(needs):
    return [m.product.id for m in rank(PRODUCTS, needs) if m.exact]


# Catalogue


def test_catalogue_matches_the_official_file(client, db):
    assert len(PRODUCTS) == 18 and db.query(ProductRecord).count() == 18
    p01, p13, p17 = BY_ID["P01"], BY_ID["P13"], BY_ID["P17"]
    assert (p01.price_min, p01.price_max, p01.payload_kg, p01.lift) == (80_000, 120_000, 30, True)
    assert p13.price_per_site and not p01.price_per_site and p17.runtime_hours == 0.7
    assert BY_ID["P04"].languages == ["BM", "EN", "ZH", "TA"]


def test_every_tag_is_named_and_served():
    assert set(TAG_NAMES) == set(NeedTag) == {t for p in PRODUCTS for t in p.primary_tags}


# Ranking


@pytest.mark.parametrize(
    ("needs", "expected"),
    [
        (Needs(tags=[T.MEDICINE_DELIVERY], lift_required=True), ["P01", "P02", "P03"]),
        (Needs(tags=[T.HEAVY_TRANSPORT], lift_required=True), ["P02", "P01", "P03"]),
        (Needs(tags=[T.FOOD_DELIVERY]), ["P03", "P01", "P02"]),
        (Needs(tags=[T.OUTDOOR_PATROL], setting="outdoor"), ["P07", "P13", "P17"]),
        (Needs(tags=[T.DOCUMENT_DIGITISATION]), ["P15"]),
        (Needs(tags=[]), []),
    ],
)
def test_known_scenarios(needs, expected):
    assert ids(needs) == expected


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (Needs(tags=[T.MEDICINE_DELIVERY]), Needs(tags=[T.HEAVY_TRANSPORT])),
        (Needs(tags=[T.VISITOR_RECEPTION]), Needs(tags=[T.SELF_SERVICE_INFORMATION])),
        (Needs(tags=[T.FLOOR_SCRUBBING]), Needs(tags=[T.VACUUMING])),
        (Needs(tags=[T.OUTDOOR_PATROL]), Needs(tags=[T.INDOOR_PATROL])),
    ],
)
def test_overlapping_products_are_told_apart(first, second):
    assert ids(first)[0] != ids(second)[0]


def test_budget_boundaries():
    def outcome(budget):
        [match] = [
            m for m in rank(PRODUCTS, Needs(tags=[T.MEDICINE_DELIVERY], max_budget_rm=budget)) if m.product.id == "P01"
        ]
        return match.exact, match.budget_uncertain

    assert outcome(120_000) == (True, False)
    assert outcome(119_999) == outcome(80_000) == (False, True)
    assert outcome(79_999) == (False, False)


@pytest.mark.parametrize(("hours", "met"), [(9.9, True), (10, True), (10.1, False)])
def test_runtime_boundary(hours, met):
    assert ("P01" in exact(Needs(tags=[T.MEDICINE_DELIVERY], min_runtime_hours=hours))) == met


def test_no_exact_match_for_the_strict_hospital_budget():
    needs = Needs(tags=[T.HEAVY_TRANSPORT], lift_required=True, max_budget_rm=100_000)
    matches = rank(PRODUCTS, needs)
    assert [m.product.id for m in matches] == ["P02", "P01", "P03"] and not any(m.exact for m in matches)
    assert "Over budget" in shortfall(Requirement.BUDGET, matches[0], needs, "en")
    assert "May exceed" in shortfall(Requirement.BUDGET, matches[1], needs, "en")


def test_low_price_never_makes_up_for_a_failed_requirement():
    only_price = Weights(purpose=0, preferences=0, price=100, lead_time=0)
    assert ids(Needs(tags=[T.HEAVY_TRANSPORT], min_payload_kg=100), only_price)[0] == "P02"


def test_preference_affects_order_but_not_eligibility():
    needs = Needs(tags=[T.INDOOR_PATROL], languages=["BM"], preferences=["languages"])
    match = rank(PRODUCTS, needs)[0]
    assert match.exact and match.unmet_preferences == [Requirement.LANGUAGES]
    needs.preferences = []
    assert not rank(PRODUCTS, needs)[0].exact


@pytest.mark.parametrize("tag", list(NeedTag))
def test_first_choice_does_not_depend_on_the_weights(tag):
    needs = Needs(tags=[tag])
    for weights in (Weights(25, 25, 15, 10), Weights(50, 25, 60, 10), Weights(50, 25, 15, 60), Weights(50, 0, 0, 0)):
        assert ids(needs, weights)[0] == ids(needs)[0]


def test_purpose_cannot_be_downgraded_to_a_preference():
    match = rank(PRODUCTS, Needs(tags=[T.HEAVY_TRANSPORT], preferences=["purpose"]))[1]
    assert Requirement.PURPOSE in match.unmet and not match.exact


@pytest.mark.parametrize("language", ["en", "ms"])
def test_every_shortfall_can_be_worded(language):
    needs = Needs(tags=[T.MEDICINE_DELIVERY], setting="outdoor", min_payload_kg=500, min_runtime_hours=48,
                  lift_required=True, languages=["TA"], max_budget_rm=1000, max_lead_time_weeks=1)  # fmt: skip
    for match in rank(PRODUCTS, needs):
        assert all(shortfall(r, match, needs, language) for r in match.unmet)
    assert len(understood(needs, language)) == len(Requirement)


# Workflow and API


def reading(**fields):
    return Understanding(**{"decision": "in_scope", "language": "en", **fields})


def reasons(**texts):
    return Reasons(reasons=[{"product_id": k, "text": v} for k, v in texts.items()])


GOOD = {
    "P01": "It delivers medicine and specimens in locked drawers and can use lifts.",
    "P02": "It can use lifts, but it is made for heavy linen and supplies.",
    "P03": "It carries trays indoors, but it cannot use lifts.",
}
MEDICINE = {"tags": ["medicine_delivery"], "lift_required": True}
NEED = "Our hospital needs to deliver medicine across 3 floors"


def send(client, llm, need=NEED, **body):
    app.dependency_overrides[language_model] = lambda: llm
    try:
        return client.post(URL, json={"need": need, **body})
    finally:
        app.dependency_overrides.clear()


def test_recommendation_separates_exact_and_partial(public, db):
    body = send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()
    assert body["status"] == "recommended"
    assert [p["id"] for p in body["exact"]] == ["P01"] and [p["id"] for p in body["partial"]] == ["P02", "P03"]
    assert body["exact"][0]["reason"] == GOOD["P01"] and body["exact"][0]["price"] == "RM80,000 to RM120,000"
    assert body["exact"][0]["met"] == ["Purpose: delivering medicine or specimens", "Uses lifts"]
    assert body["partial"][0]["met"] == ["Uses lifts"] and body["partial"][1]["met"] == []
    product = BY_ID["P01"]
    assert all(body["exact"][0][f] == getattr(product, f) for f in ("use_case", "setting", "payload_kg", "languages"))
    assert body["exact"][0]["unmet"] == [] and all(p["unmet"] for p in body["partial"])
    entry = db.scalars(select(QueryLog)).one()
    assert (entry.kind, entry.status, entry.sources[0]["product"]) == ("recommendation", "recommended", "P01")
    assert entry.details["needs"]["lift_required"] is True and set(entry.details["scores"]) == {"P01", "P02", "P03"}


def test_model_never_sees_or_picks_products_before_ranking(public):
    llm = FakeLlm(reading(**MEDICINE), reasons(**GOOD))
    send(public, llm)
    assert "CarryBot" not in str(llm.prompts[0]) and "product" not in Understanding.model_fields
    assert set(Understanding.model_json_schema()["required"]) == set(Understanding.model_fields)


@pytest.mark.parametrize(
    "bad",
    [
        "It carries 75 kg of medicine between floors with ease.",
        "Robot ini sesuai untuk penghantaran ubat dan boleh menggunakan lif.",
        "Good.",
    ],
)
def test_bad_reason_is_replaced_by_plain_wording(public, db, bad):
    body = send(public, FakeLlm(reading(**MEDICINE), reasons(**{**GOOD, "P01": bad}))).json()
    assert "meets every stated requirement" in body["exact"][0]["reason"]
    assert body["partial"][0]["reason"] == GOOD["P02"]
    assert db.scalars(select(QueryLog)).one().details["problems"]


def test_ranking_survives_a_failure_while_writing_reasons(public):
    body = send(public, FakeLlm(reading(**MEDICINE), AiError("down"))).json()
    assert [p["id"] for p in body["exact"]] == ["P01"] and body["exact"][0]["reason"]


def test_one_clarifying_question_then_results(public, db):
    question = "What should the robot do for you each day?"
    first = send(public, FakeLlm(reading(question=question)), "We need a robot").json()
    assert first["status"] == "clarifying" and first["message"] == question and first["clarification_id"]

    llm = FakeLlm(reading(**MEDICINE), reasons(**GOOD))
    second = send(public, llm, "deliver medicine between floors", clarification_of=first["clarification_id"]).json()
    assert second["status"] == "recommended" and "We need a robot" in llm.prompts[0][1]
    assert db.scalars(select(QueryLog).order_by(QueryLog.id.desc())).first().parent_id == first["clarification_id"]


def test_never_asks_twice(public):
    first = send(public, FakeLlm(reading()), "We need a robot").json()
    second = send(public, FakeLlm(reading()), "Something good", clarification_of=first["clarification_id"]).json()
    assert second["status"] == "no_match" and "delivering medicine" in second["message"]


def test_question_in_the_wrong_language_is_replaced(public):
    reply = send(
        public, FakeLlm(reading(question="What should it do for the department?")), "Kami mahu robot untuk jabatan"
    )
    assert reply.json()["message"].startswith("Apakah tugas")


def test_another_users_request_cannot_be_continued(client, public):
    first = send(public, FakeLlm(reading()), "We need a robot").json()
    admin = sign_in(client, "ADMIN")
    assert send(admin, FakeLlm(), "carry on", clarification_of=first["clarification_id"]).status_code == 404


def test_uncovered_purpose_and_refusals(public, db):
    assert send(public, FakeLlm(reading(not_covered=True)), "A machine that cooks").json()["status"] == "no_match"
    for decision in ("off_topic", "unsafe", "personal_data"):
        body = send(public, FakeLlm(reading(decision=decision, tags=["aerial_survey"]))).json()
        assert body["status"] == "refused" and body["exact"] == body["partial"] == []
    assert len(db.scalars(select(QueryLog)).all()) == 4


def test_outage_is_controlled_and_logged(public, db):
    assert send(public, FakeLlm(AiError("down"))).status_code == 503
    assert db.scalars(select(QueryLog)).one().status == "error"


def test_signed_out_users_are_refused_and_admin_sees_both_kinds(client, public):
    send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD)))
    client.cookies.clear()
    assert send(client, FakeLlm()).status_code == 401
    entry = sign_in(client, "ADMIN").get("/api/logs").json()["items"][0]
    assert entry["kind"] == "recommendation" and entry["sources"][0]["name"] == "CarryBot M3"


def test_scenario_file_is_consistent():
    cases = json.loads((REPO_ROOT / "backend/evals/recommendations.json").read_text(encoding="utf-8"))["cases"]
    assert len({c["id"] for c in cases}) == len(cases)
    assert {c["first"] for c in cases if "first" in c} == set(BY_ID)


def test_related_purposes_go_both_ways():
    for a in PRODUCTS:
        for b in PRODUCTS:
            assert bool(set(a.related_tags) & set(b.primary_tags)) == bool(set(b.related_tags) & set(a.primary_tags))


@pytest.mark.parametrize(
    ("request_text", "guess", "kept"),
    [
        ("We need to read gauges in electrical substations.", "indoor", None),
        ("Konsultasi video kepada penduduk di kawasan luar bandar", "outdoor", None),
        ("Patrol the outdoor perimeter of our depot", "outdoor", "outdoor"),
        ("Rondaan malam di dalam bangunan pejabat", "indoor", "indoor"),
        ("Rondaan di luar bangunan", "outdoor", "outdoor"),
    ],
)
def test_guessed_setting_is_ignored(public, db, request_text, guess, kept):
    llm = FakeLlm(reading(tags=["equipment_inspection"], setting=guess), reasons())
    send(public, llm, request_text)
    details = db.scalars(select(QueryLog)).one().details
    assert details["needs"]["setting"] == kept and bool(details["notes"]) == (kept is None)

import json

import pytest
from sqlalchemy import select

from app.ai.gemini import AiError
from app.ai.recommender.catalogue import NeedTag, load_catalogue
from app.ai.recommender.graph import Reasons, Understanding, interpret
from app.ai.recommender.ranking import Needs, Requirement, Weights, rank, recommended
from app.ai.recommender.texts import CATEGORIES, TAG_NAMES, explain_unmet, gap, headline, label, not_checked
from app.api.recommendations import language_model
from app.core.config import REPO_ROOT, get_settings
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


HOSPITAL = Needs(tags=[T.MEDICINE_DELIVERY], lift_required=True)


def classes(needs):
    return {m.product.id: m.match.value for m in rank(PRODUCTS, needs)}


@pytest.mark.parametrize(
    ("needs", "expected"),
    [
        # A tray robot that cannot use lifts meets nothing here, so it is not a partial match.
        (HOSPITAL, {"P01": "exact", "P02": "alternative", "P03": "excluded"}),
        # Until the user confirms the lift, it is not checked, and P02 has nothing in its favour.
        (HOSPITAL.model_copy(update={"assumed": ["lift"]}), {"P01": "exact", "P02": "excluded", "P03": "excluded"}),
        # Being cheap is not a reason to recommend a canteen robot for medicine.
        (
            Needs(tags=[T.MEDICINE_DELIVERY], max_budget_rm=100_000),
            {"P01": "partial", "P02": "excluded", "P03": "excluded"},
        ),
        # Most of the catalogue works indoors, so that says nothing either.
        (
            Needs(tags=[T.INDOOR_PATROL], setting="indoor"),
            {"P08": "exact", "P13": "excluded", "P07": "excluded"},
        ),
        # Few products speak Tamil, so a kiosk that does is a real alternative.
        (
            Needs(tags=[T.VISITOR_RECEPTION], languages=["TA"]),
            {"P04": "exact", "P05": "alternative", "P06": "excluded"},
        ),
        # Half of a double purpose is a partial match.
        (
            Needs(tags=[T.MEDICINE_DELIVERY, T.HEAVY_TRANSPORT]),
            {"P01": "partial", "P02": "partial", "P03": "excluded"},
        ),
        # One broad need: any of its purposes is enough.
        (
            Needs(tags=[T.MEDICINE_DELIVERY, T.HEAVY_TRANSPORT, T.FOOD_DELIVERY], any_purpose=True),
            {"P01": "exact", "P02": "exact", "P03": "exact"},
        ),
        (Needs(tags=[T.DOCUMENT_DIGITISATION]), {"P15": "exact"}),
        (Needs(tags=[]), {}),
    ],
)
def test_classes_follow_the_rules(needs, expected):
    assert classes(needs) == expected


@pytest.mark.parametrize("tag", list(NeedTag))
@pytest.mark.parametrize(
    "extra", [{}, {"lift_required": True}, {"min_payload_kg": 10}, {"max_budget_rm": 60_000}, {"languages": ["TA"]}]
)
def test_nothing_is_recommended_without_a_reason(tag, extra):
    """The rule behind issue 12, for every purpose in the catalogue."""
    shown = recommended(rank(PRODUCTS, Needs(tags=[tag], **extra)))
    assert len(shown) <= 3
    for m in shown:
        assert any(c.met for c in m.criteria)
        if m.match == "exact":
            assert all(c.met for c in m.mandatory)
        elif m.match == "partial":
            assert m.serves_purpose
        else:
            assert m.distinctive and not m.serves_purpose


def test_unknown_information_is_never_treated_as_met():
    needs = Needs(tags=[T.DOCUMENT_DIGITISATION], setting="indoor", unsupported=["100% accuracy"])
    [match] = rank(PRODUCTS, needs)
    assert [c.result.value for c in match.criteria] == ["met", "unknown", "unknown"] and match.match == "partial"
    assert "Meets 1 of 3" in headline(match, needs, "en")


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


def result(needs, product, requirement):
    [match] = [m for m in rank(PRODUCTS, needs) if m.product.id == product]
    return next(c.result.value for c in match.criteria if c.requirement == requirement)


def test_budget_boundaries():
    def outcome(budget):
        return result(Needs(tags=[T.MEDICINE_DELIVERY], max_budget_rm=budget), "P01", Requirement.BUDGET)

    assert outcome(120_000) == "met"
    assert outcome(119_999) == outcome(80_000) == "unknown"  # it depends on the quotation
    assert outcome(79_999) == "not_met"


@pytest.mark.parametrize(("hours", "met"), [(9.9, True), (10, True), (10.1, False)])
def test_runtime_boundary(hours, met):
    assert ("P01" in exact(Needs(tags=[T.MEDICINE_DELIVERY], min_runtime_hours=hours))) == met


def test_no_exact_match_for_the_strict_hospital_budget():
    needs = Needs(tags=[T.HEAVY_TRANSPORT], lift_required=True, max_budget_rm=100_000)
    matches = rank(PRODUCTS, needs)
    assert [(m.product.id, m.match) for m in recommended(matches)] == [("P02", "partial"), ("P01", "alternative")]
    assert headline(matches[0], needs, "en") == "Meets 2 of 3. Over budget: RM150,000 to RM220,000."
    assert headline(matches[1], needs, "en").startswith("Meets 1 of 3. Not designed for moving heavy linen")
    assert explain_unmet(matches, needs, "en") == [
        ("out_of_range", "Budget up to RM100,000: prices for this purpose start at RM150,000.")
    ]


def test_headline_claims_only_what_was_checked():
    match = rank(PRODUCTS, HOSPITAL)[0]
    assert headline(match, HOSPITAL, "en") == "Meets the 2 requirements we checked."
    assert headline(match, HOSPITAL, "ms") == "Memenuhi 2 keperluan yang disemak."
    alternative = rank(PRODUCTS, HOSPITAL)[1]
    assert headline(alternative, HOSPITAL, "en") == "Meets 1 of 2. Not designed for delivering medicine or specimens."
    assumed = HOSPITAL.model_copy(update={"assumed": ["lift"]})
    assert not_checked(assumed, "en")[0] == "whether it must use lifts"


def test_low_price_never_makes_up_for_a_failed_requirement():
    only_price = Weights(purpose=0, preferences=0, price=100, lead_time=0)
    assert ids(Needs(tags=[T.HEAVY_TRANSPORT], min_payload_kg=100), only_price)[0] == "P02"


def test_preference_affects_order_but_not_eligibility():
    needs = Needs(tags=[T.INDOOR_PATROL], languages=["BM"], preferences=["languages"])
    match = rank(PRODUCTS, needs)[0]
    assert match.exact and [c.met for c in match.criteria if c.preferred] == [False]
    assert "Meets 1 of 2" in headline(match, needs, "en")
    needs.preferences = []
    assert not rank(PRODUCTS, needs)[0].exact


@pytest.mark.parametrize("tag", list(NeedTag))
def test_first_choice_does_not_depend_on_the_weights(tag):
    needs = Needs(tags=[tag])
    for weights in (Weights(25, 25, 15, 10), Weights(50, 25, 60, 10), Weights(50, 25, 15, 60), Weights(50, 0, 0, 0)):
        assert ids(needs, weights)[0] == ids(needs)[0]


def test_purpose_cannot_be_downgraded_to_a_preference():
    match = rank(PRODUCTS, Needs(tags=[T.HEAVY_TRANSPORT], preferences=["purpose"]))[1]
    assert not match.exact and match.mandatory


@pytest.mark.parametrize("language", ["en", "ms"])
def test_every_check_and_reason_can_be_worded(language):
    needs = Needs(tags=[T.MEDICINE_DELIVERY], setting="outdoor", min_payload_kg=500, min_runtime_hours=48,
                  lift_required=True, languages=["TA"], max_budget_rm=1000, max_lead_time_weeks=1,
                  unsupported=["ISO"])  # fmt: skip
    matches = rank(PRODUCTS, needs)
    for match in matches:
        assert all(label(c, needs, language) and gap(c, match.product, needs, language) for c in match.criteria)
        assert len(match.criteria) == len(Requirement)
    assert len(explain_unmet(matches, needs, language)) == 7  # purpose and lift are met by P01
    for tag in NeedTag:
        assert len(not_checked(Needs(tags=[tag]), language)) >= 3


# Reading the request


@pytest.mark.parametrize(
    ("words", "assumed", "basis"),
    [
        ("Our hospital needs to deliver medicine across 3 floors", True, "3 floors"),
        ("Hantar ubat ke wad di tiga tingkat", True, "tiga tingkat"),
        ("Deliver medicine and it must use the lift, we have 3 floors", False, None),
        ("Hantar ubat, mesti boleh guna lif", False, None),
    ],
)
def test_floors_are_an_assumption_and_only_words_about_lifts_are_a_requirement(words, assumed, basis):
    for guess in (True, None):
        needs, why, _ = interpret(reading(**{**MEDICINE, "lift_required": guess}), words)
        assert (needs.assumed == ["lift"]) == assumed and why.get("lift") == basis
    if not assumed:
        assert interpret(reading(**MEDICINE), words)[0].lift_required


def test_guesses_without_words_behind_them_are_dropped():
    guess = reading(**{**MEDICINE, "setting": "indoor", "min_payload_kg": 20, "max_budget_rm": 5000})
    needs, _, notes = interpret(guess, "A robot to deliver medicine")
    assert (needs.setting, needs.min_payload_kg, needs.max_budget_rm, needs.lift_required) == (None,) * 4
    assert len(notes) == 4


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


def test_floors_are_shown_as_an_assumption_and_one_good_match_is_enough(public, db):
    body = send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()
    assert (body["status"], body["outcome"], body["request"]) == ("recommended", "matched", NEED)
    assert [(p["id"], p["match"]) for p in body["products"]] == [("P01", "exact")]
    [product] = body["products"]
    assert product["reason"] == GOOD["P01"] and product["price"] == "RM80,000 to RM120,000"
    assert product["headline"] == "Meets the 1 requirement we checked."
    assert [(r["key"], r["state"], r["basis"]) for r in body["requirements"]] == [
        ("purpose", "stated", None),
        ("lift", "assumed", "3 floors"),
    ]
    assert body["not_checked"][0] == "whether it must use lifts"
    assert [(c["id"], c["reason"]) for c in body["considered"]] == [
        ("P03", "Not designed for delivering medicine or specimens."),
        ("P02", "Not designed for delivering medicine or specimens."),
    ]
    assert all(product[f] == getattr(BY_ID["P01"], f) for f in ("use_case", "setting", "payload_kg", "languages"))
    entry = db.scalars(select(QueryLog)).one()
    assert (entry.kind, entry.status, entry.sources[0]["match"]) == ("recommendation", "recommended", "exact")
    # Every class can be traced to its checks.
    assert entry.details["checks"]["P01"] == {**entry.details["checks"]["P01"], "class": "exact"}
    assert entry.details["checks"]["P03"]["results"] == ["purpose:medicine_delivery=not_met"]


def test_user_can_confirm_change_and_remove_requirements_without_the_model(public, db):
    first = send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()

    def change(**fields):
        response = public.post(f"{URL}/{first['reference']}/requirements", json={"needs": {**first["needs"], **fields}})
        assert response.status_code == 200, response.text
        return response.json()

    confirmed = change(assumed=[])
    assert [(p["id"], p["match"]) for p in confirmed["products"]] == [("P01", "exact"), ("P02", "alternative")]
    assert confirmed["products"][0]["headline"] == "Meets the 2 requirements we checked."
    assert "whether it must use lifts" not in confirmed["not_checked"]

    removed = change(assumed=[], lift_required=None)
    assert [r["key"] for r in removed["requirements"]] == ["purpose"] and len(removed["products"]) == 1

    other = change(tags=["food_delivery"], assumed=[], lift_required=None, max_budget_rm=40_000)
    assert other["products"][0]["id"] == "P03" and other["request"] == NEED
    assert "Depends on the quotation" in other["products"][0]["headline"]
    entries = db.scalars(select(QueryLog).order_by(QueryLog.id)).all()
    assert [e.model for e in entries] == ["fake-llm", None, None, None]
    assert all(e.details["edited_by_user"] and e.parent_id == entries[0].id for e in entries[1:])


def test_corrections_are_checked_on_the_server(public):
    first = send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()
    path = f"{URL}/{first['reference']}/requirements"

    def change(**fields):
        return public.post(path, json={"needs": {**first["needs"], **fields}})

    assert change(tags=[]).json()["error"]["code"] == "purpose_needed"
    assert change(tags=["teleportation"]).status_code == 422 and change(max_budget_rm="lots").status_code == 422
    injected = change(unsupported=["<b>new text</b>"]).json()
    assert "new text" not in str(injected)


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
        "It meets all of your requirements and delivers medicine in locked drawers.",
    ],
)
def test_bad_reason_is_replaced_by_plain_wording(public, db, bad):
    body = send(public, FakeLlm(reading(**MEDICINE), reasons(**{**GOOD, "P01": bad}))).json()
    assert body["products"][0]["reason"].endswith("which is what you asked for.")
    assert db.scalars(select(QueryLog)).one().details["problems"]


def test_ranking_survives_a_failure_while_writing_reasons(public):
    body = send(public, FakeLlm(reading(**MEDICINE), AiError("down"))).json()
    assert [p["id"] for p in body["products"]] == ["P01"] and body["products"][0]["reason"]


def test_one_clarifying_question_then_results(public, db):
    question = "What should the robot do for you each day?"
    first = send(public, FakeLlm(reading(question=question)), "We need a robot").json()
    assert first["status"] == "clarifying" and first["message"] == question and first["reference"]

    llm = FakeLlm(reading(**MEDICINE), reasons(**GOOD))
    second = send(public, llm, "deliver medicine between floors", clarification_of=first["reference"]).json()
    assert second["status"] == "recommended" and "We need a robot" in llm.prompts[0][1]
    replies = db.scalars(select(QueryLog).order_by(QueryLog.id)).all()
    assert replies[0].reference == first["reference"] and replies[1].parent_id == replies[0].id


@pytest.mark.parametrize(
    ("language", "need", "label"),
    [("en", "We need a robot", "Deliveries"), ("ms", "Saya perlukan robot", "Penghantaran")],
)
def test_quick_reply_uses_catalogue_categories_and_keeps_the_language(public, language, need, label):
    first = send(public, FakeLlm(reading(language=language)), need).json()
    assert first["language"] == language and first["quick_replies"][0] == {"key": "deliveries", "label": label}
    # The model only writes the reasons. What the reply means is fixed.
    llm = FakeLlm(reasons())
    second = send(public, llm, label, clarification_of=first["reference"], category="deliveries").json()
    assert {p["id"] for p in second["products"]} == {"P01", "P02", "P03"} and len(llm.prompts) == 1
    assert {p["match"] for p in second["products"]} == {"exact"} and second["language"] == language


def test_quick_replies_cover_real_products():
    for names, tags in CATEGORIES.values():
        assert set(names) == {"en", "ms"} and all(any(t in p.primary_tags for p in PRODUCTS) for t in tags)


def test_unknown_quick_reply_is_refused(public):
    first = send(public, FakeLlm(reading()), "We need a robot").json()
    assert send(public, FakeLlm(), "x y", clarification_of=first["reference"], category="weapons").status_code == 422
    assert send(public, FakeLlm(), "x y", category="deliveries").status_code == 422


def test_never_asks_twice(public):
    first = send(public, FakeLlm(reading()), "We need a robot").json()
    second = send(public, FakeLlm(reading()), "Something good", clarification_of=first["reference"]).json()
    assert (second["status"], second["outcome"]) == ("no_match", "still_vague") and second["quick_replies"]


def test_question_in_the_wrong_language_is_replaced(public):
    reply = send(
        public, FakeLlm(reading(question="What should it do for the department?")), "Kami mahu robot untuk jabatan"
    )
    assert reply.json()["message"].startswith("Apakah tugas")


def test_another_users_request_cannot_be_continued(client, public):
    first = send(public, FakeLlm(reading()), "We need a robot").json()
    admin = sign_in(client, "ADMIN")
    assert send(admin, FakeLlm(), "carry on", clarification_of=first["reference"]).status_code == 404


def test_uncovered_purpose_and_refusals(public, db):
    cooks = send(public, FakeLlm(reading(not_covered=True)), "A machine that cooks").json()
    assert cooks["outcome"] == "not_covered" and "delivering medicine" in cooks["message"] and not cooks["products"]
    for decision in ("off_topic", "unsafe", "personal_data"):
        body = send(public, FakeLlm(reading(decision=decision, tags=["aerial_survey"]))).json()
        assert (body["status"], body["outcome"]) == ("refused", decision) and body["products"] == body[
            "considered"
        ] == []
    assert len(db.scalars(select(QueryLog)).all()) == 4


def test_outage_is_controlled_and_logged(public, db):
    assert send(public, FakeLlm(AiError("down"))).status_code == 503
    assert db.scalars(select(QueryLog)).one().status == "error"


IMPOSSIBLE = "AI document processing under RM50 for life, 100% accuracy and an AI consciousness certification"


def test_no_match_explains_each_check_and_offers_a_wider_search(public):
    wants = {"tags": ["document_digitisation"], "max_budget_rm": 50, "unsupported": ["100% accuracy", "certification"]}
    body = send(public, FakeLlm(reading(**wants)), IMPOSSIBLE).json()
    assert (body["status"], body["outcome"], body["products"]) == ("no_match", "unmet", [])
    assert body["message"] == "No product in the catalogue meets all of these requirements."
    assert [(e["kind"], e["text"]) for e in body["explanation"]] == [
        ("out_of_range", "Budget up to RM50: prices for this purpose start at RM50,000."),
        ("no_evidence", "The catalogue has no information about: 100% accuracy; certification."),
    ]
    assert body["considered"][0]["id"] == "P15" and body["considered"][0]["reason"].startswith("Meets 1 of 4")
    wider = public.post(f"{URL}/{body['reference']}/requirements", json={"needs": body["relaxed"]}).json()
    assert [(p["id"], p["match"]) for p in wider["products"]] == [("P15", "exact")]


# Visitors


def test_visitor_can_use_the_whole_journey_but_nothing_else(client, db):
    client.cookies.clear()
    first = send(client, FakeLlm(reading()), "We need a robot").json()
    llm = FakeLlm(reading(**MEDICINE), reasons(**GOOD))
    second = send(client, llm, "Deliver medicine", clarification_of=first["reference"]).json()
    assert second["products"][0]["id"] == "P01"
    path = f"{URL}/{second['reference']}/requirements"
    assert client.post(path, json={"needs": second["needs"]}).status_code == 200
    assert client.post("/api/feedback", json={"reference": second["reference"], "helpful": True}).status_code == 204
    entry = db.scalars(select(QueryLog)).first()
    assert entry.user_id is None and len(entry.visitor) == 64
    assert entry.visitor not in str(client.cookies) and client.cookies["portal_visitor"] not in str(vars(entry))
    for method, blocked in (
        ("POST", "/api/questions"), ("GET", "/api/documents"), ("GET", "/api/documents/searchable"),
        ("GET", "/api/documents/1/file"), ("GET", "/api/logs"), ("GET", "/api/logs/export"),
    ):  # fmt: skip
        assert client.request(method, blocked).status_code == 401, blocked


def test_visitor_cannot_read_or_continue_what_another_person_asked(client, public):
    theirs = send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()
    client.cookies.clear()
    path = f"{URL}/{theirs['reference']}/requirements"
    unknown = client.post(f"{URL}/{'0' * 32}/requirements", json={"needs": theirs["needs"]})
    stolen = client.post(path, json={"needs": theirs["needs"]})
    assert stolen.status_code == unknown.status_code == 404
    assert stolen.json()["error"]["message"] == unknown.json()["error"]["message"]
    feedback = client.post("/api/feedback", json={"reference": theirs["reference"], "helpful": False})
    assert feedback.status_code == 404


def test_visitor_limits(client, monkeypatch):
    client.cookies.clear()
    ask = lambda: send(client, FakeLlm(reading(decision="off_topic"))).status_code  # noqa: E731
    assert [ask() for _ in range(6)] == [200] * 5 + [429]
    codes = []
    for _ in range(20):  # a new browser each time, from one address
        client.cookies.clear()
        codes.append(ask())
    assert codes.count(200) == 15 and codes[-1] == 429


def test_visitors_share_a_daily_limit_that_does_not_affect_accounts(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "visitor_requests_per_day", 1)
    client.cookies.clear()
    refuse = lambda: FakeLlm(reading(decision="off_topic"))  # noqa: E731
    assert send(client, refuse()).status_code == 200
    blocked = send(client, refuse())
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "daily_limit"
    assert send(sign_in(client, "PUBLIC"), refuse()).status_code == 200


def test_admin_sees_visitors_without_identity(client, public):
    client.cookies.clear()
    send(client, FakeLlm(reading(**MEDICINE), reasons(**GOOD)))
    [entry] = sign_in(client, "ADMIN").get("/api/logs").json()["items"]
    assert (entry["kind"], entry["user"], entry["sources"][0]["name"]) == ("recommendation", "visitor", "CarryBot M3")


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

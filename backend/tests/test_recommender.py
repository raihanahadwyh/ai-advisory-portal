import json
from enum import StrEnum

import pytest
from sqlalchemy import select

from app.ai.gemini import AiError
from app.ai.recommender.catalogue import read_catalogue
from app.ai.recommender.description import describes
from app.ai.recommender.graph import Reasons, Understanding, interpret
from app.ai.recommender.purposes import supplied
from app.ai.recommender.ranking import TOP, Needs, Requirement, Weights, rank
from app.ai.recommender.texts import count, explain_unmet, facts, gap, label, main_gap
from app.api.recommendations import language_model
from app.core.config import REPO_ROOT
from app.database.models import ProductRecord, QueryLog
from app.main import app
from tests.conftest import sign_in
from tests.fakes import FakeLlm

URL = "/api/recommendations"
T = StrEnum("T", {key.upper(): key for key in supplied().purposes})  # the purposes of the supplied catalogue
PRODUCTS = read_catalogue("catalogue.csv", (REPO_ROOT / "data" / "catalogue.csv").read_bytes(), supplied())[1]
BY_ID = {p.id: p for p in PRODUCTS}


def ids(needs, weights=None):
    return [m.product.id for m in rank(PRODUCTS, needs, weights)]


def top(needs):
    return [(m.product.id, m.match.value) for m in rank(PRODUCTS, needs)[:TOP]]


def first(needs):
    return rank(PRODUCTS, needs)[0]


def meets_all(match):
    return all(c.met for c in match.mandatory)


# Catalogue


def test_catalogue_matches_the_official_file(client, db):
    assert len(PRODUCTS) == 18 and db.query(ProductRecord).count() == 18
    p01, p13, p17 = BY_ID["P01"], BY_ID["P13"], BY_ID["P17"]
    assert (p01.price_min, p01.price_max, p01.payload_kg, p01.lift) == (80_000, 120_000, 30, True)
    assert p13.price_per_site and not p01.price_per_site and p17.runtime_hours == 0.7
    assert BY_ID["P04"].languages == ["BM", "EN", "ZH", "TA"]


def test_every_tag_is_named_and_served():
    assert set(T) == {t for p in PRODUCTS for t in p.primary_tags}


# Ranking


HOSPITAL = Needs(tags=[T.MEDICINE_DELIVERY], lift_required=True)


@pytest.mark.parametrize(
    ("needs", "expected"),
    [
        (HOSPITAL, [("P01", "best"), ("P02", "related"), ("P03", "related")]),
        # An unconfirmed lift is not counted, but the robot that can use lifts still goes first.
        (HOSPITAL.model_copy(update={"assumed": ["lift"]}), [("P01", "best"), ("P02", "related"), ("P03", "related")]),
        # Few products speak Tamil, so the kiosk that does goes before the one that does not.
        (
            Needs(tags=[T.VISITOR_RECEPTION], languages=["TA"]),
            [("P04", "best"), ("P05", "related"), ("P06", "related")],
        ),
        # Half of a double purpose is still made for the purpose.
        (
            Needs(tags=[T.MEDICINE_DELIVERY, T.HEAVY_TRANSPORT]),
            [("P01", "best"), ("P02", "alternative"), ("P03", "related")],
        ),
        # One broad need: any of its purposes is enough.
        (
            Needs(tags=[T.MEDICINE_DELIVERY, T.HEAVY_TRANSPORT, T.FOOD_DELIVERY], any_purpose=True),
            [("P03", "best"), ("P01", "alternative"), ("P02", "alternative")],
        ),
        (Needs(tags=[T.DOCUMENT_DIGITISATION]), [("P15", "best"), ("P14", "related"), ("P05", "related")]),
    ],
)
def test_top_three_and_their_labels(needs, expected):
    assert top(needs) == expected


@pytest.mark.parametrize("purpose", ["known", "not_covered", "unclear"])
@pytest.mark.parametrize("tag", list(T))
@pytest.mark.parametrize(
    "extra", [{}, {"lift_required": True}, {"min_payload_kg": 900}, {"max_budget_rm": 50}, {"languages": ["TA"]}]
)
def test_always_three_and_the_label_is_honest(tag, extra, purpose):
    """However unrealistic the request, for every purpose in the catalogue."""
    shown = rank(PRODUCTS, Needs(tags=[tag], purpose=purpose, **extra))[:TOP]
    assert len(shown) == 3
    for position, m in enumerate(shown):
        if purpose != "known" or tag not in m.product.primary_tags:
            assert m.match == "related" and main_gap(m, Needs(tags=[tag], purpose=purpose, **extra), "en")
        else:
            assert m.match == ("alternative" if position else "best")


def test_every_purpose_has_at_least_two_near_products():
    """So ranks 2 and 3 are never products from an unrelated field."""
    for tag in T:
        assert all(m.distance < 3 for m in rank(PRODUCTS, Needs(tags=[tag]))[:TOP]), tag
        related = [p for p in PRODUCTS if tag in p.related_tags]
        assert (len(related) < 2) == bool(supplied().near(tag))


# The product description


def test_sms_alerts_are_found_in_the_description():
    """The bug: the page said that SMS alerts were not in the catalogue, below a description that has them."""
    needs = Needs(tags=[T.QUEUE_MANAGEMENT], unsupported=["SMS alerts"])
    match = first(needs)
    assert match.product.id == "P14" and count(match, "en") == "Meets 2 of 2" and main_gap(match, needs, "en") is None
    assert count(match, "ms") == "Memenuhi 2 daripada 2"


@pytest.mark.parametrize(
    ("product", "phrases"),
    [
        ("P01", ["locked drawers", "laci berkunci", "specimen delivery"]),
        ("P02", ["linen", "across floors"]),
        ("P03", ["food trays", "dulang makanan"]),
        ("P04", ["wayfinding"]),
        ("P05", ["self-service", "layan diri"]),
        ("P06", ["animated avatar", "avatar beranimasi", "call centre overflow", "take overflow calls"]),
        ("P07", ["thermal camera", "kamera terma"]),
        ("P08", ["night patrol", "rondaan malam", "night operation", "anomaly alerts", "amaran keganjilan"]),
        ("P09", ["gauge reading", "bacaan tolok", "check temperatures", "memeriksa suhu"]),
        ("P10", ["floor scrubbing"]),
        ("P11", ["vacuuming"]),
        ("P12", ["UV-C disinfection", "nyahjangkit UV-C"]),
        ("P13", ["crowd counting", "mengira orang ramai", "safety alerts", "amaran keselamatan"]),
        ("P14", ["SMS alerts", "SMS notifications to customers", "makluman SMS kepada orang ramai", "janji temu"]),
        ("P15", ["OCR", "document search", "carian dokumen"]),
        ("P16", ["video consultation", "konsultasi video"]),
        ("P17", ["aerial survey"]),
        ("P18", ["coding lessons", "STEM"]),
    ],
)
def test_every_description_agrees_with_its_checks(product, phrases):
    for phrase in phrases:
        having = [p.id for p in PRODUCTS if describes(p.use_case, phrase)]
        assert product in having and len(having) == 1, (phrase, having)


@pytest.mark.parametrize(
    "phrase",
    [
        "100% accuracy",
        "ISO certified",
        "no SMS alerts",
        "tanpa makluman SMS",
        "WhatsApp alerts",
        "the system",
        "check blood pressure",
        "temperature below 5 degrees",
    ],
)
def test_what_a_description_does_not_say_is_not_assumed(phrase):
    assert not any(describes(p.use_case, phrase) for p in PRODUCTS)


def test_software_has_no_robot_facts():
    for p in PRODUCTS:
        robot = {"runtime", "uses_lifts", "payload"} & set(facts(p, "en"))
        assert bool(robot) == (p.category != "Software")


def test_unknown_information_is_never_treated_as_met():
    needs = Needs(tags=[T.DOCUMENT_DIGITISATION], setting="indoor", unsupported=["100% accuracy"])
    match = first(needs)
    assert [c.result.value for c in match.criteria] == ["met", "unknown", "unknown"]
    assert count(match, "en") == "Meets 1 of 3" and main_gap(match, needs, "en") == "Listed setting: Cloud/On-premise"


@pytest.mark.parametrize(
    ("one", "other"),
    [
        (Needs(tags=[T.MEDICINE_DELIVERY]), Needs(tags=[T.HEAVY_TRANSPORT])),
        (Needs(tags=[T.VISITOR_RECEPTION]), Needs(tags=[T.SELF_SERVICE_INFORMATION])),
        (Needs(tags=[T.FLOOR_SCRUBBING]), Needs(tags=[T.VACUUMING])),
        (Needs(tags=[T.OUTDOOR_PATROL]), Needs(tags=[T.INDOOR_PATROL])),
    ],
)
def test_overlapping_products_are_told_apart(one, other):
    assert ids(one)[0] != ids(other)[0]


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
    assert meets_all(first(Needs(tags=[T.MEDICINE_DELIVERY], min_runtime_hours=hours))) == met


def test_strict_hospital_budget_shows_the_gaps():
    needs = Needs(tags=[T.HEAVY_TRANSPORT], lift_required=True, max_budget_rm=100_000)
    matches = rank(PRODUCTS, needs)
    assert top(needs) == [("P02", "best"), ("P01", "related"), ("P03", "related")]
    assert count(matches[0], "en") == "Meets 2 of 3"
    assert main_gap(matches[0], needs, "en") == "Over budget: RM150,000 to RM220,000"
    assert main_gap(matches[1], needs, "en") == "Not designed for moving heavy linen or supplies"
    assert explain_unmet(matches, needs, "en") == [
        ("out_of_range", "Budget up to RM100,000: prices for this purpose start at RM150,000.")
    ]


def test_low_price_never_makes_up_for_a_failed_requirement():
    only_price = Weights(purpose=0, preferences=0, price=100, lead_time=0)
    assert ids(Needs(tags=[T.HEAVY_TRANSPORT], min_payload_kg=100), only_price)[0] == "P02"


def test_preference_affects_order_but_not_eligibility():
    needs = Needs(tags=[T.INDOOR_PATROL], languages=["BM"], preferences=["languages"])
    match = first(needs)
    assert meets_all(match) and [c.met for c in match.criteria if c.preferred] == [False]
    assert count(match, "en") == "Meets 1 of 2" and main_gap(match, needs, "en") == "Does not have BM"
    needs.preferences = []
    assert not meets_all(first(needs))


@pytest.mark.parametrize("tag", list(T))
def test_first_choice_does_not_depend_on_the_weights(tag):
    needs = Needs(tags=[tag])
    for weights in (Weights(25, 25, 15, 10), Weights(50, 25, 60, 10), Weights(50, 25, 15, 60), Weights(50, 0, 0, 0)):
        assert ids(needs, weights)[0] == ids(needs)[0]


def test_purpose_cannot_be_downgraded_to_a_preference():
    match = rank(PRODUCTS, Needs(tags=[T.HEAVY_TRANSPORT], preferences=["purpose"]))[1]
    assert match.match == "related" and match.mandatory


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
        needs, why, _ = interpret(reading(**{**MEDICINE, "lift_required": guess}), words, PRODUCTS)
        assert (needs.assumed == ["lift"]) == assumed and why.get("lift") == basis
    if not assumed:
        assert interpret(reading(**MEDICINE), words, PRODUCTS)[0].lift_required


def test_floors_say_nothing_about_software():
    needs, why, _ = interpret(reading(tags=["document_digitisation"]), "Digitise the records of our 3 floors", PRODUCTS)
    assert needs.lift_required is None and needs.assumed == [] and why == {}


def test_guesses_without_words_behind_them_are_dropped():
    guess = reading(**{**MEDICINE, "setting": "indoor", "min_payload_kg": 20, "max_budget_rm": 5000})
    needs, _, notes = interpret(guess, "A robot to deliver medicine", PRODUCTS)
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


def test_hospital_request_gets_three_ranked_products(public, db):
    body = send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()
    assert (body["status"], body["outcome"], body["request"]) == ("recommended", "matched", NEED)
    assert [(p["id"], p["match"]) for p in body["products"]] == [
        ("P01", "best"),
        ("P02", "related"),
        ("P03", "related"),
    ]
    assert [p["reason"] for p in body["products"]] == [GOOD["P01"], GOOD["P02"], GOOD["P03"]]
    assert body["lead"] == "For delivering medicine or specimens, the closest match is CarryBot M3."
    product, second, _ = body["products"]
    assert product["price"] == "RM80,000 to RM120,000"
    assert (product["count"], product["gap"]) == ("Meets 1 of 1", None)
    assert (second["count"], second["gap"]) == ("Meets 0 of 1", "not designed for delivering medicine or specimens")
    assert [(r["key"], r["state"], r["basis"]) for r in body["requirements"]] == [
        ("purpose", "stated", None),
        ("lift", "assumed", "3 floors"),
    ]
    assert not {"considered", "not_checked"} & set(body)
    assert all(product[f] == getattr(BY_ID["P01"], f) for f in ("use_case", "setting", "payload_kg", "languages"))
    entry = db.scalars(select(QueryLog)).one()
    assert (entry.kind, entry.status) == ("recommendation", "recommended")
    assert [s["match"] for s in entry.sources] == ["best", "related", "related"]
    # Every label can be traced to its checks.
    assert entry.details["checks"]["P01"] == {**entry.details["checks"]["P01"], "class": "best"}
    assert entry.details["checks"]["P03"]["results"] == ["purpose:medicine_delivery=not_met"]


@pytest.mark.parametrize(
    ("language", "need", "phrase", "expected", "detail"),
    [
        (
            "en",
            "We want a queue system with SMS alerts.",
            "SMS alerts",
            "Meets 2 of 2",
            "stated in the product description",
        ),
        (
            "ms",
            "Kami mahu sistem giliran dengan makluman SMS.",
            "makluman SMS",
            "Memenuhi 2 daripada 2",
            "dinyatakan dalam keterangan produk",
        ),
    ],
)
def test_queue_with_sms_meets_two_of_two(public, language, need, phrase, expected, detail):
    llm = FakeLlm(reading(language=language, tags=["queue_management"], unsupported=[phrase]), reasons())
    body = send(public, llm, need).json()
    assert body["message"] is None and body["language"] == language and len(body["products"]) == 3
    best = body["products"][0]
    assert (best["id"], best["match"], best["count"], best["gap"]) == ("P14", "best", expected, None)
    assert (best["criteria"][1]["result"], best["criteria"][1]["detail"]) == ("met", detail)


def test_user_can_confirm_change_and_remove_requirements_without_the_model(public, db):
    first = send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()

    def change(**fields):
        response = public.post(f"{URL}/{first['reference']}/requirements", json={"needs": {**first["needs"], **fields}})
        assert response.status_code == 200, response.text
        return response.json()

    confirmed = change(assumed=[])
    assert [p["count"] for p in confirmed["products"]] == ["Meets 2 of 2", "Meets 1 of 2", "Meets 0 of 2"]

    removed = change(assumed=[], lift_required=None)
    assert [r["key"] for r in removed["requirements"]] == ["purpose"] and len(removed["products"]) == 3

    other = change(tags=["food_delivery"], assumed=[], lift_required=None, max_budget_rm=40_000)
    assert other["products"][0]["id"] == "P03" and other["request"] == NEED
    assert "depends on the quotation" in other["products"][0]["gap"]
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


@pytest.mark.parametrize("claim", ["It is a good match for hospitals.", "It matches this need in a hospital."])
def test_a_related_option_is_never_called_a_match(public, claim):
    body = send(public, FakeLlm(reading(**MEDICINE), reasons(**{**GOOD, "P02": claim}))).json()
    assert body["products"][1]["reason"].endswith("It is one of the closest products in the catalogue.")


def test_ranking_survives_a_failure_while_writing_reasons(public):
    body = send(public, FakeLlm(reading(**MEDICINE), AiError("down"))).json()
    assert [p["id"] for p in body["products"]] == ["P01", "P02", "P03"] and all(p["reason"] for p in body["products"])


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
    assert [p["match"] for p in second["products"]] == ["best", "alternative", "alternative"]
    assert second["language"] == language


def test_quick_replies_cover_real_products():
    for names, tags in supplied().quick_replies().values():
        assert names.en and names.ms and all(any(t in p.primary_tags for p in PRODUCTS) for t in tags)


def test_unknown_quick_reply_is_refused(public):
    first = send(public, FakeLlm(reading()), "We need a robot").json()
    assert send(public, FakeLlm(), "x y", clarification_of=first["reference"], category="weapons").status_code == 422
    assert send(public, FakeLlm(), "x y", category="deliveries").status_code == 422


def test_never_asks_twice(public):
    first = send(public, FakeLlm(reading()), "We need a robot").json()
    second = send(public, FakeLlm(reading(), reasons()), "Something good", clarification_of=first["reference"]).json()
    assert (second["status"], second["outcome"], second["quick_replies"]) == ("no_match", "still_vague", [])
    assert len(second["products"]) == 3 and {p["match"] for p in second["products"]} == {"related"}
    path = f"{URL}/{second['reference']}/requirements"
    chosen = public.post(path, json={"needs": {**second["needs"], "tags": ["vacuuming"]}}).json()
    assert (chosen["outcome"], chosen["products"][0]["id"]) == ("matched", "P11")


def test_question_in_the_wrong_language_is_replaced(public):
    reply = send(
        public, FakeLlm(reading(question="What should it do for the department?")), "Kami mahu robot untuk jabatan"
    )
    assert reply.json()["message"].startswith("Apakah tugas")


@pytest.mark.parametrize(
    "need, first",
    [
        ("We need a robot to transport heavy medical supplies between hospital floors. Budget RM100,000.", "P02"),
        ("Kami perlukan robot untuk membawa bekalan perubatan yang berat. Bajet RM100,000.", "P02"),
        ("We need one robot for heavy linen and for medicine. Budget RM100,000.", "P01"),
    ],
)
def test_heavy_medical_supplies_are_not_read_as_medicine(public, need, first):
    llm = FakeLlm(reading(tags=["heavy_transport", "medicine_delivery"], max_budget_rm=100000), reasons())
    assert send(public, llm, need).json()["products"][0]["id"] == first


def test_another_users_request_cannot_be_continued(client, public):
    first = send(public, FakeLlm(reading()), "We need a robot").json()
    admin = sign_in(client, "ADMIN")
    assert send(admin, FakeLlm(), "carry on", clarification_of=first["reference"]).status_code == 404


def test_uncovered_purpose_and_refusals(public, db):
    cooks = send(
        public, FakeLlm(reading(not_covered=True, tags=["food_delivery"]), reasons()), "A machine that cooks"
    ).json()
    assert (cooks["status"], cooks["outcome"]) == ("no_match", "not_covered")
    assert cooks["message"] == "No exact match. These are the closest options."
    assert [(p["id"], p["match"]) for p in cooks["products"]] == [
        ("P03", "related"),
        ("P01", "related"),
        ("P02", "related"),
    ]
    assert cooks["lead"] is None  # nothing here is a match
    assert cooks["products"][0]["gap"] == "made for delivering food trays"
    # Another limit does not turn the nearest purpose into the one that was asked for.
    path = f"{URL}/{cooks['reference']}/requirements"
    cheaper = public.post(path, json={"needs": {**cooks["needs"], "max_budget_rm": 60000, "purpose": "known"}}).json()
    assert cheaper["outcome"] == "not_covered" and {p["match"] for p in cheaper["products"]} == {"related"}
    nearest = reading(not_covered=True, nearest=["food_delivery"])
    assert send(public, FakeLlm(nearest, reasons()), "A machine that cooks").json()["products"][0]["id"] == "P03"
    nothing_near = send(public, FakeLlm(reading(not_covered=True), reasons()), "A machine that cooks").json()
    assert len(nothing_near["products"]) == 3
    for decision in ("off_topic", "unsafe", "personal_data"):
        body = send(public, FakeLlm(reading(decision=decision, tags=["aerial_survey"]))).json()
        assert (body["status"], body["outcome"]) == ("refused", decision) and body["products"] == []
    assert len(db.scalars(select(QueryLog)).all()) == 7


def test_outage_is_controlled_and_logged(public, db):
    assert send(public, FakeLlm(AiError("down"))).status_code == 503
    assert db.scalars(select(QueryLog)).one().status == "error"


IMPOSSIBLE = "AI document processing under RM50 for life, 100% accuracy and an AI consciousness certification"


def test_unrealistic_request_gets_the_closest_three_with_their_gaps(public):
    wants = {"tags": ["document_digitisation"], "max_budget_rm": 50, "unsupported": ["100% accuracy", "certification"]}
    body = send(public, FakeLlm(reading(**wants), reasons()), IMPOSSIBLE).json()
    assert (body["status"], body["outcome"]) == ("recommended", "closest")
    assert [p["id"] for p in body["products"]] == ["P15", "P14", "P05"]
    best = body["products"][0]
    assert (best["count"], best["gap"]) == ("Meets 1 of 4", "over budget: RM50,000 to RM120,000")
    assert body["message"] == "No product meets every requirement. These come closest."
    assert [(e["kind"], e["text"]) for e in body["explanation"]] == [
        ("out_of_range", "Budget up to RM50: prices for this purpose start at RM50,000."),
        ("no_evidence", "The catalogue has no information about: 100% accuracy; certification."),
    ]
    assert body["relaxed_without"] == ["Budget up to RM50", "100% accuracy", "certification"]
    wider = public.post(f"{URL}/{body['reference']}/requirements", json={"needs": body["relaxed"]}).json()
    assert wider["outcome"] == "matched" and wider["products"][0]["count"] == "Meets 1 of 1"


# Login and ownership


def test_both_features_need_a_login_and_nothing_is_logged_without_one(client, db):
    client.cookies.clear()
    needs = {"needs": {"tags": ["medicine_delivery"]}}
    for path, body in (
        (URL, {"need": NEED}),
        (f"{URL}/{'0' * 32}/requirements", needs),
        ("/api/questions", {"question": "What is AI?"}),
        ("/api/feedback", {"reference": "0" * 32, "helpful": True}),
    ):
        assert client.post(path, json=body).status_code == 401, path
    assert db.query(QueryLog).count() == 0 and "portal_visitor" not in client.cookies


@pytest.mark.parametrize("role", ["ADMIN", "PUBLIC"])
def test_both_roles_get_recommendations(client, role):
    body = send(sign_in(client, role), FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()
    assert body["products"][0]["id"] == "P01"


def test_nobody_can_continue_what_another_user_asked(client, public):
    theirs = send(public, FakeLlm(reading(**MEDICINE), reasons(**GOOD))).json()
    other = sign_in(client, "ADMIN")
    body = {"needs": theirs["needs"]}
    stolen = other.post(f"{URL}/{theirs['reference']}/requirements", json=body)
    unknown = other.post(f"{URL}/{'0' * 32}/requirements", json=body)
    assert stolen.status_code == unknown.status_code == 404
    assert stolen.json()["error"]["message"] == unknown.json()["error"]["message"]
    feedback = other.post("/api/feedback", json={"reference": theirs["reference"], "helpful": False})
    assert feedback.status_code == 404


def test_the_request_limit_counts_each_user_apart(client):
    refuse = lambda: FakeLlm(reading(decision="off_topic"))  # noqa: E731
    public = sign_in(client, "PUBLIC")
    codes = [send(public, refuse()).status_code for _ in range(11)]
    assert codes == [200] * 10 + [429]
    assert send(sign_in(client, "ADMIN"), refuse()).status_code == 200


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

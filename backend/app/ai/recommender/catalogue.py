"""What a product is, and the rules for catalogue.csv. The checking and cleaning itself is in app/csv_import."""

import json
import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from app.csv_import.pipeline import Cleaned, Column, Invalid, Schema, clean, tidy

SCHEMA_VERSION = "1"  # change it when a column or its rules change


class NeedTag(StrEnum):
    MEDICINE_DELIVERY = "medicine_delivery"
    HEAVY_TRANSPORT = "heavy_transport"
    FOOD_DELIVERY = "food_delivery"
    VISITOR_RECEPTION = "visitor_reception"
    SELF_SERVICE_INFORMATION = "self_service_information"
    VIRTUAL_ASSISTANT = "virtual_assistant"
    OUTDOOR_PATROL = "outdoor_patrol"
    INDOOR_PATROL = "indoor_patrol"
    EQUIPMENT_INSPECTION = "equipment_inspection"
    FLOOR_SCRUBBING = "floor_scrubbing"
    VACUUMING = "vacuuming"
    DISINFECTION = "disinfection"
    VIDEO_ANALYTICS = "video_analytics"
    QUEUE_MANAGEMENT = "queue_management"
    DOCUMENT_DIGITISATION = "document_digitisation"
    REMOTE_CONSULTATION = "remote_consultation"
    AERIAL_SURVEY = "aerial_survey"
    EDUCATION = "education"


class Product(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    category: str
    use_case: str
    setting: str  # as written in the catalogue
    # None means that the catalogue does not say. It is never read as 0 or "no".
    payload_kg: float | None  # 0 means the product does not carry loads
    runtime_hours: float | None
    lift: bool | None
    languages: list[str] | None
    price_min: int | None  # RM
    price_max: int | None
    price_per_site: bool
    lead_time_weeks: int | None
    primary_tags: list[NeedTag]
    related_tags: list[NeedTag]


# Values the pages know how to show. A new category still works, with a general picture and in English.
CATEGORIES = (
    "Delivery robot", "Reception robot", "AI kiosk", "Security robot", "Inspection robot", "Cleaning robot",
    "Disinfection robot", "Software", "Telepresence robot", "Drone", "Education robot",
)  # fmt: skip
SETTINGS = ("Indoor", "Outdoor", "Indoor/Outdoor", "Cloud/On-premise")
LANGUAGES = {
    "BM": ("bm", "ms", "malay", "bahasa melayu"), "EN": ("en", "english"), "ZH": ("zh", "chinese", "mandarin"),
    "TA": ("ta", "tamil"),
}  # fmt: skip


def _text(limit: int):
    def read(text: str) -> str:
        if len(text) > limit:
            raise Invalid(f"Longer than {limit} characters")
        return text

    return read


def _product_id(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9-]{1,10}", text):
        raise Invalid("An ID has 1 to 10 letters, digits or hyphens")
    return text.upper()


def _category(text: str) -> str:
    return next((c for c in CATEGORIES if c.casefold() == text.casefold()), _text(100)(text))


def _setting(text: str) -> str:
    plain = re.sub(r"\s*/\s*", "/", text).casefold()
    for setting in SETTINGS:
        if setting.casefold() == plain:
            return setting
    raise Invalid(f"Must be one of: {', '.join(SETTINGS)}")


def _yes_or_no(text: str) -> bool:
    word = text.casefold()
    if word in ("yes", "y", "true", "ya"):
        return True
    if word in ("no", "n", "false", "tidak"):
        return False
    raise Invalid("Must be Yes or No")


def _languages(text: str) -> list[str]:
    found = []
    for part in re.split(r"[/,;|]", text):
        code = next((c for c, names in LANGUAGES.items() if part.strip().casefold() in names), None)
        if code is None:
            raise Invalid(f"Unknown language {part.strip()!r}. Known: {', '.join(LANGUAGES)}")
        found.append(code)
    return list(dict.fromkeys(found))


_AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"  # 1200, 1,200 or 0.7. "10,5" is unclear, so it is refused


def _number(units: str, highest: float, whole: bool = False):
    def read(text: str) -> float:
        found = re.fullmatch(rf"({_AMOUNT})\s*(?:{units})?", text, re.IGNORECASE)
        if found is None:
            raise Invalid("Not a number in the expected unit")
        value = float(found[1].replace(",", ""))
        if value > highest or (whole and value != int(value)):
            raise Invalid(f"Must be {'a whole number ' if whole else ''}from 0 to {highest:,}")
        return int(value) if whole else value

    return read


def _price(text: str) -> tuple[int, int, bool]:
    """Lowest, highest, and whether it is per site. The column header says RM, so another currency is refused."""
    money = rf"(?:RM|MYR)?\s*({_AMOUNT})\s*(k)?"
    found = re.fullmatch(rf"{money}(?:\s*(?:[-–—]|to|hingga)\s*{money})?(\s*per site)?", text, re.IGNORECASE)
    if found is None:
        raise Invalid("Not a price in RM, such as 80k–120k or RM80,000 to RM120,000")
    low, low_k, high, high_k, per_site = found.groups()
    if high and bool(low_k) != bool(high_k):
        raise Invalid("Unclear: only one of the two prices has a 'k'")
    prices = [float(n.replace(",", "")) * (1000 if low_k else 1) for n in (low, high or low)]
    if prices[0] > prices[1] or not 0 < prices[1] <= 100_000_000 or any(p != int(p) for p in prices):
        raise Invalid("The first price must not be higher than the second, and both must be possible")
    return int(prices[0]), int(prices[1]), per_site is not None


SCHEMA = Schema(
    SCHEMA_VERSION,
    (
        Column("id", ("ID", "Product ID"), "Permanent product code", _product_id, required=True, unique=True),
        Column("name", ("Name", "Product name"), "Name shown to users", _text(100), required=True),
        Column("category", ("Category", "Product category"), "Type of product", _category, required=True,
               known=lambda value: value in CATEGORIES),
        Column("use_case", ("Use case",), "What it is made for. Source of the purposes and features", _text(500),
               required=True),
        Column("setting", ("Setting",), "Where it works", _setting, required=True),
        Column("payload_kg", ("Payload (kg)",), "Heaviest load. 0: carries nothing", _number("kg", 100_000)),
        Column("runtime_hours", ("Runtime (h)",), "Hours of work. 24: always on", _number("h|hours?", 1000)),
        Column("lift", ("Lift",), "Whether it can use lifts", _yes_or_no),
        Column("languages", ("Languages",), "Languages it speaks", _languages),
        Column("price", ("Price (RM)",), "Lowest and highest price in RM, and whether per site", _price),
        Column("lead_time_weeks", ("Lead time (wks)", "Lead time (weeks)"), "Weeks until delivery",
               _number("wks?|weeks?", 520, whole=True)),
    ),
)  # fmt: skip


def read_catalogue(filename: str, data: bytes, tags_data: bytes) -> tuple[Cleaned, list[Product]]:
    """The cleaned file, and the products that may be recommended. No products if there is any error."""
    cleaned = clean(filename, data, SCHEMA)
    report = cleaned.report
    for record in cleaned.records:
        record["price_min"], record["price_max"], per_site = record.pop("price") or (None, None, False)
        record["price_per_site"] = per_site
    try:
        reviewed = _reviewed_purposes(tags_data)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        report.error(f"product_tags.json cannot be read ({type(exc).__name__})")
        return cleaned, []
    if not report.importable:
        return cleaned, []
    products = []
    for line, record in zip(cleaned.lines, cleaned.records, strict=True):
        entry = reviewed.get(record["id"])
        # The purposes belong to one description. If the description changed, they may be wrong.
        if entry is None or entry["use_case"].casefold() != record["use_case"].casefold():
            why = "No reviewed purpose" if entry is None else "The use case changed after its purposes were reviewed"
            fix = f"Never recommended until {record['id']} is updated in data/product_tags.json."
            report.warn(why, fix, line, "use_case", record["use_case"])
            continue
        products.append(Product(**record, primary_tags=entry["primary"], related_tags=entry["related"]))
    if gone := sorted(set(reviewed) - {r["id"] for r in cleaned.records}):
        report.warn("Products in product_tags.json are not in this file", f"No longer recommended: {', '.join(gone)}.")
    if not products:
        report.error("No product can be recommended")
    return cleaned, products


def _reviewed_purposes(data: bytes) -> dict[str, dict]:
    entries = json.loads(data)["products"]
    return {
        key: {
            "use_case": tidy(entry["use_case"]),
            "primary": [NeedTag(tag) for tag in entry["primary"]],
            "related": [NeedTag(tag) for tag in entry["related"]],
        }
        for key, entry in entries.items()
    }

"""What a product is, and the rules for catalogue.csv. The checking and cleaning itself is in app/csv_import."""

import re

from pydantic import BaseModel, ConfigDict

from app.ai.recommender.purposes import Purposes
from app.csv_import.pipeline import Cleaned, Column, Invalid, Schema, clean

SCHEMA_VERSION = "2"  # change it when a column or its rules change


class Product(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    category: str
    use_case: str
    # None means that the catalogue does not say. It is never read as 0 or "no".
    setting: str | None  # as written in the catalogue
    payload_kg: float | None  # 0 means the product does not carry loads
    runtime_hours: float | None
    lift: bool | None
    languages: list[str] | None
    price_min: int | None  # RM
    price_max: int | None
    price_per_site: bool
    lead_time_weeks: int | None
    primary_tags: list[str]
    related_tags: list[str]
    # Only for a description that is not in the pages' own word list
    use_case_ms: str | None = None
    category_ms: str | None = None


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
            raise Invalid("too_long", n=limit)
        return text

    return read


def _product_id(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9-]{1,10}", text):
        raise Invalid("bad_id")
    return text.upper()


def _category(text: str) -> str:
    return next((c for c in CATEGORIES if c.casefold() == text.casefold()), _text(100)(text))


def _setting(text: str) -> str:
    plain = re.sub(r"\s*/\s*", "/", text).casefold()
    return next((known for known in SETTINGS if known.casefold() == plain), _text(50)(text))


def _yes_or_no(text: str) -> bool:
    word = text.casefold()
    if word in ("yes", "y", "true", "ya"):
        return True
    if word in ("no", "n", "false", "tidak"):
        return False
    raise Invalid("yes_or_no")


def _languages(text: str) -> list[str]:
    """Known names become codes. Another language is kept as written, and never confused with a known one."""
    found = []
    for part in (p.strip() for p in re.split(r"[/,;|]", text)):
        if not re.fullmatch(r"[^\W\d_][^\W\d_ -]{0,19}( [^\W\d_]{1,12})?", part):
            raise Invalid("bad_language")
        code = next((c for c, names in LANGUAGES.items() if part.casefold() in names), None)
        found.append(code or (part.upper() if len(part) <= 3 else part[:20]))
    return list(dict.fromkeys(found))


_AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"  # 1200, 1,200 or 0.7. "10,5" is unclear, so it is refused


def _number(units: str, highest: float, whole: bool = False):
    def read(text: str) -> float:
        found = re.fullmatch(rf"({_AMOUNT})\s*(?:{units})?", text, re.IGNORECASE)
        if found is None:
            raise Invalid("bad_number")
        value = float(found[1].replace(",", ""))
        if value > highest or (whole and value != int(value)):
            raise Invalid("whole_number" if whole else "out_of_range", n=f"{highest:,}")
        return int(value) if whole else value

    return read


def _price(text: str) -> tuple[int, int, bool]:
    """Lowest, highest, and whether it is per site. The column header says RM, so another currency is refused."""
    money = rf"(?:RM|MYR)?\s*({_AMOUNT})\s*(k)?"
    found = re.fullmatch(rf"{money}(?:\s*(?:[-–—]|to|hingga)\s*{money})?(\s*per site)?", text, re.IGNORECASE)
    if found is None:
        raise Invalid("bad_price")
    low, low_k, high, high_k, per_site = found.groups()
    if high and bool(low_k) != bool(high_k):
        raise Invalid("price_k")
    prices = [float(n.replace(",", "")) * (1000 if low_k else 1) for n in (low, high or low)]
    if prices[0] > prices[1] or not 0 < prices[1] <= 100_000_000 or any(p != int(p) for p in prices):
        raise Invalid("price_order")
    return int(prices[0]), int(prices[1]), per_site is not None


SCHEMA = Schema(
    SCHEMA_VERSION,
    (
        Column("id", ("ID", "Product ID"), "Permanent product code", _product_id, required=True, unique=True),
        Column("name", ("Name", "Product name"), "Name shown to users", _text(100), required=True),
        Column("category", ("Category", "Product category"), "Type of product", _category, required=True,
               known=lambda value: value in CATEGORIES),
        Column("use_case", ("Use case", "Product description", "Description", "Purpose"),
               "What it is made for. Source of the purposes and features", _text(500),
               required=True),
        Column("setting", ("Setting", "Environment"), "Where it works", _setting,
               known=lambda value: value in SETTINGS),
        Column("payload_kg", ("Payload (kg)", "Payload"), "Heaviest load. 0: carries nothing", _number("kg", 100_000)),
        Column("runtime_hours", ("Runtime (h)", "Runtime (hours)", "Runtime"),
               "Hours of work. 24: always on", _number("h|hours?", 1000)),
        Column("lift", ("Lift",), "Whether it can use lifts", _yes_or_no),
        Column("languages", ("Languages",), "Languages it speaks", _languages,
               known=lambda value: set(value) <= set(LANGUAGES)),
        Column("price", ("Price (RM)", "Price (MYR)", "Price RM", "Harga (RM)"),
               "Lowest and highest price in RM, and whether per site", _price),
        Column("lead_time_weeks", ("Lead time (wks)", "Lead time (weeks)"), "Weeks until delivery",
               _number("wks?|weeks?", 520, whole=True)),
    ),
)  # fmt: skip


def read_catalogue(
    filename: str, data: bytes, reviewed: Purposes
) -> tuple[Cleaned, list[Product], list[tuple[int, dict]]]:
    """The cleaned file, the products that may be recommended, and the (line, record)s nobody has reviewed yet."""
    cleaned = clean(filename, data, SCHEMA)
    for record in cleaned.records:
        record["price_min"], record["price_max"], per_site = record.pop("price") or (None, None, False)
        record["price_per_site"] = per_site
    if not cleaned.report.importable:
        return cleaned, [], []
    products, unknown = [], []
    for line, record in zip(cleaned.lines, cleaned.records, strict=True):
        # The purposes belong to one description, not to an ID that another product may have used before.
        review = reviewed.find(record["use_case"])
        if review is None:
            unknown.append((line, record))
            continue
        products.append(
            Product(
                **record, primary_tags=review.primary, related_tags=review.related,
                use_case_ms=review.use_case_ms, category_ms=review.category_ms,
            )
        )  # fmt: skip
    return cleaned, products, unknown

"""Reads the official catalogue and the reviewed purpose tags. Any mistake stops the start-up."""

import csv
import json
import re
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict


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
    payload_kg: float  # 0 means the product does not carry loads
    runtime_hours: float
    lift: bool
    languages: list[str]
    price_min: int  # RM
    price_max: int
    price_per_site: bool
    lead_time_weeks: int
    primary_tags: list[NeedTag]
    related_tags: list[NeedTag]


def load_catalogue(csv_path: Path, tags_path: Path) -> list[Product]:
    tags = json.loads(tags_path.read_text(encoding="utf-8"))["products"]
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        products = [_product(row, tags[row["ID"]]) for row in csv.DictReader(stream)]
    ids = [product.id for product in products]
    if len(ids) != len(set(ids)) or set(ids) != set(tags):
        raise ValueError("catalogue.csv and product_tags.json must list the same products, once each")
    return products


def _product(row: dict[str, str], tags: dict[str, list[str]]) -> Product:
    price = re.fullmatch(r"(\d+)k\s*[–-]\s*(\d+)k( per site)?", row["Price (RM)"].strip())
    if price is None or row["Lift"] not in ("Yes", "No"):
        raise ValueError(f"Unreadable catalogue row: {row['ID']}")
    return Product(
        id=row["ID"],
        name=row["Name"],
        category=row["Category"],
        use_case=row["Use case"],
        setting=row["Setting"],
        payload_kg=float(row["Payload (kg)"]),
        runtime_hours=float(row["Runtime (h)"]),
        lift=row["Lift"] == "Yes",
        languages=row["Languages"].split("/"),
        price_min=int(price[1]) * 1000,
        price_max=int(price[2]) * 1000,
        price_per_site=price[3] is not None,
        lead_time_weeks=int(row["Lead time (wks)"]),
        primary_tags=tags["primary"],
        related_tags=tags["related"],
    )

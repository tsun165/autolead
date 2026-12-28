"""Mock dataset for local dev (ADR-027). Run: python -m src.db.seed (wipes tables first).

Catalog: mock/catalog.json. Leads: mock/leads.json (skeleton + AI council notes, see
mock/gen_skeleton.py and mock/merge_council.py). Dates are stored as "days ago", so the data
stays fresh whenever it is seeded.
"""

import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import text as sql

from src.db.models import (
    Base,
    CarModel,
    CarModelColor,
    Color,
    FieldHistory,
    Lead,
    LeadContact,
    LeadEvent,
    LeadInterestedModel,
    Promotion,
    PromotionCarModel,
    RawEntry,
)
from src.db.scoring import rescore_all
from src.db.session import SessionLocal, engine

TODAY = date.today()


def _d(days_ago: int) -> date:
    return TODAY - timedelta(days=days_ago)


LEADS = json.loads((Path(__file__).parent / "mock" / "leads.json").read_text(encoding="utf-8"))["leads"]
# Hand-written leads for the Demo Day pickup question (ADR-050), loaded after the generated ones so ids 1–40 stay.
LEADS += json.loads((Path(__file__).parent / "mock" / "demo_leads.json").read_text(encoding="utf-8"))["leads"]
_TOKEN = re.compile(r"\{d:(\d+)\}")


def _dates(text: str | None) -> str | None:
    """Render {d:N} placeholders (N days ago) as dd/mm."""
    return _TOKEN.sub(lambda m: _d(int(m.group(1))).strftime("%d/%m"), text) if text else text


CATALOG = json.loads((Path(__file__).parent / "mock" / "catalog.json").read_text(encoding="utf-8"))


def seed() -> None:
    with SessionLocal() as s:
        # Restart ids too, so demo leads are #1, #2…
        tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
        s.execute(sql(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))

        cars = {
            m["name"]: CarModel(name=m["name"], warranty_text=m["warranty_text"], aftersales_text=m["aftersales_text"])
            for m in CATALOG["models"]
        }
        s.add_all(cars.values())
        colors = {name: Color(name=name, hex=hex_) for name, hex_ in CATALOG["colors"].items()}
        s.add_all(colors.values())
        s.flush()
        s.add_all(
            CarModelColor(
                car_model_id=cars[m["name"]].id,
                color_id=colors[v["color"]].id,
                price=v["price"],
                stock_qty=v["stock_qty"],
            )
            for m in CATALOG["models"]
            for v in m["variants"]
        )
        for p in CATALOG["promotions"]:
            promo = Promotion(
                title=p["title"],
                body_text=p["body_text"],
                valid_from=date.fromisoformat(p["valid_from"]),
                valid_to=date.fromisoformat(p["valid_to"]),
            )
            s.add(promo)
            s.flush()
            s.add_all(PromotionCarModel(promotion_id=promo.id, car_model_id=cars[n].id) for n in p["applies_to"])

        for spec in LEADS:
            # Mock files keep the generator's "transcript" key; the source is now "image" (ADR-036).
            summary = _dates(spec["summary_md"])
            lead = Lead(**spec["lead"], summary_md=summary.replace("(transcript ", "(ảnh ") if summary else summary)
            if spec["hidden"]:
                lead.hidden_at = datetime.now(UTC)
            s.add(lead)
            s.flush()
            s.add(LeadContact(lead_id=lead.id, **spec["contact"]))

            def raw(text: str, days_ago: int, source: str = "import") -> RawEntry:
                entry = RawEntry(lead_id=lead.id, source=source, text_original=text, occurred_at=_d(days_ago))
                s.add(entry)
                s.flush()
                return entry

            for f in spec["fields"]:
                entry = raw(f["text"], f["days_ago"])
                value = f["value"]
                if f["field"] == "expected_purchase_date":
                    value = TODAY + timedelta(days=value)
                    lead.expected_purchase_stated_at = _d(f["days_ago"])
                setattr(lead, f["field"], value)
                s.add(
                    FieldHistory(
                        lead_id=lead.id,
                        field_name=f["field"],
                        new_value=str(value),
                        raw_entry_id=entry.id,
                        quote=f["text"],
                    )
                )
            for m in spec["models"]:
                entry = raw(m["text"], m["days_ago"])
                s.add(
                    LeadInterestedModel(
                        lead_id=lead.id, car_model_id=cars[m["name"]].id, raw_entry_id=entry.id, quote=m["text"]
                    )
                )
            for e in spec["events"]:
                entry = raw(e["text"], e["days_ago"])
                s.add(
                    LeadEvent(
                        lead_id=lead.id,
                        type=e["type"],
                        contact_outcome=e["outcome"],
                        car_model_id=cars[e["model"]].id if e["model"] else None,
                        occurred_at=_d(e["days_ago"]),
                        raw_entry_id=entry.id,
                        quote=e["text"],
                    )
                )
            if spec["transcript"]:
                raw(_dates(spec["transcript"]["text"]), spec["transcript"]["days_ago"], source="image")
        s.flush()
        rescore_all(s, trigger="seed", today=TODAY)
        s.commit()
    print(f"Seeded {len(LEADS)} leads, {len(CATALOG['models'])} car models into {engine.url}")


if __name__ == "__main__":
    seed()

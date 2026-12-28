"""History of one lead for the detail screen (US-13, ADR-034), newest first.

Built from the append-only tables: RAW notes, milestones, field / contact / summary / visibility
changes, interested models, and tier changes of the score (not every point move — ADR-014).
"""

from datetime import date, datetime

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.agents.chat import summary
from src.agents.chat.replies import EVENT_LABEL, FIELD_LABEL, value_label
from src.db.models import CarModel, FieldHistory, LeadEvent, LeadInterestedModel, RawEntry, Score
from src.scoring.reasons import reason_text

CONTACT_FIELDS = ("phone", "zalo", "messenger", "full_name", "display_name")


def _local_day(moment: datetime) -> date:
    """Timestamps are stored in UTC; the consultant's day is local (TZ=Asia/Ho_Chi_Minh on the server)."""
    return moment.astimezone().date()


class TimelineItem(BaseModel):
    at: date
    recorded_at: datetime
    source: str
    kind: str  # note · field · contact · summary · milestone · tier · visibility
    title: str
    quote: str | None = None
    raw_entry_id: int | None = None
    undone: bool = False


def _summary_titles(old: str | None, new: str | None) -> list[str]:
    """What one summary change did, line by line: "Sở thích: A → B" or "Tóm tắt: + C"."""
    before, after = summary.parse(old), summary.parse(new)
    titles = []
    for section, lines in after.items():
        was = before.get(section, [])
        added = [x for x in lines if not x.startswith("~~") and x not in was]
        struck = [x[2:-2] for x in lines if x.startswith("~~") and x not in was and x[2:-2] in was]
        for line in added:
            titles.append(f"{section}: {struck.pop(0)} → {line}" if struck else f"{section}: + {line}")
    return titles


def lead_timeline(db: Session, lead_id: int, include_undone: bool = False) -> list[TimelineItem]:
    raws = {r.id: r for r in db.scalars(select(RawEntry).where(RawEntry.lead_id == lead_id))}
    cars = dict(db.execute(select(CarModel.id, CarModel.name)).all())
    items: list[TimelineItem] = []

    def source_of(raw_id: int | None) -> str:
        return raws[raw_id].source if raw_id in raws else "chat"

    def at_of(raw_id: int | None, fallback: datetime) -> date:
        raw = raws.get(raw_id)
        return raw.occurred_at if raw and raw.occurred_at else _local_day(fallback)

    for r in raws.values():
        title = "Ghi chú mới" + (" (chờ xử lý)" if r.pending else "")
        items.append(
            TimelineItem(
                at=r.occurred_at or _local_day(r.recorded_at),
                recorded_at=r.recorded_at,
                source=r.source,
                kind="note",
                title=title,
                quote=r.text_original[:500],
                raw_entry_id=r.id,
                undone=r.undone_at is not None,
            )
        )
    for e in db.scalars(select(LeadEvent).where(LeadEvent.lead_id == lead_id)):
        label = EVENT_LABEL.get((e.type, e.contact_outcome) if e.type == "contact" else e.type, e.type)
        model = f" {cars[e.car_model_id]}" if e.car_model_id in cars else ""
        items.append(
            TimelineItem(
                at=e.occurred_at or _local_day(e.recorded_at),
                recorded_at=e.recorded_at,
                source=source_of(e.raw_entry_id),
                kind="milestone",
                title=f"Mốc: {label}{model}",
                quote=e.quote,
                raw_entry_id=e.raw_entry_id,
                undone=e.undone_at is not None,
            )
        )
    for m in db.scalars(select(LeadInterestedModel).where(LeadInterestedModel.lead_id == lead_id)):
        raw = raws.get(m.raw_entry_id)
        undone = bool(raw and raw.undone_at)
        items.append(
            TimelineItem(
                at=at_of(m.raw_entry_id, m.added_at),
                recorded_at=m.added_at,
                source=source_of(m.raw_entry_id),
                kind="field",
                title=f"Mẫu xe quan tâm: + {cars.get(m.car_model_id, '?')}",
                quote=m.quote,
                raw_entry_id=m.raw_entry_id,
                undone=undone,
            )
        )
    for h in db.scalars(select(FieldHistory).where(FieldHistory.lead_id == lead_id)):
        common = {
            "at": at_of(h.raw_entry_id, h.changed_at),
            "recorded_at": h.changed_at,
            "source": source_of(h.raw_entry_id),
            "quote": h.quote,
            "raw_entry_id": h.raw_entry_id,
            "undone": h.undone_at is not None,
        }
        if h.field_name == "summary_md":
            items += [
                TimelineItem(kind="summary", title=t, **common) for t in _summary_titles(h.old_value, h.new_value)
            ]
        elif h.field_name == "interested_model":
            items.append(TimelineItem(kind="field", title=f"Mẫu xe quan tâm: − {h.old_value}", **common))
        elif h.field_name in ("hidden_at", "status"):
            title = {"hidden_at": "Hiện lại khách" if h.new_value is None else "Ẩn khỏi danh sách"}.get(
                h.field_name, "Đánh dấu không hợp lệ"
            )
            items.append(TimelineItem(kind="visibility", title=title, **common))
        else:
            kind = "contact" if h.field_name in CONTACT_FIELDS else "field"
            label = FIELD_LABEL.get(h.field_name, h.field_name)
            old, new = value_label(h.field_name, h.old_value), value_label(h.field_name, h.new_value)
            items.append(TimelineItem(kind=kind, title=f"{label}: {old} → {new}", **common))

    previous = None
    for s in db.scalars(select(Score).where(Score.lead_id == lead_id).order_by(Score.computed_at, Score.id)):
        if previous is not None and s.tier != previous:
            top = sorted(
                (c for c in (s.breakdown or {}).get("contributions", []) if c["points"] > 0), key=lambda c: -c["points"]
            )
            reason = f" ({reason_text(top[0]['code'])})" if top else ""
            items.append(
                TimelineItem(
                    at=_local_day(s.computed_at),
                    recorded_at=s.computed_at,
                    source="chat",
                    kind="tier",
                    title=f"Hạng: {previous} → {s.tier}{reason}",
                )
            )
        previous = s.tier

    items.sort(key=lambda x: (x.at, x.recorded_at), reverse=True)
    return [x for x in items if include_undone or not x.undone]

"""Write side of the chat: RAW first, then fields / models / events, then rescore (ADR-011).

Rules (chat.md): empty field → write now; field with another value → wait for confirmation;
every write is tied to the chat message, so undo reverts exactly one message. Contacts, hiding,
restoring and `invalid` go through the same history, so undo and the timeline cover them too.
"""

from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.agents.chat import cache, summary
from src.agents.chat.claims import Claims, ModelOut
from src.agents.chat.replies import EVENT_LABEL, Change, ScoreChange, value_label
from src.db.models import (
    CarModel,
    ChatMessage,
    FieldHistory,
    Lead,
    LeadContact,
    LeadEvent,
    LeadInterestedModel,
    RawEntry,
)
from src.db.scoring import rescore_lead
from src.scoring.reasons import reason_text

CONTACT_FIELDS = ("phone", "zalo", "messenger", "full_name")
CHANNELS = ("phone", "zalo", "messenger")  # what counts as a way to reach the lead (ADR-035)


def _now() -> datetime:
    return datetime.now(UTC)


def _car_ids(db: Session) -> dict[str, int]:
    return {name: id_ for id_, name in db.execute(select(CarModel.id, CarModel.name))}


def _contact(db: Session, lead: Lead) -> LeadContact:
    row = db.get(LeadContact, lead.id)
    if row is None:
        row = LeadContact(lead_id=lead.id)
        db.add(row)
        db.flush()
    return row


def field_value(db: Session, lead: Lead, field: str):
    if field in CONTACT_FIELDS:
        return getattr(_contact(db, lead), field)
    value = getattr(lead, field)
    return value.isoformat() if isinstance(value, date | datetime) else value


def set_field(db: Session, lead: Lead, field: str, value: str | None, today: date) -> None:
    if field in CONTACT_FIELDS:
        setattr(_contact(db, lead), field, value)
    elif field == "expected_purchase_date":
        lead.expected_purchase_date = date.fromisoformat(value) if value else None
        lead.expected_purchase_stated_at = today if value else None
    elif field == "display_name":  # rename (ADR-041): "Chị Tuấn" sets the salutation too
        lead.display_name = value
        first = (value or "").split(" ", 1)[0].lower()
        if first in ("anh", "chị"):
            lead.salutation = first
    elif field == "interested_model":  # undo of "không quan tâm VF 7 nữa": bring the row back
        car = db.scalars(select(CarModel.id).where(CarModel.name == value)).first()
        row = db.scalars(
            select(LeadInterestedModel)
            .where(LeadInterestedModel.lead_id == lead.id, LeadInterestedModel.car_model_id == car)
            .order_by(LeadInterestedModel.removed_at.desc().nulls_last())
        ).first()
        if row is not None:
            row.removed_at = None
    elif field == "hidden_at":
        lead.hidden_at = datetime.fromisoformat(value) if value else None
    else:
        setattr(lead, field, value)


def rescore(db: Session, lead: Lead, today: date) -> ScoreChange:
    old, tier_old = lead.current_score, lead.current_tier
    result = rescore_lead(db, lead.id, trigger="chat", today=today)
    top = result.top_reasons(1)
    return ScoreChange(
        lead_id=lead.id,
        old=old,
        new=result.score,
        tier_old=tier_old,
        tier_new=result.tier,
        main_reason=reason_text(top[0].code) if top else None,
        contributions=[
            {"reason": reason_text(c.code), "points": c.points}
            for c in sorted(result.contributions, key=lambda c: -abs(c.points))
            if c.points
        ],
        barem=result.rule_version,
    )


def new_raw(
    db: Session, lead: Lead, message: ChatMessage, text: str, today: date, pending: bool = False, source: str = "chat"
) -> RawEntry:
    raw = RawEntry(
        lead_id=lead.id,
        source=source,
        text_original=text,
        occurred_at=today,
        chat_message_id=message.id,
        pending=pending,
    )
    db.add(raw)
    db.flush()
    return raw


def _history(db: Session, lead: Lead, field: str, old, new, raw: RawEntry | None, quote, message_id: int | None):
    db.add(
        FieldHistory(
            lead_id=lead.id,
            field_name=field,
            old_value=old,
            new_value=new,
            raw_entry_id=raw.id if raw else None,
            quote=quote,
            chat_message_id=message_id,
        )
    )


def write_change(db: Session, lead: Lead, field: str, new, raw: RawEntry | None, quote, message_id, today) -> Change:
    old = field_value(db, lead, field)
    set_field(db, lead, field, new, today)
    _history(db, lead, field, old, new, raw, quote, message_id)
    return Change(lead_id=lead.id, field=field, old=value_label(field, old), new=value_label(field, new))


def write_facts(db: Session, lead: Lead, claims: Claims, raw: RawEntry, today: date) -> tuple[list[Change], list[dict]]:
    """Apply what a checked message says to `lead`, tied to `raw`. Returns (applied, pending overwrites)."""
    message_id = raw.chat_message_id
    applied: list[Change] = []
    pending: list[dict] = []
    for s in claims.signals:
        current = field_value(db, lead, s.field)
        if current == s.value:
            continue
        if current is None:
            applied.append(write_change(db, lead, s.field, s.value, raw, s.quote, message_id, today))
        else:
            pending.append({"field": s.field, "old": current, "new": s.value, "quote": s.quote})

    cars = _car_ids(db)
    active = set(
        db.scalars(
            select(LeadInterestedModel.car_model_id).where(
                LeadInterestedModel.lead_id == lead.id, LeadInterestedModel.removed_at.is_(None)
            )
        )
    )
    names = {v: k for k, v in cars.items()}
    deposit = next((e for e in claims.events if e.type == "deposit"), None)
    # "Đổi sang / quay về VF 7" or a deposit on one model: that model alone stays.
    only = claims.only_model or (
        ModelOut(name=deposit.model, quote=deposit.quote) if deposit and deposit.model else None
    )
    drops = list(claims.dropped_models)
    if only:
        said = {m.name for m in drops}
        drops += [ModelOut(name=names[c], quote=only.quote) for c in active if names[c] not in (only.name, *said)]
    deposited = None if deposit else _deposited_model(db, lead)
    for m in drops:  # ADR-023: mark removed_at, never delete
        rows = db.scalars(
            select(LeadInterestedModel).where(
                LeadInterestedModel.lead_id == lead.id,
                LeadInterestedModel.car_model_id == cars[m.name],
                LeadInterestedModel.removed_at.is_(None),
            )
        ).all()
        if not rows:
            claims.notes.append(f"{m.name} không có trong danh sách mẫu xe quan tâm.")
            continue
        for row in rows:
            row.removed_at = _now()
        _history(db, lead, "interested_model", m.name, None, raw, m.quote, message_id)
        applied.append(Change(lead_id=lead.id, field="interested_model", old=m.name, new=""))
        active.discard(cars[m.name])
        if deposited == cars[m.name]:  # the milestone is not undone silently: ask
            pending.append({"field": "deposit_cancelled", "old": m.name, "new": None, "quote": m.quote})
    # A test drive or a deposit on a model means interest in it ("chốt đặt cọc VF Wild").
    wanted = [(m.name, m.quote) for m in claims.models]
    wanted += [(e.model, e.quote) for e in claims.events if e.model and e.type in ("test_drive", "deposit")]
    for name, quote in wanted:
        if cars[name] not in active:
            db.add(LeadInterestedModel(lead_id=lead.id, car_model_id=cars[name], raw_entry_id=raw.id, quote=quote))
            applied.append(Change(lead_id=lead.id, field="interested_model", old="", new=name))
            active.add(cars[name])
    for e in claims.events:
        model_id = cars.get(e.model) if e.model else None
        occurred_at = e.day or raw.occurred_at or today  # "hôm thứ Bảy đã lái thử" → that Saturday (chat.md)
        # ADR-042: the same milestone already on that day → same note resent: skip; other words: ask.
        earlier = _same_day_event_texts(db, lead, e.type, e.outcome, model_id, occurred_at)
        if earlier:
            what = EVENT_LABEL.get((e.type, e.outcome) if e.outcome else e.type, e.type)
            if _plain(raw.text_original) in {_plain(t) for t in earlier}:
                claims.notes.append(
                    f"Mốc “{what}” ngày {occurred_at:%d/%m} đã ghi từ ghi chú giống hệt, không ghi lại."
                )
            else:
                event = {"type": e.type, "outcome": e.outcome, "model": e.model, "day": occurred_at.isoformat()}
                pending.append({"field": "event", "old": what, "new": event, "quote": e.quote})
            continue
        _add_event(db, lead, e.type, e.outcome, model_id, occurred_at, raw.id, e.quote)
        applied.append(_event_change(lead, e.type, e.outcome))
    db.flush()
    return applied, pending


def _plain(text: str | None) -> str:
    return " ".join((text or "").lower().split())


def _same_day_event_texts(db: Session, lead: Lead, type_, outcome, model_id, day: date) -> list[str | None]:
    """Notes behind the standing events like this one on `day` (one entry per event)."""
    return list(
        db.scalars(
            select(RawEntry.text_original)
            .select_from(LeadEvent)
            .outerjoin(RawEntry, RawEntry.id == LeadEvent.raw_entry_id)
            .where(
                LeadEvent.lead_id == lead.id,
                LeadEvent.type == type_,
                LeadEvent.contact_outcome == outcome,
                LeadEvent.car_model_id == model_id,
                LeadEvent.occurred_at == day,
                LeadEvent.undone_at.is_(None),
            )
        )
    )


def _add_event(db: Session, lead: Lead, type_, outcome, model_id, day: date, raw_id, quote) -> None:
    db.add(
        LeadEvent(
            lead_id=lead.id,
            type=type_,
            contact_outcome=outcome,
            car_model_id=model_id,
            occurred_at=day,
            raw_entry_id=raw_id,
            quote=quote,
        )
    )


def _event_change(lead: Lead, type_, outcome) -> Change:
    return Change(lead_id=lead.id, field="event", old="", new=type_ if type_ != "contact" else f"contact/{outcome}")


def write_contacts(
    db: Session, lead: Lead, contacts: dict[str, str], raw: RawEntry | None, message_id, today
) -> tuple[list[Change], list[dict]]:
    """Contacts read by code from `[..]` (ADR-035): empty slot → write; different value → confirm."""
    applied, pending = [], []
    for field, value in contacts.items():
        current = field_value(db, lead, field)
        if current == value:
            continue
        if current is None:
            applied.append(write_change(db, lead, field, value, raw, None, message_id, today))
        else:
            pending.append({"field": field, "old": current, "new": value, "quote": None})
    db.flush()
    return applied, pending


def _deposited_model(db: Session, lead: Lead) -> int | None:
    """The car of a deposit still standing (the latest deposit event, not cancelled since)."""
    last = db.scalars(
        select(LeadEvent)
        .where(
            LeadEvent.lead_id == lead.id,
            LeadEvent.type.in_(("deposit", "deposit_cancelled")),
            LeadEvent.undone_at.is_(None),
        )
        .order_by(LeadEvent.occurred_at.desc(), LeadEvent.id.desc())
    ).first()
    return last.car_model_id if last and last.type == "deposit" else None


def apply_pending(db: Session, lead: Lead, pending: list[dict], raw_id: int | None, message_id, today) -> list[Change]:
    raw = db.get(RawEntry, raw_id) if raw_id else None
    changes = []
    for p in pending:
        if p["field"] == "deposit_cancelled":  # "Khách huỷ cọc VF Wild?" → Đồng ý
            db.add(
                LeadEvent(
                    lead_id=lead.id,
                    type="deposit_cancelled",
                    car_model_id=_car_ids(db).get(p["old"]),
                    occurred_at=(raw.occurred_at if raw else None) or today,
                    raw_entry_id=raw_id,
                    quote=p.get("quote"),
                )
            )
            changes.append(Change(lead_id=lead.id, field="event", old="", new="deposit_cancelled"))
        elif p["field"] == "event":  # "Hôm nay đã có mốc này, vẫn ghi thêm?" → Đồng ý (ADR-042)
            e = p["new"]
            model_id = _car_ids(db).get(e["model"]) if e["model"] else None
            day = date.fromisoformat(e["day"]) if e.get("day") else (raw.occurred_at if raw else None) or today
            _add_event(db, lead, e["type"], e["outcome"], model_id, day, raw_id, p.get("quote"))
            changes.append(_event_change(lead, e["type"], e["outcome"]))
        else:
            changes.append(write_change(db, lead, p["field"], p["new"], raw, p.get("quote"), message_id, today))
    db.flush()
    return changes


def update_summary(
    db: Session, lead: Lead, raw: RawEntry, masked: str, patch: dict, banned: list[str] | None = None
) -> tuple[list[str], list[str]]:
    """Apply the LLM patch to `summary_md` (ADR-030, ADR-034). Logged in field_history so undo reverts it.
    Lines dropped because they keep what nfr.md forbids are appended to `banned` (A2.9)."""
    new, added, struck = summary.apply_patch(lead.summary_md, patch, masked, raw.occurred_at, raw.source, banned)
    if added:
        _history(db, lead, "summary_md", lead.summary_md, new, raw, None, raw.chat_message_id)
        lead.summary_md = new
        db.flush()
    return added, struck


def add_summary_line(db: Session, lead: Lead, section: str, text: str, raw: RawEntry | None, message_id) -> str:
    """A line written by code, not the LLM (e.g. a purchase in "Lịch sử mua")."""
    sections = summary.parse(lead.summary_md)
    stamp = f"({summary.SOURCE_LABEL.get(raw.source if raw else 'chat', 'chat')} {_now():%d/%m})"
    line = f"{text} {stamp}"
    sections.setdefault(section, []).append(line)
    new = summary.render(sections)
    _history(db, lead, "summary_md", lead.summary_md, new, raw, None, message_id)
    lead.summary_md = new
    db.flush()
    return f"[{section}] {line}"


def create_lead(
    db: Session,
    claims: Claims,
    contacts: dict[str, str],
    message: ChatMessage,
    text: str,
    today: date,
    source: str = "chat",
) -> tuple[Lead, RawEntry, list[Change]]:
    """US-03. The caller has already checked: a name, a contact, a need, no duplicate."""
    salutation = claims.lead.salutation or "anh"
    lead = Lead(
        display_name=f"{salutation.capitalize()} {claims.lead.name.strip()}", salutation=salutation, status="active"
    )
    db.add(lead)
    db.flush()
    db.add(LeadContact(lead_id=lead.id, **{k: v for k, v in contacts.items() if k in CONTACT_FIELDS}))
    db.flush()
    raw = new_raw(db, lead, message, text, today, source=source)
    applied, pending = write_facts(db, lead, claims, raw, today)
    assert not pending  # a new lead has no earlier values
    return lead, raw, applied


def set_visibility(db: Session, lead: Lead, kind: str, raw: RawEntry | None, message_id, today) -> Change:
    """hide · restore · invalid, recorded in field_history like any other change."""
    if kind == "hide":
        return write_change(db, lead, "hidden_at", _now().isoformat(), raw, None, message_id, today)
    if kind == "restore":
        return write_change(db, lead, "hidden_at", None, raw, None, message_id, today)
    return write_change(db, lead, "status", "invalid", raw, None, message_id, today)


def record_purchase(db: Session, lead: Lead, model: str | None, raw: RawEntry, quote: str, today: date) -> list[Change]:
    cars = _car_ids(db)
    db.add(
        LeadEvent(
            lead_id=lead.id,
            type="purchased",
            car_model_id=cars.get(model) if model else None,
            occurred_at=raw.occurred_at or today,
            raw_entry_id=raw.id,
            quote=quote,
        )
    )
    db.flush()
    return [Change(lead_id=lead.id, field="event", old="", new="purchased")]


def undo_message(db: Session, message_id: int, today: date) -> list[int]:
    """Revert every write tied to one chat message (US-06). RAW stays, marked undone. Returns lead ids."""
    cache.forget_message(db, message_id)  # a corrected note must get a fresh reading (ADR-033)
    raws = db.scalars(
        select(RawEntry).where(RawEntry.chat_message_id == message_id, RawEntry.undone_at.is_(None))
    ).all()
    history = db.scalars(
        select(FieldHistory)
        .where(FieldHistory.chat_message_id == message_id, FieldHistory.undone_at.is_(None))
        .order_by(FieldHistory.id.desc())
    ).all()
    return undo_raws(db, raws, history, today)


def undo_raws(db: Session, raws: list[RawEntry], history: list[FieldHistory], today: date) -> list[int]:
    """Revert `history` (newest first) and what `raws` led to; a lead created by one of them becomes invalid."""
    now = _now()
    lead_ids = {r.lead_id for r in raws}
    for h in history:
        set_field(db, db.get_one(Lead, h.lead_id), h.field_name, h.old_value, today)
        h.undone_at = now
        lead_ids.add(h.lead_id)
    raw_ids = [r.id for r in raws]
    for e in db.scalars(select(LeadEvent).where(LeadEvent.raw_entry_id.in_(raw_ids))):
        e.undone_at = now
    for m in db.scalars(select(LeadInterestedModel).where(LeadInterestedModel.raw_entry_id.in_(raw_ids))):
        m.removed_at = now
    for r in raws:
        r.undone_at = now
        first = db.scalars(select(RawEntry.id).where(RawEntry.lead_id == r.lead_id).order_by(RawEntry.id)).first()
        if first == r.id:  # this message created the lead: take it off the screen
            db.get_one(Lead, r.lead_id).status = "invalid"
    db.flush()
    return sorted(lead_ids)

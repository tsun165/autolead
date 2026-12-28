"""ORM models for the MVP data model (ADR-023, diagram in ARCHITECTURE.md)."""

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str | None] = mapped_column(Text)
    salutation: Mapped[str | None] = mapped_column(Text)
    province: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="active")
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finance: Mapped[str | None] = mapped_column(Text)
    co_decider: Mapped[str | None] = mapped_column(Text)
    expected_purchase_date: Mapped[date | None] = mapped_column(Date)
    expected_purchase_stated_at: Mapped[date | None] = mapped_column(Date)
    summary_md: Mapped[str | None] = mapped_column(Text)
    current_score: Mapped[int | None] = mapped_column(Integer)
    current_tier: Mapped[str | None] = mapped_column(Text)


class LeadContact(Base):
    """PII kept apart so it never reaches the LLM (ADR-017)."""

    __tablename__ = "lead_contacts"

    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), primary_key=True)
    phone: Mapped[str | None] = mapped_column(Text, unique=True)
    zalo: Mapped[str | None] = mapped_column(Text)
    messenger: Mapped[str | None] = mapped_column(Text)
    full_name: Mapped[str | None] = mapped_column(Text)  # "Họ tên [..]": PII, never sent to the LLM (ADR-041)


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = _now()
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (UniqueConstraint("session_id", "client_msg_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id"))
    role: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    client_msg_id: Mapped[str | None] = mapped_column(Text)  # user messages: resend = same reply (ADR-032)
    reply_to_id: Mapped[int | None] = mapped_column(ForeignKey("chat_messages.id"))  # assistant -> user message
    reply: Mapped[dict | None] = mapped_column(JSON)  # assistant messages: the full ChatReply (ADR-037)
    created_at: Mapped[datetime] = _now()


class ChatAction(Base):
    """A button waiting to be pressed (confirm / choose); survives a server restart (ADR-032)."""

    __tablename__ = "chat_actions"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id"))
    kind: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(Text, default="pending")  # pending · done · expired
    choice: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AgentRun(Base):
    """Audit of one chat turn (ADR-039). No raw input: a hash only. Deleted after 90 days."""

    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_message_id: Mapped[int | None] = mapped_column(ForeignKey("chat_messages.id"))
    session_id: Mapped[int | None] = mapped_column(ForeignKey("chat_sessions.id"))
    input_hash: Mapped[str] = mapped_column(Text)
    provider: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str | None] = mapped_column(Text)
    barem_version: Mapped[str | None] = mapped_column(Text)
    tool_calls: Mapped[list | None] = mapped_column(JSON)
    dropped: Mapped[list | None] = mapped_column(JSON)
    guardrails: Mapped[list | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(Text)  # ok · degraded · failed · blocked
    error: Mapped[str | None] = mapped_column(Text)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    tokens: Mapped[int | None] = mapped_column(Integer)
    trace_id: Mapped[str | None] = mapped_column(Text)  # Langfuse, when on
    reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # "Báo sai"
    report_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()


class RawEntry(Base):
    """Append-only source of truth (ADR-011)."""

    __tablename__ = "raw_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"))
    source: Mapped[str] = mapped_column(Text)
    text_original: Mapped[str] = mapped_column(Text)
    occurred_at: Mapped[date | None] = mapped_column(Date)
    recorded_at: Mapped[datetime] = _now()
    chat_message_id: Mapped[int | None] = mapped_column(ForeignKey("chat_messages.id"))
    import_id: Mapped[int | None] = mapped_column(ForeignKey("imports.id"))  # Excel batch, undone as one (ADR-045)
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Work left for the backfill (ADR-040): saved while every LLM was down (signals not extracted),
    # or the summary patch failed for this note.
    pending: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    summary_pending: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class CarModel(Base):
    __tablename__ = "car_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    # Future work: not shown in the UI or API yet (warranty, aftersales).
    warranty_text: Mapped[str | None] = mapped_column(Text)
    aftersales_text: Mapped[str | None] = mapped_column(Text)


class Color(Base):
    """Shared color catalog (ADR-024)."""

    __tablename__ = "colors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    hex: Mapped[str | None] = mapped_column(Text)


class CarModelColor(Base):
    """Sellable variant: one model in one color, with its own price (ADR-025) and stock.

    stock_qty 0 = sold out; no row = the model is not offered in that color.
    """

    __tablename__ = "car_model_colors"

    car_model_id: Mapped[int] = mapped_column(ForeignKey("car_models.id"), primary_key=True)
    color_id: Mapped[int] = mapped_column(ForeignKey("colors.id"), primary_key=True)
    price: Mapped[int] = mapped_column(Integer)
    stock_qty: Mapped[int] = mapped_column(Integer, default=0)


class LeadEvent(Base):
    __tablename__ = "lead_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"))
    type: Mapped[str] = mapped_column(Text)
    contact_outcome: Mapped[str | None] = mapped_column(Text)
    car_model_id: Mapped[int | None] = mapped_column(ForeignKey("car_models.id"))
    occurred_at: Mapped[date | None] = mapped_column(Date)
    recorded_at: Mapped[datetime] = _now()
    raw_entry_id: Mapped[int | None] = mapped_column(ForeignKey("raw_entries.id"))
    quote: Mapped[str | None] = mapped_column(Text)
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FieldHistory(Base):
    __tablename__ = "field_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"))
    field_name: Mapped[str] = mapped_column(Text)
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    raw_entry_id: Mapped[int | None] = mapped_column(ForeignKey("raw_entries.id"))
    quote: Mapped[str | None] = mapped_column(Text)
    chat_message_id: Mapped[int | None] = mapped_column(ForeignKey("chat_messages.id"))
    changed_at: Mapped[datetime] = _now()
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Score(Base):
    __tablename__ = "scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"))
    score: Mapped[int] = mapped_column(Integer)
    tier: Mapped[str] = mapped_column(Text)
    rule_version: Mapped[str] = mapped_column(Text)
    breakdown: Mapped[dict | None] = mapped_column(JSON)
    llm_adjustment: Mapped[int | None] = mapped_column(Integer)
    llm_quote: Mapped[str | None] = mapped_column(Text)
    trigger: Mapped[str | None] = mapped_column(Text)
    computed_at: Mapped[datetime] = _now()


class LeadInterestedModel(Base):
    __tablename__ = "lead_interested_models"

    # Surrogate key: a model can be removed then added again for the same lead.
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"))
    car_model_id: Mapped[int] = mapped_column(ForeignKey("car_models.id"))
    raw_entry_id: Mapped[int | None] = mapped_column(ForeignKey("raw_entries.id"))
    quote: Mapped[str | None] = mapped_column(Text)
    added_at: Mapped[datetime] = _now()
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Promotion(Base):
    __tablename__ = "promotions"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    body_text: Mapped[str] = mapped_column(Text)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)


class PromotionCarModel(Base):
    __tablename__ = "promotion_car_models"

    promotion_id: Mapped[int] = mapped_column(ForeignKey("promotions.id"), primary_key=True)
    car_model_id: Mapped[int] = mapped_column(ForeignKey("car_models.id"), primary_key=True)


class Import(Base):
    """One uploaded Excel file (ADR-045). The file itself is not kept: its hash and the cell values are."""

    __tablename__ = "imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(Text)
    file_sha256: Mapped[str] = mapped_column(Text, index=True)  # same file uploaded again → ask first
    status: Mapped[str] = mapped_column(Text, default="preview")  # preview · running · done · failed · undone
    header_row: Mapped[int] = mapped_column(Integer)
    columns: Mapped[list] = mapped_column(JSON)  # [{header, field, matched}]
    questions: Mapped[list] = mapped_column(JSON, default=list)  # [{id, kind, text, options, answer}]
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ImportRow(Base):
    """One data row of an import. Written in the same transaction as the lead it creates, so a rerun never
    writes a row twice. `cells` holds the original values (PII), cleared after 90 days."""

    __tablename__ = "import_rows"
    __table_args__ = (UniqueConstraint("import_id", "row_no"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    import_id: Mapped[int] = mapped_column(ForeignKey("imports.id"))
    row_no: Mapped[int] = mapped_column(Integer)  # row number in the sheet, as the consultant sees it
    cells: Mapped[dict | None] = mapped_column(JSON)  # {header: original value}
    state: Mapped[str] = mapped_column(Text)  # ok · duplicate · invalid · done · failed
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id"))
    raw_entry_id: Mapped[int | None] = mapped_column(ForeignKey("raw_entries.id"))
    error: Mapped[str | None] = mapped_column(Text)


class LlmCache(Base):
    """Stable answers for identical inputs (ADR-033): same message → same extracted facts → same score.

    The key hashes the prompt version, model, barem version and the masked input. Undoing a message drops
    its entries, so a consultant who corrects a misread note is not stuck with the old reading.
    """

    __tablename__ = "llm_cache"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text)  # facts · json
    value: Mapped[dict] = mapped_column(JSON)
    chat_message_id: Mapped[int | None] = mapped_column(ForeignKey("chat_messages.id"))
    created_at: Mapped[datetime] = _now()

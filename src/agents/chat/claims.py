"""Check what the LLM claims a message says before anything is written (ADR-028, ADR-032).

The ReAct tools pass their arguments here: every quote must be verbatim text of the message and
contain cue words that fit the value; dates must be plausible. Whatever fails is dropped.
"""

import re
from datetime import date, timedelta
from difflib import get_close_matches

from pydantic import BaseModel, Field

from src.agents.chat import fold
from src.agents.chat.cues import AGENT_CHECKS as CHECKS
from src.agents.chat.cues import CLAUSE_BREAK, NOT_INVOLVED, NOT_TOOK_PART, NOT_YET, NOT_YET_AFTER, TOOK_PART
from src.agents.chat.dates import occurred_on

FIELD_VALUES = {
    "finance": ("insufficient", "enough_with_loan", "enough_cash"),
    "co_decider": ("self", "yes_involved", "yes_not_involved"),
}
EVENT_TYPES = ("contact", "test_drive", "deposit", "deposit_cancelled")
OUTCOMES = ("answered", "no_answer", "rejected")
# Interested models are read by code from the clause around each model name (ADR-023):
# a cue right before the name ("không quan tâm VF 7", "đổi sang VF 8"), only filler words in between.
FILLER = r"(\s+(mẫu|xe|dòng|con|cái|tới|đến|với|lại|phương án))*"
DROP_CUE = r"không\s+(còn\s+)?(quan tâm|thích|lấy|mua|chọn|xem)|thôi|bỏ|(chuyển|đổi)\s+từ|hết\s+quan tâm"
ONLY_CUE = r"(đổi|chuyển)(\s+hẳn)?\s+(qua|sang)|sang|quay\s+(về|lại)|chỉ\s+(quan tâm|lấy|thích|chọn|muốn)|chốt(\s+(mua|lấy|đặt cọc|cọc))?"
DROP_AFTER = r"^\s*(thì\s+|cũng\s+)?(không\s+(còn\s+)?(quan tâm|thích|lấy|mua)|thôi|bỏ)"
# Anything written like a model name ("VF 10", "VF Wlid") that the catalog does not know.
MODEL_LIKE = r"(?<!\w)VF\s*[A-Za-z0-9]+(?!\w)"


class LeadRef(BaseModel):
    code: int | None = None
    salutation: str | None = None
    name: str | None = None


class SignalOut(BaseModel):
    field: str
    value: str
    quote: str


class ModelOut(BaseModel):
    name: str
    quote: str


class EventOut(BaseModel):
    type: str
    outcome: str | None = None
    model: str | None = None
    quote: str
    day: date | None = None  # when it happened, read by code from the clause (dates.py); None = day written


class InventoryQuery(BaseModel):
    model: str | None = None
    color: str | None = None


class LeadFilter(BaseModel):
    milestone: str | None = None
    since_days: int | None = None
    tier: str | None = None
    pickup: str | None = None  # today | tomorrow | this_week | next_week (ADR-050)
    model: str | None = None  # a catalog name (ADR-052)
    no_contact_days: int | None = None


class Claims(BaseModel):
    lead: LeadRef = Field(default_factory=LeadRef)
    signals: list[SignalOut] = []
    models: list[ModelOut] = []
    dropped_models: list[ModelOut] = []  # no longer interested (ADR-023)
    only_model: ModelOut | None = None  # "đổi sang / quay về VF 7": every other model is dropped
    events: list[EventOut] = []
    dropped: list[str] = []  # claims the code refused, logged for debugging and eval
    notes: list[str] = []  # told to the consultant, e.g. a dropped model the lead never had

    @property
    def has_facts(self) -> bool:
        return bool(self.signals or self.models or self.dropped_models or self.only_model or self.events)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip().lower()


def _null(value):
    return None if value in (None, "", "null", "None") else value


def _verbatim(quote: str, message: str) -> str:
    """The message's own spelling of a quote, matched without case or diacritics ("VF WIld", "khong bat may")."""
    span = fold.find(quote, message)
    return message[span[0] : span[1]] if span else quote


# "anh Định", "chị Hẹn": a name is not an intent word. Only a capitalised word after the salutation.
NAME = re.compile(r"(?<!\w)(anh|chị|em|cô|chú|bác|ông|bà)\s+(\w+)")


def _clause(message: str, start: int, end: int, breaks: str = CLAUSE_BREAK) -> tuple[int, int]:
    """The clause of `message` around [start, end): from the break before `start` to the break after `end`."""
    cuts = fold.spans(breaks, message)
    left = max((e for s, e in cuts if e <= start), default=0)
    right = min((s for s, e in cuts if s >= end), default=len(message))
    return left, right


def _took_part(message: str) -> str | None:
    """The first clause of `message` that says a relative took part ("rủ chồng ra xem VF Wild"), else None."""
    for m in re.finditer(r"[^,.;!?\n]+", message):
        if fold.search(TOOK_PART, m.group(0)) and not fold.search(NOT_TOOK_PART, m.group(0)):
            return m.group(0).strip()
    return None


def _not_yet(message: str, start: int, end: int) -> bool:
    """An intent or a "not yet" around the action word at [start, end) (ADR-022, A2.4): before it in its clause
    ("muốn đặt cọc" even when the quote is cut to "đặt cọc", "tuần sau mới cọc"), or a question or a no right
    after it ("lái thử chưa?", "cọc thì chưa"). Other clauses do not count ("đã lái thử, tuần sau mới cọc")."""
    left, right = _clause(message, start, end)
    before = NAME.sub(lambda m: m.group(1) if m.group(2)[:1].isupper() else m.group(0), message[left:end])
    return bool(fold.search(NOT_YET, before) or fold.search(NOT_YET_AFTER, message[end:right]))


def _name_re(name: str) -> str:
    """ "VF 7" matches "VF7", "vf 7" but not "VF 70"."""
    return r"(?<!\w)" + r"\s*".join(map(re.escape, name.split())) + r"(?!\w)"


def mentions(text: str, catalog: list[str]) -> list[tuple[str, int, int]]:
    """(catalog name, start, end) of every model named in `text`, in order; the longest name wins."""
    found: list[tuple[str, int, int]] = []
    for name in sorted(catalog, key=len, reverse=True):
        for m in re.finditer(_name_re(name), text, re.I):
            if all(m.end() <= s or m.start() >= e for _, s, e in found):
                found.append((name, m.start(), m.end()))
    return sorted(found, key=lambda x: x[1])


def model_name(raw: str | None, catalog: list[str]) -> str | None:
    """Match "vf5", "VF 5 Plus" to a catalog name."""
    found = mentions(raw or "", catalog)
    return found[0][0] if found else None


def read_models(message: str, catalog: list[str]) -> tuple[list[ModelOut], ModelOut | None]:
    """(models dropped, the only model kept) from cue words around each model name, clause by clause."""
    dropped, only = [], None
    for clause in re.finditer(r"[^,.;!?\n]+", message):
        text = clause.group(0)
        found = mentions(text, catalog)
        for i, (name, start, end) in enumerate(found):
            before = text[found[i - 1][2] if i else 0 : start].lower()
            after = text[end : found[i + 1][1] if i + 1 < len(found) else len(text)].lower()
            item = ModelOut(name=name, quote=text.strip())
            if re.search(rf"(?<!\w)({DROP_CUE}){FILLER}\s*$", before) or re.match(DROP_AFTER, after):
                dropped.append(item)
            elif re.search(rf"(?<!\w)({ONLY_CUE}){FILLER}\s*$", before):
                only = item
    return dropped, only


def unknown_models(message: str, catalog: list[str]) -> list[tuple[str, str | None]]:
    """("VF Wlid", "VF Wild") for each model-like word the catalog does not know, with the closest name."""
    known = [(s, e) for _, s, e in mentions(message, catalog)]
    keys = {re.sub(r"\s", "", n).lower(): n for n in catalog}
    out = []
    for m in re.finditer(MODEL_LIKE, message, re.I):
        if any(s <= m.start() < e for s, e in known):
            continue
        close = get_close_matches(re.sub(r"\s", "", m.group(0)).lower(), list(keys), n=1, cutoff=0.8)
        out.append((m.group(0), keys[close[0]] if close else None))
    return out


def check_claims(data: dict, message: str, today: date, catalog: list[str]) -> Claims:
    """Keep only the signals, models, events and lead reference that `message` really supports."""
    lead = data.get("lead") if isinstance(data.get("lead"), dict) else {}
    c = Claims(lead=LeadRef.model_validate({k: _null(v) for k, v in lead.items()}))
    text = _norm(message)

    def quoted(quote: str) -> tuple[int, int] | None:
        """Where the quote is in the message, compared without diacritics (A2.7): a note typed without them, or
        a quote the model wrote with them, still counts. Cue words are then read on the message's own words."""
        return fold.find(quote, message) if quote else None

    for item in data.get("signals") or []:
        s = SignalOut.model_validate(item)
        span = quoted(s.quote)
        ok = span is not None
        if ok:
            s.quote = message[span[0] : span[1]]
        if ok and s.field in FIELD_VALUES:
            ok = s.value in FIELD_VALUES[s.field] and bool(fold.search(CHECKS[(s.field, s.value)], s.quote))
            if ok and (s.field, s.value) == ("co_decider", "yes_involved"):
                ok = not fold.search(NOT_INVOLVED, s.quote)  # "vợ anh không đi cùng"
            if not ok and (s.field, s.value) == ("co_decider", "yes_involved"):
                clause = _took_part(message)  # the quote was cut too short: "ông xã" (golden 17/10)
                ok, s.quote = bool(clause), clause or s.quote
        elif ok and s.field == "expected_purchase_date":
            try:
                ok = today <= date.fromisoformat(s.value) <= today + timedelta(days=730)
            except ValueError:
                ok = False
        else:
            ok = False
        (c.signals.append(s) if ok else c.dropped.append(f"signal {s.field}={s.value} «{s.quote}»"))

    # A model counts only if the message names it; the quote is the message's own spelling ("VF7").
    named = {name: message[s:e] for name, s, e in reversed(mentions(message, catalog))}
    for item in data.get("models") or []:
        m = ModelOut.model_validate({"quote": "", **item})
        name = model_name(m.name, catalog)
        if name in named and name not in [x.name for x in c.models]:
            c.models.append(ModelOut(name=name, quote=named[name]))
        else:
            c.dropped.append(f"model {m.name} not named in the message")
    c.dropped_models, c.only_model = read_models(message, catalog)
    gone = {x.name for x in c.dropped_models}
    c.models = [x for x in c.models if x.name not in gone]  # "bỏ VF 7" never also adds VF 7
    if c.only_model and c.only_model.name not in [x.name for x in c.models]:
        c.models.append(ModelOut(name=c.only_model.name, quote=named[c.only_model.name]))

    for item in data.get("events") or []:
        e = EventOut.model_validate({k: _null(v) for k, v in item.items()})
        span = quoted(e.quote) if e.type in EVENT_TYPES else None
        ok = span is not None
        if ok:
            e.quote = message[span[0] : span[1]]
        if ok and e.type == "contact":
            if e.outcome is None:  # a contact quoted without its outcome: read it from the quote (golden 17/10)
                e.outcome = next(
                    (o for o in ("rejected", "no_answer") if fold.search(CHECKS[("contact", o)], e.quote)), None
                )
            ok = e.outcome in OUTCOMES
            if ok and e.outcome != "answered":
                ok = bool(fold.search(CHECKS[("contact", e.outcome)], e.quote))
        elif ok:
            cue = fold.spans(CHECKS[(e.type, None)], e.quote)
            ok = bool(cue) and not _not_yet(message, span[0] + cue[0][0], span[0] + cue[0][1])
            e.outcome = None
        e.model = model_name(e.model, catalog) if e.model else None
        (c.events.append(e) if ok else c.dropped.append(f"event {e.type}/{e.outcome} «{e.quote}»"))

    if c.lead.salutation not in (None, "anh", "chị"):
        c.lead.salutation = None
    if c.lead.salutation is None and c.lead.name:
        said = re.search(rf"(?<!\w)(anh|chi)\s+{re.escape(fold.fold(c.lead.name))}(?!\w)", fold.fold(message))
        c.lead.salutation = {"anh": "anh", "chi": "chị"}[said.group(1)] if said else None
    # Which lead comes from THIS message only — never carried over from the context (chat.md).
    if c.lead.code is not None and not re.search(rf"(?<!\d){c.lead.code}(?!\d)", text):
        c.dropped.append(f"lead code {c.lead.code} not in the message")
        c.lead.code = None
    if c.lead.name and not fold.find(c.lead.name, message):
        c.dropped.append(f"lead name {c.lead.name} not in the message")
        c.lead.name = None
    for item in c.signals + c.models + c.dropped_models + c.events:
        item.quote = _verbatim(item.quote, message)
    for e in c.events:
        e.day = occurred_on(message, e.quote, today)
    return c

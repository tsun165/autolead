"""API routes — contract in docs/api-contract.md."""

import json
import logging
import queue
import threading
from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from src.agents.chat import actions, backfill
from src.agents.chat import service as chat
from src.agents.chat.replies import ChatReply
from src.api.auth import require_user
from src.api.errors import api_error
from src.api.limits import check_rate
from src.config import get_settings
from src.db import catalog, leads
from src.db.inventory import ModelStock, inventory_summary
from src.db.models import ChatSession, Import
from src.db.session import SessionLocal, get_session
from src.db.timeline import TimelineItem, lead_timeline
from src.imports import reader
from src.imports import service as imports
from src.models.schemas import ChatMessageRequest
from src.vision import reader as vision
from src.vision import vlm

log = logging.getLogger(__name__)
router = APIRouter()


@router.get("/leads", response_model=list[leads.LeadCard])
def list_leads(
    tier: Literal["hot", "warm", "cold"] | None = None,
    q: str | None = None,
    session: Session = Depends(get_session),
):
    return leads.list_leads(session, tier, q)


@router.get("/leads/{lead_id}", response_model=leads.LeadCard)
def get_lead(lead_id: int, session: Session = Depends(get_session)):
    card = leads.get_lead_card(session, lead_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return card


@router.get("/leads/{lead_id}/timeline", response_model=list[TimelineItem])
def get_lead_timeline(lead_id: int, include_undone: bool = False, session: Session = Depends(get_session)):
    if leads.get_lead_card(session, lead_id) is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead_timeline(session, lead_id, include_undone)


@router.get("/raw-entries/{entry_id}", response_model=leads.RawEntryOut)
def get_raw_entry(entry_id: int, session: Session = Depends(get_session)):
    raw = leads.get_raw_entry(session, entry_id)
    if raw is None:
        raise HTTPException(status_code=404, detail="Raw entry not found")
    return raw


class SessionOut(BaseModel):
    session_id: int


def _today() -> date:
    return date.today()


def _backfill_in_background() -> None:
    """Up to 5 notes left pending while the LLM was down (ADR-040); never fails the request."""
    try:
        with SessionLocal() as db:
            backfill.run(db, _today(), limit=5)
    except Exception:
        log.warning("background backfill failed", exc_info=True)


@router.post("/chat/sessions", response_model=SessionOut)
def start_chat_session(background: BackgroundTasks, session: Session = Depends(get_session)):
    session_id = chat.start_session(session, _today())
    background.add_task(_backfill_in_background)
    return SessionOut(session_id=session_id)


@router.post("/chat/sessions/{session_id}/end", status_code=204)
def end_chat_session(session_id: int, session: Session = Depends(get_session)):
    _session_or_404(session, session_id)
    chat.end_session(session, session_id, _today())


def _before_turn(session: Session, session_id: int, request: ChatMessageRequest, user: str) -> None:
    _session_or_404(session, session_id)
    settings = get_settings()
    if len(request.text) > settings.chat_max_chars:
        raise api_error(422, "invalid_request", f"Tin nhắn tối đa {settings.chat_max_chars} ký tự.")
    if chat.session_message_count(session, session_id) >= settings.chat_per_session:
        raise api_error(
            429, "rate_limited", f"Phiên chat đã đủ {settings.chat_per_session} tin; tải lại trang để mở phiên mới."
        )
    check_rate(user)


@router.post("/chat/sessions/{session_id}/messages", response_model=ChatReply)
def send_chat_message(
    session_id: int,
    request: ChatMessageRequest,
    user: str = Depends(require_user),
    session: Session = Depends(get_session),
):
    _before_turn(session, session_id, request, user)
    try:
        return chat.handle_message(
            session,
            session_id,
            request.text,
            _today(),
            client_msg_id=request.client_msg_id,
            user_id=user,
            source=request.source,
        )
    except OperationalError as exc:
        raise api_error(503, "agent_unavailable", "Cơ sở dữ liệu tạm lỗi, chưa ghi gì. Thử lại sau.") from exc


@router.post("/chat/sessions/{session_id}/messages/stream")
def stream_chat_message(
    session_id: int,
    request: ChatMessageRequest,
    user: str = Depends(require_user),
    session: Session = Depends(get_session),
):
    """SSE (ADR-037): status* → reply → done, or error. The turn runs in its own thread and DB session."""
    _before_turn(session, session_id, request, user)
    events: queue.Queue = queue.Queue()

    def work() -> None:
        try:
            with SessionLocal() as db:
                reply = chat.handle_message(
                    db,
                    session_id,
                    request.text,
                    _today(),
                    client_msg_id=request.client_msg_id,
                    user_id=user,
                    status=lambda text: events.put({"type": "status", "text": text}),
                    step=lambda event: events.put({"type": "step", **event}),
                    source=request.source,
                )
            events.put({"type": "reply", "reply": reply.model_dump(mode="json")})
            events.put({"type": "done", "message_id": reply.message_id})
        except Exception:
            log.exception("stream turn failed for session %s", session_id)
            events.put(
                {
                    "type": "error",
                    "error": "agent_unavailable",
                    "message": "Lỗi khi xử lý, chưa ghi gì. Thử lại giúp mình.",
                }
            )
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()

    def stream():
        while (event := events.get()) is not None:
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(stream(), media_type="text/event-stream", headers=headers)


class ActionRequest(BaseModel):
    choice: str = Field(..., min_length=1, max_length=50)


@router.post("/chat/sessions/{session_id}/actions/{action_id}", response_model=ChatReply)
def press_action(session_id: int, action_id: str, request: ActionRequest, session: Session = Depends(get_session)):
    _session_or_404(session, session_id)
    try:
        return actions.press(session, session_id, action_id, request.choice, _today())
    except LookupError as exc:
        raise api_error(404, "not_found", "Không có nút này.") from exc
    except actions.ActionResolvedError as exc:
        raise api_error(409, "action_resolved", "Nút này đã được bấm hoặc đã hết hạn.") from exc
    except ValueError as exc:
        raise api_error(400, "invalid_request", "Lựa chọn không hợp lệ.") from exc


class ReportRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


@router.post("/chat/messages/{message_id}/report", status_code=204)
def report_reply(message_id: int, request: ReportRequest, session: Session = Depends(get_session)):
    if not chat.report(session, message_id, request.reason):
        raise api_error(404, "not_found", "Không có lượt chat này.")


@router.post("/chat/sessions/{session_id}/undo", response_model=ChatReply)
def undo_last_write(session_id: int, session: Session = Depends(get_session)):
    _session_or_404(session, session_id)
    return chat.undo_last(session, session_id, _today())


def _session_or_404(session: Session, session_id: int) -> None:
    if session.get(ChatSession, session_id) is None:
        raise api_error(404, "not_found", "Không có phiên chat này.")


@router.get("/car-models", response_model=list[catalog.CarModelOut])
def list_car_models(name: str | None = None, session: Session = Depends(get_session)):
    return catalog.list_car_models(session, name)


@router.get("/inventory", response_model=list[ModelStock])
def get_inventory(name: str | None = None, session: Session = Depends(get_session)):
    return inventory_summary(session, name)


@router.get("/promotions", response_model=list[catalog.PromotionOut])
def list_promotions(
    q: str | None = None,
    car_model_id: int | None = None,
    include_expired: bool = False,
    session: Session = Depends(get_session),
):
    return catalog.list_promotions(session, date.today(), q, car_model_id, include_expired)


# --- Excel import (ADR-045) ---

MAX_IMPORT_BYTES = 1_000_000


class ImportUpdate(BaseModel):
    answers: dict[str, str] | None = None
    mapping: dict[str, str] | None = None


def _import_or_404(session: Session, import_id: int) -> Import:
    batch = session.get(Import, import_id)
    if batch is None:
        raise api_error(404, "not_found", "Không có lần nạp file này.")
    return batch


@router.post("/imports")
def upload_import(file: UploadFile, session: Session = Depends(get_session)):
    data = file.file.read(MAX_IMPORT_BYTES + 1)
    if len(data) > MAX_IMPORT_BYTES:
        raise api_error(413, "file_too_large", "File lớn hơn 1 MB.")
    try:
        batch, result = imports.create(session, file.filename or "file", data)
    except reader.FileUnsupportedError:
        raise api_error(415, "file_unsupported", "Chỉ nhận file .xlsx hoặc .csv.") from None
    except reader.TooManyRowsError:
        raise api_error(413, "file_too_large", f"File có hơn {reader.MAX_ROWS} dòng khách.") from None
    except reader.NoHeaderError:
        raise api_error(422, "no_header", "Không tìm thấy dòng tiêu đề có cột tên và cột liên lạc.") from None
    return imports.job(session, batch, result)


@router.get("/chat/image/status")
def chat_image_status():
    """Can a chat screenshot be read now (ADR-049)? A one-second ping: the "+" menu enables "Ảnh" from it."""
    return vlm.status()


@router.post("/chat/image")
def read_chat_image(file: UploadFile):
    """A chat screenshot → bubbles with speaker and text, for the consultant to review (ADR-049).

    Writes nothing and keeps nothing: the reviewed transcript comes back as a chat message with source="image".
    """
    max_bytes = get_settings().vlm_max_bytes
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise api_error(413, "file_too_large", f"Ảnh lớn hơn {max_bytes // 1_000_000} MB.")
    try:
        return vision.read_chat_image(data)
    except vision.ImageError as exc:
        raise api_error(422, "image_unreadable", str(exc)) from None
    except vlm.VlmUnavailableError as exc:
        raise api_error(503, "vlm_unavailable", str(exc)) from None


@router.put("/imports/{import_id}")
def update_import(import_id: int, request: ImportUpdate, session: Session = Depends(get_session)):
    batch = _import_or_404(session, import_id)
    try:
        result = imports.update(session, batch, request.answers, request.mapping)
    except imports.ImportStateError:
        raise api_error(409, "import_state", "Lần nạp này không còn ở bước xem trước.") from None
    except imports.BadAnswerError as error:
        raise api_error(422, "invalid_request", f"Câu trả lời hoặc cột không hợp lệ: {error}") from None
    return imports.job(session, batch, result)


@router.get("/imports/{import_id}")
def get_import(import_id: int, session: Session = Depends(get_session)):
    return imports.job(session, _import_or_404(session, import_id))


@router.post("/imports/{import_id}/commit", status_code=202)
def commit_import(import_id: int, background: BackgroundTasks, session: Session = Depends(get_session)):
    batch = _import_or_404(session, import_id)
    try:
        imports.start(session, batch)
    except imports.QuestionsOpenError:
        raise api_error(409, "questions_open", "Còn câu hỏi chưa trả lời.") from None
    except imports.ImportStateError:
        raise api_error(409, "import_state", "Lần nạp này đang chạy, đã xong hoặc đã huỷ.") from None
    background.add_task(imports.run_in_background, import_id, _today())
    return imports.job(session, batch)


@router.post("/imports/{import_id}/undo")
def undo_import(import_id: int, session: Session = Depends(get_session)):
    batch = _import_or_404(session, import_id)
    try:
        imports.undo(session, batch, _today())
    except imports.ImportStateError:
        raise api_error(409, "import_state", "Chỉ hoàn tác được lần nạp đã chạy xong hoặc dừng giữa chừng.") from None
    return imports.job(session, batch)

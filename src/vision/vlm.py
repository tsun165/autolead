"""The VLM that copies the text of one chat bubble, over an OpenAI-compatible API (ADR-049).

A plain httpx client on purpose: the LLM gateway traces to Langfuse, and an image must never go there (ADR-017).
Nothing from the image is logged either. A VLM off this machine is refused unless VLM_ALLOW_REMOTE is set.
"""

import base64
import io
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import httpx
from PIL import Image

from src.config import get_settings

PROMPT = (
    "Chép lại nguyên văn chữ trong ảnh, giữ đúng dấu tiếng Việt, chữ viết tắt và con số. "
    "Chỉ trả về phần chữ, không giải thích."
)
# The system prompt Vintern was trained with (Hermes-2 template); without it the model answers off (MVP, 06/10).
VINTERN_SYSTEM = (
    "Bạn là một mô hình trí tuệ nhân tạo đa phương thức Tiếng Việt có tên gọi là Vintern, được phát triển "
    "bởi người Việt. Bạn là một trợ lý trí tuệ nhân tạo hữu ích và không gây hại."
)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "host.docker.internal"}  # the last one: the host, seen from Docker


class VlmUnavailableError(Exception):
    """No VLM to read with: off, refused (remote without permission) or not answering."""


def is_local(url: str) -> bool:
    return (urlparse(url).hostname or "") in LOCAL_HOSTS


def problem() -> str | None:
    """Why the VLM cannot be used, in Vietnamese for the UI; None when it can."""
    settings = get_settings()
    if not settings.vlm_base_url:
        return "Chưa cấu hình VLM đọc ảnh (VLM_BASE_URL)."
    if not is_local(settings.vlm_base_url) and not settings.vlm_allow_remote:
        return "VLM nằm ngoài máy chủ: ảnh có thông tin khách sẽ rời máy, cần bật VLM_ALLOW_REMOTE (ADR-017)."
    return None


def status(timeout: float = 1.0) -> dict:
    """Is the VLM up? A short ping so the page never waits on a VLM that is down."""
    settings = get_settings()
    reason = problem()
    if reason is None:
        try:
            r = httpx.get(settings.vlm_base_url.rstrip("/") + "/models", headers=_headers(), timeout=timeout)
            if r.status_code >= 400:
                reason = f"VLM trả lỗi HTTP {r.status_code}."
        except httpx.HTTPError:
            reason = "VLM chưa chạy (không kết nối được)."
    return {
        "enabled": reason is None,
        "model": settings.vlm_model,
        "local": is_local(settings.vlm_base_url),
        "reason": reason,
    }


def _headers() -> dict:
    key = get_settings().vlm_api_key
    return {"Authorization": f"Bearer {key}"} if key else {}


def _data_url(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _ask(client: httpx.Client, img: Image.Image) -> str:
    settings = get_settings()
    messages = [{"role": "system", "content": VINTERN_SYSTEM}] if "vintern" in settings.vlm_model.lower() else []
    messages.append(
        {
            "role": "user",
            "content": [{"type": "image_url", "image_url": {"url": _data_url(img)}}, {"type": "text", "text": PROMPT}],
        }
    )
    r = client.post(
        "/chat/completions",
        json={"model": settings.vlm_model, "temperature": 0, "max_tokens": 160, "messages": messages},
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"].get("content") or ""


def read_crops(crops: list[Image.Image]) -> list[str]:
    """The raw text of each bubble, in order. Raises VlmUnavailableError when the VLM cannot be used."""
    reason = problem()
    if reason:
        raise VlmUnavailableError(reason)
    settings = get_settings()
    try:
        with (
            httpx.Client(
                base_url=settings.vlm_base_url.rstrip("/"), headers=_headers(), timeout=settings.vlm_timeout_s
            ) as client,
            ThreadPoolExecutor(settings.vlm_workers) as pool,
        ):
            return list(pool.map(lambda c: _ask(client, c), crops))
    except httpx.HTTPError as exc:
        raise VlmUnavailableError(f"VLM lỗi khi đọc ảnh: {type(exc).__name__}.") from exc


_PREFIX = re.compile(r"^\s*(văn bản|nội dung|chữ trong ảnh|đoạn văn)[^:]{0,30}:\s*", re.I)
_ZALO_TIME = re.compile(r"\s*\b\d{2}:\d{2}\s*$")
_DURATION = re.compile(r"\d{1,2}:\d{2}")


def clean(text: str, kind: str) -> str:
    """Drop the model's lead-in and Zalo's send time; a voice message keeps only its duration."""
    if kind == "voice":
        m = _DURATION.search(text)
        return f"[tin nhắn thoại {m.group(0)}]" if m else "[tin nhắn thoại]"
    t = re.sub(r"\s*\n\s*", " ", _PREFIX.sub("", text.strip()))
    return _ZALO_TIME.sub("", t).strip().strip('"“”').strip()  # the send time may sit after a closing quote

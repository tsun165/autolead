"""A chat screenshot → the lines the consultant reviews before anything is written (ADR-043, ADR-049)."""

import io
import time

from PIL import Image, UnidentifiedImageError

from src.vision import vlm
from src.vision.bubbles import for_vlm, split_bubbles

APP = {"zalo": "Zalo", "messenger": "Messenger"}


class ImageError(ValueError):
    """The upload is not a chat screenshot we can read; the message is for the UI."""


def open_image(data: bytes) -> Image.Image:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise ImageError("Không đọc được file ảnh (cần PNG, JPG hoặc WEBP).") from exc
    return img.convert("RGB")


def read_chat_image(data: bytes) -> dict:
    """Split the bubbles (code), copy each one's text (VLM). Nothing is stored; the image is dropped after this."""
    began = time.monotonic()
    img = open_image(data)
    platform, bubbles = split_bubbles(img)
    if not bubbles:
        raise ImageError(
            "Không tìm thấy bong bóng chat nào. Hiện chỉ đọc được ảnh chụp Zalo hoặc Messenger giao diện sáng."
        )
    texts = vlm.read_crops([for_vlm(b) for b in bubbles])
    lines = []
    for b, raw in zip(bubbles, texts, strict=True):
        text = vlm.clean(raw, b.kind)
        if text:
            lines.append({"speaker": b.speaker, "text": text, "kind": b.kind, "box": list(b.box)})
    return {
        "platform": platform,
        "app": APP.get(platform, platform),
        "size": [img.width, img.height],
        "lines": lines,
        "bubbles": len(bubbles),
        "model": vlm.get_settings().vlm_model,
        "ms": round((time.monotonic() - began) * 1000),
    }

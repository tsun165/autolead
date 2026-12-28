"""Split a chat screenshot into bubbles with code (OpenCV) and tell who spoke from the bubble's colour and side.

Why not let the VLM guess the speaker: a 1B model often mixes left and right, and one wrong bubble flips the meaning
("Em vay được không?" from the consultant becomes the customer's). Code does what it can do surely; the VLM only reads.
Ported from the team's chat OCR MVP.

Limits: the default light theme of Zalo and Messenger only; dark mode, custom chat backgrounds and group chats need
more rules.
"""

from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageOps

# Bubble colour (RGB) and tolerance per platform, default light theme.
PALETTE = {
    "zalo": {"KH": ((255, 255, 255), 4), "TVV": ((219, 235, 255), 8)},
    "messenger": {"KH": ((233, 233, 235), 6), "TVV": ((0, 132, 255), 40)},
}


@dataclass
class Bubble:
    speaker: str  # "TVV" (right, whoever took the screenshot) | "KH" (left)
    box: tuple[int, int, int, int]  # x0, y0, x1, y1
    crop: Image.Image = field(repr=False)
    kind: str = "text"  # text | voice — a voice message is recognised by code, never guessed by the VLM


def is_voice(crop: Image.Image) -> bool:
    """A voice message: a low (one-line) bubble with a dark blue ▶ at its left edge. Plain text never has that blue."""
    a = np.asarray(crop.convert("RGB")).astype(np.int16)
    h, w = a.shape[:2]
    if h > 0.12 * w + 60:
        return False
    bg = np.median(a.reshape(-1, 3), axis=0)
    if bg.min() < 180:  # light bubbles only (a Messenger blue bubble is blue all over)
        return False
    left = a[:, : max(1, w // 5)]
    blue = (left[:, :, 2] > 200) & (left[:, :, 0] < 60) & (left[:, :, 1] < 160)
    return blue.sum() > 0.01 * left.shape[0] * left.shape[1]


def detect_platform(img: Image.Image) -> str:
    a = np.asarray(img.convert("RGB"))
    r, _g, b = a[: max(20, a.shape[0] // 20)].reshape(-1, 3).mean(axis=0)
    return "zalo" if b > 180 and r < 90 else "messenger"


def _chat_area(a: np.ndarray, platform: str) -> tuple[int, int]:
    """First and last row of the message area (drops the status bar, the header and the input box)."""
    h, w = a.shape[:2]
    s = w / 720
    top = int(104 * s)
    if platform == "zalo":
        blue = (a[:, :, 2] > 200) & (a[:, :, 0] < 60)
        rows = blue.mean(axis=1) > 0.6
        y = 0
        while y < h // 3 and rows[y]:
            y += 1
        if y > 10:
            top = y
    bottom = h - int(66 * s)
    return top + 2, bottom - 2


def _mask(a: np.ndarray, color: tuple[int, int, int], tol: int) -> np.ndarray:
    diff = np.abs(a.astype(np.int16) - np.array(color, dtype=np.int16)).max(axis=2)
    return (diff <= tol).astype(np.uint8) * 255


def normalize_crop(crop: Image.Image) -> Image.Image:
    """Dark text on a light background (Messenger's blue bubble has white text), easier to read."""
    gray = ImageOps.grayscale(crop)
    if np.asarray(gray).mean() < 140:
        gray = ImageOps.invert(gray)
    return ImageOps.autocontrast(gray).convert("RGB")


def for_vlm(bubble: Bubble) -> Image.Image:
    """What the VLM sees: a voice message only as its duration at the right edge (the ▶ and wave get misread)."""
    c = bubble.crop
    if bubble.kind == "voice":
        c = c.crop((int(c.width * 0.7), 0, c.width, c.height))
    return normalize_crop(c)


def split_bubbles(img: Image.Image, platform: str | None = None) -> tuple[str, list[Bubble]]:
    img = img.convert("RGB")
    platform = platform or detect_platform(img)
    a = np.asarray(img)
    h, w = a.shape[:2]
    y0, y1 = _chat_area(a, platform)
    min_w, min_h = int(0.07 * w), int(0.045 * w)

    found: list[Bubble] = []
    for speaker, (color, tol) in PALETTE[platform].items():
        m = np.zeros((h, w), np.uint8)
        m[y0:y1] = _mask(a[y0:y1], color, tol)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            x, y, bw, bh = cv2.boundingRect(c)
            if bw < min_w or bh < min_h or bw > 0.9 * w:
                continue
            if cv2.contourArea(c) < 0.6 * bw * bh:  # a bubble almost fills its box (drops stray colour)
                continue
            side = "TVV" if x + bw / 2 > w / 2 else "KH"
            if side != speaker and min(x, w - (x + bw)) > 0.1 * w:
                continue  # colour matches but wrong side and not at the edge: skip
            crop = img.crop((x, y, x + bw, y + bh))
            found.append(Bubble(speaker, (x, y, x + bw, y + bh), crop, "voice" if is_voice(crop) else "text"))
    found.sort(key=lambda b: b.box[1])
    return platform, found

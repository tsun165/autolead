from typing import Literal

from pydantic import BaseModel, Field


class ChatMessageRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000, description="Tin nhắn của tư vấn viên")
    client_msg_id: str | None = Field(
        default=None, max_length=64, description="UUID do giao diện sinh; gửi lại cùng id trả đúng reply cũ (ADR-040)"
    )
    source: Literal["chat", "image"] = Field(
        default="chat", description="image = đoạn chat đọc từ ảnh chụp, TVV đã duyệt (ADR-049): RAW lưu nguồn 'ảnh'"
    )

"""JSON Lines protocol helpers."""
from __future__ import annotations

import json
from typing import Any

MAX_FRAME_BYTES = 16 * 1024
MAX_MESSAGE_LENGTH = 4_000


class ProtocolError(ValueError):
    """Incoming protocol frame is malformed."""


def encode_packet(packet: dict[str, Any]) -> bytes:
    if not isinstance(packet, dict):
        raise ProtocolError("전송 데이터는 JSON 객체여야 합니다.")
    try:
        encoded = json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
    except (TypeError, ValueError) as exc:
        raise ProtocolError(f"JSON 인코딩 실패: {exc}") from exc
    if len(encoded) > MAX_FRAME_BYTES:
        raise ProtocolError("메시지 프레임이 너무 큽니다.")
    return encoded


def decode_packet(line: bytes) -> dict[str, Any]:
    if not line:
        raise ProtocolError("빈 프레임입니다.")
    if len(line) > MAX_FRAME_BYTES:
        raise ProtocolError("메시지 프레임이 너무 큽니다.")
    try:
        value = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("올바른 UTF-8 JSON이 아닙니다.") from exc
    if not isinstance(value, dict):
        raise ProtocolError("메시지 최상위 값은 JSON 객체여야 합니다.")
    if not isinstance(value.get("type"), str):
        raise ProtocolError("메시지 type 필드가 필요합니다.")
    return value


def validate_chat_text(text: Any) -> str:
    if not isinstance(text, str):
        raise ProtocolError("메시지 본문은 문자열이어야 합니다.")
    text = text.strip()
    if not text:
        raise ProtocolError("빈 메시지는 보낼 수 없습니다.")
    if len(text) > MAX_MESSAGE_LENGTH:
        raise ProtocolError(f"메시지는 {MAX_MESSAGE_LENGTH:,}자 이하로 입력해야 합니다.")
    if "\x00" in text:
        raise ProtocolError("메시지에 허용되지 않는 문자가 있습니다.")
    return text

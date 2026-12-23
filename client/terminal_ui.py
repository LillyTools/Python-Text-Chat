"""Terminal rendering for chat events."""
from __future__ import annotations

from datetime import datetime
from typing import Any


def print_packet(packet: dict[str, Any]) -> None:
    packet_type = packet.get("type")
    if packet_type == "chat":
        timestamp = packet.get("timestamp", "")
        try:
            parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
            shown_time = parsed.astimezone().strftime("%H:%M:%S")
        except ValueError:
            shown_time = "--:--:--"
        marker = " [이전 기록]" if packet.get("historical") else ""
        print(f"[{shown_time}] [{packet.get('display_id', 'unknown')}]{marker} {packet.get('text', '')}", flush=True)
    elif packet_type == "system":
        event = packet.get("event")
        if event == "join":
            print(f"[시스템] {packet.get('display_id')} 접속", flush=True)
        elif event == "leave":
            print(f"[시스템] {packet.get('display_id')} 퇴장", flush=True)
    elif packet_type == "users":
        users = packet.get("items", [])
        if isinstance(users, list):
            ids = [str(item.get("display_id", "?")) for item in users if isinstance(item, dict)]
            print(f"[접속자 {len(ids)}명] " + (", ".join(ids) if ids else "없음"), flush=True)
    elif packet_type == "error":
        print(f"[오류] {packet.get('message', '알 수 없는 오류')}", flush=True)

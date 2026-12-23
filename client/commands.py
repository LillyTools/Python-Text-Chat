"""Local slash command parsing."""
from __future__ import annotations

HELP_TEXT = """사용 가능한 명령:
  /help  명령 목록 표시
  /who   현재 접속자 목록 표시
  /id    내 전체 식별값 표시
  /quit  채팅 종료
그 외의 입력은 채팅 메시지로 전송됩니다."""


def parse_command(text: str) -> tuple[str, str] | None:
    if not text.startswith("/"):
        return None
    command, _, argument = text.partition(" ")
    return command.lower(), argument.strip()

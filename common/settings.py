"""Project-relative configuration and defaults."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"

SERVER_DEFAULTS: dict[str, Any] = {
    "host": "0.0.0.0",
    "port": 8765,
    "database": "data/chat.db",
    "max_clients": 100,
    "max_message_length": 4000,
    "history_limit": 50,
    "max_messages_per_minute": 60,
    "tls_enabled": False,
    "tls_cert": "certs/server.crt",
    "tls_key": "certs/server.key",
}
CLIENT_DEFAULTS: dict[str, Any] = {
    "host": "127.0.0.1",
    "port": 8765,
    "tls_enabled": False,
    "ca_file": "",
    "reconnect_delay_seconds": 3,
}


def load_json_config(path: Path, defaults: dict[str, Any]) -> dict[str, Any]:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        save_json_config(path, defaults)
        return defaults.copy()
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"설정 파일을 읽을 수 없습니다: {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ValueError(f"설정 파일의 최상위 값은 JSON 객체여야 합니다: {path}")
    return {**defaults, **loaded}


def save_json_config(path: Path, values: dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(values, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    temporary.replace(path)


def resolve_project_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def validate_common_connection_settings(
    config: dict[str, Any], *, allow_ephemeral_port: bool = False
) -> None:
    host = config.get("host")
    port = config.get("port")
    if not isinstance(host, str) or not host.strip():
        raise ValueError("설정의 host 값이 올바르지 않습니다.")
    minimum_port = 0 if allow_ephemeral_port else 1
    if isinstance(port, bool) or not isinstance(port, int) or not minimum_port <= port <= 65535:
        raise ValueError(f"설정의 port는 {minimum_port}~65535 사이의 정수여야 합니다.")

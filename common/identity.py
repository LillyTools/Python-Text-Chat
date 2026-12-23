"""Anonymous client identity helpers."""
from __future__ import annotations

import hashlib
import re
import secrets
from pathlib import Path

IDENTITY_PATTERN = re.compile(r"^[0-9a-f]{64}$")
INSTANCE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
DEFAULT_IDENTITY_PATH = Path(__file__).resolve().parents[1] / "client" / "client_id.txt"


def is_valid_client_id(value: str) -> bool:
    return bool(IDENTITY_PATTERN.fullmatch(value))


def generate_client_id() -> str:
    return hashlib.sha256(secrets.token_bytes(32)).hexdigest()


def identity_path_for_instance(
    instance_name: str | None, client_root: Path | None = None
) -> Path:
    """Return the ID file path for the default client or a named local instance."""
    if not instance_name:
        return DEFAULT_IDENTITY_PATH
    if not INSTANCE_PATTERN.fullmatch(instance_name):
        raise ValueError("인스턴스 이름은 영문자, 숫자, 밑줄, 하이픈으로 된 1~32자여야 합니다.")
    root = Path(client_root) if client_root is not None else DEFAULT_IDENTITY_PATH.parent
    return root / "instances" / instance_name / "client_id.txt"


def load_or_create_client_id(path: Path = DEFAULT_IDENTITY_PATH) -> str:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        value = path.read_text(encoding="utf-8").strip().lower()
        if is_valid_client_id(value):
            return value
        raise ValueError(
            f"클라이언트 식별값 파일이 올바르지 않습니다: {path}\n"
            "파일을 백업한 뒤 삭제하고 다시 실행하면 새 식별값을 만들 수 있습니다."
        )
    value = generate_client_id()
    path.write_text(value + "\n", encoding="utf-8", newline="\n")
    return value


def display_id(client_id: str) -> str:
    if not is_valid_client_id(client_id):
        raise ValueError("잘못된 클라이언트 식별값입니다.")
    return client_id[:12]

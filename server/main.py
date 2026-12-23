"""Start the chat server."""
from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.settings import CONFIG_DIR, SERVER_DEFAULTS, load_json_config
from server.connection import ChatServer


def configure_logging() -> None:
    log_path = PROJECT_ROOT / "logs" / "server.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_path, encoding="utf-8")],
    )


async def run() -> None:
    config = load_json_config(CONFIG_DIR / "server.json", SERVER_DEFAULTS)
    server = ChatServer(config)
    try:
        await server.start()
        print("Python-Text-Chat 서버 실행 중입니다. 종료하려면 Ctrl+C를 누르세요.")
        assert server.server is not None
        async with server.server:
            await server.server.serve_forever()
    finally:
        await server.close()


def main() -> int:
    configure_logging()
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\n서버를 종료합니다.")
    except (OSError, ValueError, RuntimeError) as exc:
        logging.getLogger("python_text_chat.server").exception("서버 시작 실패: %s", exc)
        print(f"서버 시작 실패: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

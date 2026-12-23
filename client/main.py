"""Start the terminal chat client."""
from __future__ import annotations

import argparse
import asyncio
import logging
import re
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from client.commands import HELP_TEXT, parse_command
from client.connection import ChatClientConnection
from client.terminal_ui import print_packet
from common.identity import identity_path_for_instance, load_or_create_client_id
from common.protocol import MAX_MESSAGE_LENGTH, ProtocolError, validate_chat_text
from common.settings import (
    CLIENT_DEFAULTS, CONFIG_DIR, load_json_config, save_json_config,
    validate_common_connection_settings,
)

INSTANCE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


async def input_loop(
    outgoing: asyncio.Queue[dict[str, Any] | None], client_id: str, stopped: asyncio.Event
) -> None:
    while not stopped.is_set():
        try:
            text = await asyncio.to_thread(input, "> ")
        except (EOFError, KeyboardInterrupt):
            await outgoing.put(None)
            stopped.set()
            return
        text = text.strip()
        if not text:
            continue
        parsed = parse_command(text)
        if parsed is not None:
            command, _argument = parsed
            if command == "/help":
                print(HELP_TEXT, flush=True)
            elif command == "/id":
                print(f"내 식별값: {client_id}", flush=True)
            elif command == "/who":
                await outgoing.put({"type": "command", "name": "who"})
            elif command == "/quit":
                await outgoing.put(None)
                stopped.set()
                return
            else:
                print("알 수 없는 명령입니다. /help를 입력하세요.", flush=True)
            continue
        try:
            text = validate_chat_text(text)
        except ProtocolError as exc:
            print(f"[오류] {exc}", flush=True)
            continue
        if len(text) > MAX_MESSAGE_LENGTH:
            print(f"[오류] 메시지는 {MAX_MESSAGE_LENGTH:,}자 이하로 입력해야 합니다.", flush=True)
            continue
        await outgoing.put({"type": "chat", "text": text})


async def sender_loop(
    connection: ChatClientConnection,
    outgoing: asyncio.Queue[dict[str, Any] | None],
    stopped: asyncio.Event,
) -> None:
    while not stopped.is_set():
        packet = await outgoing.get()
        if packet is None:
            stopped.set()
            return
        await connection.send(packet)


async def receiver_loop(connection: ChatClientConnection, stopped: asyncio.Event) -> None:
    while not stopped.is_set():
        print_packet(await connection.receive())


async def heartbeat_loop(connection: ChatClientConnection, stopped: asyncio.Event) -> None:
    while not stopped.is_set():
        await asyncio.sleep(30)
        if not stopped.is_set():
            await connection.send({"type": "ping"})


async def run_session(
    config: dict[str, Any], client_id: str,
    outgoing: asyncio.Queue[dict[str, Any] | None], stopped: asyncio.Event,
) -> None:
    connection = ChatClientConnection(config, client_id)
    try:
        welcome = await connection.connect()
        print(f"[서버] 연결되었습니다. 내 ID: {welcome.get('display_id')}", flush=True)
        tasks = {
            asyncio.create_task(sender_loop(connection, outgoing, stopped)),
            asyncio.create_task(receiver_loop(connection, stopped)),
            asyncio.create_task(heartbeat_loop(connection, stopped)),
        }
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for task in done:
            if task.cancelled():
                continue
            exception = task.exception()
            if exception is not None:
                raise exception
    finally:
        await connection.close()


async def network_loop(
    config: dict[str, Any], client_id: str,
    outgoing: asyncio.Queue[dict[str, Any] | None], stopped: asyncio.Event,
) -> None:
    delay = max(1, min(30, int(config.get("reconnect_delay_seconds", 3))))
    first_attempt = True
    while not stopped.is_set():
        try:
            if not first_attempt:
                print(f"[서버] {delay}초 후 재접속합니다. 종료는 /quit", flush=True)
                try:
                    await asyncio.wait_for(stopped.wait(), timeout=delay)
                    break
                except TimeoutError:
                    pass
            first_attempt = False
            await run_session(config, client_id, outgoing, stopped)
            if not stopped.is_set():
                print("[서버] 연결이 종료되었습니다.", flush=True)
        except (OSError, ConnectionError, TimeoutError, ProtocolError, ValueError) as exc:
            if not stopped.is_set():
                print(f"[서버] 연결 실패: {exc}", flush=True)
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.getLogger("python_text_chat.client").exception("클라이언트 네트워크 오류")
            if not stopped.is_set():
                print("[서버] 예기치 않은 연결 오류가 발생했습니다.", flush=True)


def _load_client_config() -> dict[str, Any]:
    path = CONFIG_DIR / "client.json"
    first_run = not path.exists()
    config = load_json_config(path, CLIENT_DEFAULTS)
    if first_run:
        print("최초 실행입니다. 접속할 서버 정보를 입력하세요.")
        host = input(f"서버 주소 [{config['host']}]: ").strip()
        if host:
            config["host"] = host
        port_text = input(f"서버 포트 [{config['port']}]: ").strip()
        if port_text:
            try:
                config["port"] = int(port_text)
            except ValueError as exc:
                raise ValueError("포트는 숫자로 입력해야 합니다.") from exc
        validate_common_connection_settings(config)
        save_json_config(path, config)
    validate_common_connection_settings(config)
    return config


def configure_logging(instance_name: str | None = None) -> None:
    log_name = f"client_{instance_name}.log" if instance_name else "client.log"
    log_path = PROJECT_ROOT / "logs" / log_name
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(log_path, encoding="utf-8")],
    )


async def run(instance_name: str | None = None) -> None:
    identity_path = identity_path_for_instance(instance_name)
    client_id = load_or_create_client_id(identity_path)
    config = _load_client_config()
    outgoing: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=100)
    stopped = asyncio.Event()
    instance_label = f" | 인스턴스: {instance_name}" if instance_name else ""
    print(f"Python-Text-Chat{instance_label} | 내 식별값: {client_id[:12]}", flush=True)
    print("/help 명령으로 사용법을 확인할 수 있습니다.", flush=True)
    input_task = asyncio.create_task(input_loop(outgoing, client_id, stopped))
    network_task = asyncio.create_task(network_loop(config, client_id, outgoing, stopped))
    try:
        await stopped.wait()
    finally:
        network_task.cancel()
        input_task.cancel()
        await asyncio.gather(network_task, input_task, return_exceptions=True)


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Python-Text-Chat 클라이언트")
    parser.add_argument(
        "--instance",
        metavar="NAME",
        help="별도 클라이언트 인스턴스 이름 (예: local_1). 고유 ID 파일을 분리합니다.",
    )
    args = parser.parse_args(argv)
    if args.instance and not INSTANCE_PATTERN.fullmatch(args.instance):
        parser.error("--instance는 영문자, 숫자, 밑줄, 하이픈으로 된 1~32자여야 합니다.")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_arguments(argv)
    configure_logging(args.instance)
    try:
        asyncio.run(run(args.instance))
    except KeyboardInterrupt:
        print("\n클라이언트를 종료합니다.")
    except (OSError, ValueError) as exc:
        print(f"클라이언트 시작 실패: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

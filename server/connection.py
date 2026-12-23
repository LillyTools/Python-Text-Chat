"""TCP chat server."""
from __future__ import annotations

import asyncio
import logging
import ssl
import time
from collections import deque
from typing import Any

from common.identity import display_id, is_valid_client_id
from common.protocol import MAX_FRAME_BYTES, ProtocolError, decode_packet, validate_chat_text
from common.settings import resolve_project_path, validate_common_connection_settings
from server.chat_manager import ChatManager, ClientConnection
from server.storage import ChatStorage

LOGGER = logging.getLogger("python_text_chat.server")


class ChatServer:
    def __init__(self, config: dict[str, Any]) -> None:
        validate_common_connection_settings(config, allow_ephemeral_port=True)
        self.config = config
        self.manager = ChatManager(int(config.get("max_clients", 100)))
        self.storage = ChatStorage(resolve_project_path(config.get("database", "data/chat.db")))
        self.server: asyncio.Server | None = None
        self._closing = False

    def _create_ssl_context(self) -> ssl.SSLContext | None:
        if not self.config.get("tls_enabled", False):
            return None
        cert_path = resolve_project_path(self.config.get("tls_cert", "certs/server.crt"))
        key_path = resolve_project_path(self.config.get("tls_key", "certs/server.key"))
        if not cert_path.is_file() or not key_path.is_file():
            raise FileNotFoundError(
                f"TLS 인증서 또는 개인 키를 찾을 수 없습니다: {cert_path}, {key_path}"
            )
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(certfile=cert_path, keyfile=key_path)
        return context

    async def start(self) -> None:
        if self.server is not None:
            raise RuntimeError("서버가 이미 시작되었습니다.")
        self.server = await asyncio.start_server(
            self._handle_client, host=self.config["host"], port=self.config["port"],
            ssl=self._create_ssl_context(), limit=MAX_FRAME_BYTES + 1,
        )
        addresses = ", ".join(str(sock.getsockname()) for sock in (self.server.sockets or []))
        LOGGER.info("채팅 서버 시작: %s (TLS=%s)", addresses, bool(self.config.get("tls_enabled", False)))

    async def close(self) -> None:
        self._closing = True
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()
            self.server = None
        async with self.manager._lock:
            clients = tuple(self.manager.clients.values())
        for client in clients:
            client.writer.close()
        if clients:
            await asyncio.gather(
                *(client.writer.wait_closed() for client in clients), return_exceptions=True
            )
        self.storage.close()
        LOGGER.info("채팅 서버 종료")

    async def _read_packet(self, reader: asyncio.StreamReader) -> dict[str, Any] | None:
        try:
            line = await reader.readline()
        except (ValueError, asyncio.LimitOverrunError) as exc:
            raise ProtocolError("수신 프레임이 허용 크기를 초과했습니다.") from exc
        if not line:
            return None
        return decode_packet(line)

    async def _send_error(self, writer: asyncio.StreamWriter, code: str, message: str) -> None:
        from common.protocol import encode_packet
        writer.write(encode_packet({"type": "error", "code": code, "message": message}))
        await writer.drain()

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        connection: ClientConnection | None = None
        registered = False
        peer = writer.get_extra_info("peername")
        try:
            try:
                hello = await asyncio.wait_for(self._read_packet(reader), timeout=10)
            except TimeoutError:
                await self._send_error(writer, "hello_timeout", "연결 초기화 시간이 초과되었습니다.")
                return
            if hello is None or hello.get("type") != "hello":
                await self._send_error(writer, "hello_required", "첫 메시지는 hello여야 합니다.")
                return
            client_id = hello.get("client_id")
            if not isinstance(client_id, str) or not is_valid_client_id(client_id):
                await self._send_error(writer, "invalid_id", "클라이언트 식별값 형식이 올바르지 않습니다.")
                return

            connection = ClientConnection(client_id, writer)
            registered, reason = await self.manager.register(connection)
            if not registered:
                if reason == "duplicate_id":
                    await self._send_error(writer, reason, "같은 식별값으로 이미 접속한 클라이언트가 있습니다.")
                else:
                    await self._send_error(writer, reason, "서버 접속 인원이 가득 찼습니다.")
                return

            await connection.send({
                "type": "welcome", "client_id": client_id, "display_id": display_id(client_id)
            })
            await connection.send({"type": "users", "items": await self.manager.snapshot()})
            for message in self.storage.recent_messages(int(self.config.get("history_limit", 50))):
                await connection.send(message)
            await self.manager.broadcast({
                "type": "system", "event": "join", "display_id": display_id(client_id)
            })
            await self.manager.broadcast({"type": "users", "items": await self.manager.snapshot()})
            LOGGER.info("클라이언트 접속: %s (%s)", display_id(client_id), peer)

            message_times: deque[float] = deque()
            rate_limit = max(1, int(self.config.get("max_messages_per_minute", 60)))
            max_length = min(4_000, max(1, int(self.config.get("max_message_length", 4_000))))
            while not self._closing:
                packet = await self._read_packet(reader)
                if packet is None:
                    break
                packet_type = packet.get("type")
                if packet_type == "chat":
                    text = validate_chat_text(packet.get("text"))
                    if len(text) > max_length:
                        await connection.send({
                            "type": "error", "code": "message_too_long",
                            "message": f"메시지는 {max_length:,}자 이하로 입력해야 합니다.",
                        })
                        continue
                    now = time.monotonic()
                    while message_times and now - message_times[0] >= 60:
                        message_times.popleft()
                    if len(message_times) >= rate_limit:
                        await connection.send({
                            "type": "error", "code": "rate_limited",
                            "message": "메시지 전송 빈도 제한에 도달했습니다.",
                        })
                        continue
                    message_times.append(now)
                    await self.manager.broadcast(
                        self.storage.add_message(client_id, display_id(client_id), text)
                    )
                elif packet_type == "command" and packet.get("name") == "who":
                    await connection.send({"type": "users", "items": await self.manager.snapshot()})
                elif packet_type == "ping":
                    await connection.send({"type": "pong"})
                else:
                    await connection.send({
                        "type": "error", "code": "unknown_message",
                        "message": "지원하지 않는 메시지 형식입니다.",
                    })
        except (ConnectionError, asyncio.IncompleteReadError, BrokenPipeError):
            pass
        except ProtocolError as exc:
            LOGGER.warning("프로토콜 오류 (%s): %s", peer, exc)
            if not writer.is_closing():
                try:
                    await self._send_error(writer, "protocol_error", str(exc))
                except (ConnectionError, OSError):
                    pass
        except (OSError, ssl.SSLError) as exc:
            LOGGER.warning("연결 오류 (%s): %s", peer, exc)
        except Exception:
            LOGGER.exception("클라이언트 처리 중 예상하지 못한 오류 (%s)", peer)
        finally:
            if registered and connection is not None:
                if await self.manager.unregister(connection):
                    await self.manager.broadcast({
                        "type": "system", "event": "leave",
                        "display_id": display_id(connection.client_id),
                    })
                    await self.manager.broadcast({"type": "users", "items": await self.manager.snapshot()})
                    LOGGER.info("클라이언트 연결 종료: %s (%s)", display_id(connection.client_id), peer)
            if not writer.is_closing():
                writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass

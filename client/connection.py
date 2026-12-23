"""Client-side TCP connection."""
from __future__ import annotations

import asyncio
import ssl
from typing import Any

from common.protocol import MAX_FRAME_BYTES, ProtocolError, decode_packet, encode_packet
from common.settings import resolve_project_path, validate_common_connection_settings


class ChatClientConnection:
    def __init__(self, config: dict[str, Any], client_id: str) -> None:
        validate_common_connection_settings(config)
        self.config = config
        self.client_id = client_id
        self.reader: asyncio.StreamReader | None = None
        self.writer: asyncio.StreamWriter | None = None
        self._send_lock = asyncio.Lock()

    def _create_ssl_context(self) -> ssl.SSLContext | None:
        if not self.config.get("tls_enabled", False):
            return None
        ca_value = self.config.get("ca_file", "")
        ca_file = resolve_project_path(ca_value) if ca_value else None
        if ca_file is not None and not ca_file.is_file():
            raise FileNotFoundError(f"TLS CA 인증서를 찾을 수 없습니다: {ca_file}")
        context = ssl.create_default_context(
            ssl.Purpose.SERVER_AUTH, cafile=str(ca_file) if ca_file else None
        )
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        return context

    async def connect(self) -> dict[str, Any]:
        ssl_context = self._create_ssl_context()
        self.reader, self.writer = await asyncio.open_connection(
            host=self.config["host"],
            port=self.config["port"],
            ssl=ssl_context,
            server_hostname=self.config["host"] if ssl_context else None,
            limit=MAX_FRAME_BYTES + 1,
        )
        await self.send({"type": "hello", "client_id": self.client_id})
        welcome = await asyncio.wait_for(self.receive(), timeout=10)
        if welcome.get("type") == "error":
            raise ConnectionError(welcome.get("message", "서버가 연결을 거부했습니다."))
        if welcome.get("type") != "welcome":
            raise ProtocolError("서버에서 올바른 welcome 응답을 받지 못했습니다.")
        return welcome

    async def send(self, packet: dict[str, Any]) -> None:
        if self.writer is None or self.writer.is_closing():
            raise ConnectionError("서버에 연결되어 있지 않습니다.")
        data = encode_packet(packet)
        async with self._send_lock:
            self.writer.write(data)
            await self.writer.drain()

    async def receive(self) -> dict[str, Any]:
        if self.reader is None:
            raise ConnectionError("서버에 연결되어 있지 않습니다.")
        line = await self.reader.readline()
        if not line:
            raise ConnectionError("서버 연결이 종료되었습니다.")
        return decode_packet(line)

    async def close(self) -> None:
        if self.writer is not None:
            self.writer.close()
            try:
                await self.writer.wait_closed()
            except (ConnectionError, OSError):
                pass
            self.writer = None
            self.reader = None

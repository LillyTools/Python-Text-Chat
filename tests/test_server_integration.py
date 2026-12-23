from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from typing import Any

from common.protocol import decode_packet, encode_packet
from server.connection import ChatServer


async def read_packet(reader: asyncio.StreamReader) -> dict[str, Any]:
    line = await asyncio.wait_for(reader.readline(), timeout=2)
    if not line:
        raise ConnectionError("서버가 연결을 종료했습니다.")
    return decode_packet(line)


async def connect_client(port: int, client_id: str):
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(encode_packet({"type": "hello", "client_id": client_id}))
    await writer.drain()
    return reader, writer, await read_packet(reader)


class ServerIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        database = Path(self.temporary.name) / "data" / "chat.db"
        self.server = ChatServer({
            "host": "127.0.0.1", "port": 0, "database": str(database),
            "max_clients": 10, "max_message_length": 4000, "history_limit": 10,
            "max_messages_per_minute": 60, "tls_enabled": False,
        })
        await self.server.start()
        assert self.server.server is not None
        self.port = self.server.server.sockets[0].getsockname()[1]
        self.writers: list[asyncio.StreamWriter] = []

    async def asyncTearDown(self) -> None:
        for writer in self.writers:
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
        await asyncio.sleep(0)
        await self.server.close()
        self.temporary.cleanup()

    async def test_multiple_clients_exchange_messages(self) -> None:
        reader_a, writer_a, welcome_a = await connect_client(self.port, "a" * 64)
        self.writers.append(writer_a)
        self.assertEqual(welcome_a["type"], "welcome")
        reader_b, writer_b, welcome_b = await connect_client(self.port, "b" * 64)
        self.writers.append(writer_b)
        self.assertEqual(welcome_b["type"], "welcome")
        initial_users = await read_packet(reader_b)
        self.assertEqual(initial_users["type"], "users")
        self.assertEqual(len(initial_users["items"]), 2)

        writer_a.write(encode_packet({"type": "chat", "text": "통합 테스트 메시지"}))
        await writer_a.drain()
        received = None
        for _ in range(8):
            packet = await read_packet(reader_b)
            if packet.get("type") == "chat" and packet.get("text") == "통합 테스트 메시지":
                received = packet
                break
        self.assertIsNotNone(received)
        self.assertEqual(received["sender_id"], "a" * 64)

    async def test_duplicate_client_identity_is_rejected(self) -> None:
        _reader_a, writer_a, welcome_a = await connect_client(self.port, "c" * 64)
        self.writers.append(writer_a)
        self.assertEqual(welcome_a["type"], "welcome")
        _reader_dup, writer_dup, response = await connect_client(self.port, "c" * 64)
        self.writers.append(writer_dup)
        self.assertEqual(response["type"], "error")
        self.assertEqual(response["code"], "duplicate_id")


if __name__ == "__main__":
    unittest.main()

"""Connected-client registry and message broadcasting."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from common.identity import display_id
from common.protocol import encode_packet


@dataclass(eq=False)
class ClientConnection:
    client_id: str
    writer: asyncio.StreamWriter
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def send(self, packet: dict[str, Any]) -> None:
        data = encode_packet(packet)
        async with self.send_lock:
            self.writer.write(data)
            await self.writer.drain()


class ChatManager:
    def __init__(self, max_clients: int) -> None:
        self.max_clients = max_clients
        self.clients: dict[str, ClientConnection] = {}
        self._lock = asyncio.Lock()

    async def register(self, connection: ClientConnection) -> tuple[bool, str]:
        async with self._lock:
            if connection.client_id in self.clients:
                return False, "duplicate_id"
            if len(self.clients) >= self.max_clients:
                return False, "server_full"
            self.clients[connection.client_id] = connection
            return True, ""

    async def unregister(self, connection: ClientConnection) -> bool:
        async with self._lock:
            if self.clients.get(connection.client_id) is not connection:
                return False
            del self.clients[connection.client_id]
            return True

    async def snapshot(self) -> list[dict[str, str]]:
        async with self._lock:
            return [
                {"client_id": client_id, "display_id": display_id(client_id)}
                for client_id in sorted(self.clients)
            ]

    async def broadcast(self, packet: dict[str, Any]) -> None:
        async with self._lock:
            targets = tuple(self.clients.values())
        if targets:
            await asyncio.gather(
                *(client.send(packet) for client in targets),
                return_exceptions=True,
            )

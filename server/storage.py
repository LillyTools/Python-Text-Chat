"""SQLite-backed chat history."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ChatStorage:
    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id TEXT NOT NULL,
                display_id TEXT NOT NULL,
                text TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )
            """
        )
        self.connection.commit()

    def add_message(self, sender_id: str, display_id: str, text: str) -> dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        cursor = self.connection.execute(
            "INSERT INTO messages (sender_id, display_id, text, timestamp) VALUES (?, ?, ?, ?)",
            (sender_id, display_id, text, timestamp),
        )
        self.connection.commit()
        return {
            "type": "chat", "id": int(cursor.lastrowid), "timestamp": timestamp,
            "sender_id": sender_id, "display_id": display_id, "text": text,
        }

    def recent_messages(self, limit: int) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT id, sender_id, display_id, text, timestamp FROM messages ORDER BY id DESC LIMIT ?",
            (max(0, int(limit)),),
        ).fetchall()
        return [
            {
                "type": "chat", "id": int(row["id"]), "sender_id": row["sender_id"],
                "display_id": row["display_id"], "text": row["text"],
                "timestamp": row["timestamp"], "historical": True,
            }
            for row in reversed(rows)
        ]

    def close(self) -> None:
        self.connection.close()

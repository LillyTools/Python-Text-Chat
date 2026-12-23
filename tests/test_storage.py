from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from server.storage import ChatStorage


class StorageTests(unittest.TestCase):
    def test_messages_are_persisted_and_returned_oldest_first(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database_path = Path(temporary) / "data" / "chat.db"
            storage = ChatStorage(database_path)
            storage.add_message("a" * 64, "aaaaaaaaaaaa", "첫 번째")
            storage.add_message("b" * 64, "bbbbbbbbbbbb", "두 번째")
            storage.close()

            reopened = ChatStorage(database_path)
            history = reopened.recent_messages(10)
            reopened.close()
            self.assertEqual([item["text"] for item in history], ["첫 번째", "두 번째"])
            self.assertTrue(all(item["historical"] for item in history))


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from common.identity import display_id, is_valid_client_id, load_or_create_client_id


class IdentityTests(unittest.TestCase):
    def test_client_id_is_created_and_reused_in_client_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            identity_path = Path(temporary) / "client" / "client_id.txt"
            first = load_or_create_client_id(identity_path)
            second = load_or_create_client_id(identity_path)
            self.assertEqual(first, second)
            self.assertTrue(identity_path.is_file())
            self.assertEqual(len(first), 64)
            self.assertTrue(is_valid_client_id(first))
            self.assertEqual(display_id(first), first[:12])

    def test_invalid_existing_identity_is_not_silently_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            identity_path = Path(temporary) / "client" / "client_id.txt"
            identity_path.parent.mkdir(parents=True)
            identity_path.write_text("not-an-id", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_or_create_client_id(identity_path)

    def test_id_validation_rejects_wrong_format(self) -> None:
        self.assertFalse(is_valid_client_id("A" * 64))
        self.assertFalse(is_valid_client_id("a" * 63))
        self.assertFalse(is_valid_client_id("g" * 64))


if __name__ == "__main__":
    unittest.main()

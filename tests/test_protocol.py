from __future__ import annotations

import unittest

from common.protocol import ProtocolError, decode_packet, encode_packet, validate_chat_text


class ProtocolTests(unittest.TestCase):
    def test_json_lines_round_trip_preserves_korean(self) -> None:
        packet = {"type": "chat", "text": "안녕하세요, 채팅 테스트입니다."}
        self.assertEqual(decode_packet(encode_packet(packet)), packet)

    def test_rejects_non_object_or_invalid_json(self) -> None:
        for packet in (b"[1, 2, 3]\n", b"{bad json}\n", b"\xff\n"):
            with self.subTest(packet=packet), self.assertRaises(ProtocolError):
                decode_packet(packet)

    def test_chat_text_validation(self) -> None:
        self.assertEqual(validate_chat_text("  hello  "), "hello")
        for invalid in ("", "   ", None, 123, "bad\x00text"):
            with self.subTest(invalid=invalid), self.assertRaises(ProtocolError):
                validate_chat_text(invalid)

    def test_rejects_oversized_packet(self) -> None:
        with self.assertRaises(ProtocolError):
            encode_packet({"type": "chat", "text": "x" * 20_000})


if __name__ == "__main__":
    unittest.main()

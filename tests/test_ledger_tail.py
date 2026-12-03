import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from wrapped import parse_native_ledger


class LedgerTailTests(unittest.TestCase):
    def test_partial_append_preserves_committed_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sessions.jsonl"
            path.write_bytes(b'{"state":"gap"}\n{"state":"act')
            recap = parse_native_ledger(path)
            self.assertEqual((recap["gap_count"], recap["unplaced_count"]), (1, 1))

    def test_malformed_committed_record_and_oversize_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sessions.jsonl"
            for payload in (b'invalid\n', b'\xff\n', b'x' * 4097):
                path.write_bytes(payload)
                with self.subTest(payload=payload[:8]), self.assertRaises(ValueError):
                    parse_native_ledger(path)

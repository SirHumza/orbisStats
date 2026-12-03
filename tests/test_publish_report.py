import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from publish_report import publish_report


class PublicationTests(unittest.TestCase):
    def test_source_and_aliases_survive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "history"
            source.write_bytes(b"history")
            alias = root / "alias"
            os.link(source, alias)
            link = root / "link"
            link.symlink_to(source)
            for path in (source, alias, link):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    publish_report(source, path, "report")
                self.assertEqual(source.read_bytes(), b"history")
            with self.assertRaises(ValueError):
                publish_report(root, root / "report", "report")

    def test_optional_input_and_its_hardlink_survive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "history"
            source.touch()
            mapping = root / "names.json"
            mapping.write_text("{}")
            alias = root / "alias"
            os.link(mapping, alias)
            for path in (mapping, alias):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    publish_report(source, path, "report", None, mapping)
                self.assertEqual(path.read_text(), "{}")

    def test_failed_flush_preserves_previous_report(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "history"
            source.touch()
            output = source.with_name("report")
            output.write_text("before")
            with patch("publish_report.os.fsync", side_effect=OSError), self.assertRaises(OSError):
                publish_report(source, output, "after")
            self.assertEqual(output.read_text(), "before")
            self.assertEqual(set(source.parent.iterdir()), {source, output})
            publish_report(source, output, "after")
            self.assertEqual(output.read_text(), "after")
            self.assertEqual(output.stat().st_mode & 0o077, 0)

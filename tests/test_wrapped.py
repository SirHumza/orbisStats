import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "wrapped.py"
sys.path.insert(0, str(ROOT / "tools"))
import wrapped


class WrappedTests(unittest.TestCase):
    def write_json(self, directory, payload):
        path = Path(directory) / "input.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_lifetime_totals_and_html_escape(self):
        payload = {"source": "GoldHEN <import>", "records": [
            {"title": "A <script>alert(1)</script>", "title_id": "CUSA1", "launches": 3, "playtime_seconds": 7200},
            {"title": "Game B", "title_id": "CUSA2", "launches": 4, "playtime_seconds": 3600},
        ]}
        recap = wrapped.build_recap(payload, None)
        page = wrapped.render(recap)
        self.assertEqual(sum(r["seconds"] for r in recap["stats"]), 10800)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script", page)
        self.assertNotIn("https://", page)
        self.assertIn("LIFETIME", page)

    def test_sessions_split_by_year_and_exclude_unknown(self):
        payload = {"source": "Observed sessions", "sessions": [{"title": "Game", "intervals": [
            {"state": "active", "start_utc": "2025-12-31T23:30:00Z", "end_utc": "2026-01-01T00:30:00Z", "active_seconds": 3600},
            {"state": "unknown", "start_utc": "2026-01-01T00:30:00Z", "end_utc": "2026-01-01T01:00:00Z"},
        ]}]}
        recap = wrapped.build_recap(payload, 2026)
        self.assertEqual(recap["stats"][0]["seconds"], 1800)
        self.assertEqual(recap["uncertain_seconds"], 1800)
        self.assertIn("UTC calendar year 2026", recap["coverage"])
        page = wrapped.render(recap)
        self.assertIn("Unknown / excluded interval", page)
        self.assertIn("0h 30m", page)
        self.assertIn("Not recorded", page)

    def test_clock_disagreement_is_unknown(self):
        payload = {"source": "Observed sessions", "sessions": [{"title": "Game", "intervals": [
            {"state": "active", "start_utc": "2026-01-01T00:00:00Z", "end_utc": "2026-01-01T02:00:00Z", "active_seconds": 3600},
        ]}]}
        recap = wrapped.build_recap(payload, 2026)
        self.assertEqual(recap["stats"], [])
        self.assertEqual(recap["uncertain_seconds"], 7200)
        self.assertTrue(any("disagreement" in note for note in recap["notes"]))

    def test_backward_time_is_unplaced_and_overlapping_sessions_rejected(self):
        backward = {"sessions": [{"title": "A", "intervals": [
            {"state": "active", "start_utc": "2026-01-01T02:00:00Z", "end_utc": "2026-01-01T01:00:00Z", "active_seconds": 0},
        ]}]}
        recap = wrapped.build_recap(backward, 2026)
        self.assertEqual(recap["stats"], [])
        self.assertEqual(recap["uncertain_seconds"], 0)
        self.assertTrue(any("without date placement" in note for note in recap["notes"]))
        overlap = {"sessions": [
            {"title": "A", "intervals": [{"state": "active", "start_utc": "2026-01-01T00:00:00Z", "end_utc": "2026-01-01T00:10:00Z", "active_seconds": 600}]},
            {"title": "B", "intervals": [{"state": "active", "start_utc": "2026-01-01T00:05:00Z", "end_utc": "2026-01-01T00:15:00Z", "active_seconds": 600}]},
        ]}
        with self.assertRaisesRegex(ValueError, "overlap"):
            wrapped.build_recap(overlap, 2026)

    def test_snapshot_deltas_and_year_boundary_exclusion(self):
        def record(seconds):
            return [{"title": "Game", "title_id": "CUSA1", "launches": seconds // 60, "playtime_seconds": seconds}]
        payload = {"source": "GoldHEN", "snapshots": [
            {"captured_at": "2025-12-31T23:00:00Z", "records": record(100)},
            {"captured_at": "2026-01-01T01:00:00Z", "records": record(200)},
            {"captured_at": "2026-01-02T01:00:00Z", "records": record(500)},
        ]}
        recap = wrapped.build_recap(payload, 2026)
        self.assertEqual(recap["stats"][0]["seconds"], 300)
        self.assertEqual(recap["stats"][0]["launches"], 5)
        self.assertEqual(recap["uncertain_seconds"], 3600)
        self.assertTrue(any("crosses a year boundary" in note for note in recap["notes"]))

    def test_snapshot_reset_is_excluded(self):
        payload = {"source": "GoldHEN", "snapshots": [
            {"captured_at": "2026-01-01T00:00:00Z", "records": [{"title": "Game", "launches": 5, "playtime_seconds": 500}]},
            {"captured_at": "2026-01-02T00:00:00Z", "records": [{"title": "Game", "launches": 2, "playtime_seconds": 200}]},
        ]}
        recap = wrapped.build_recap(payload, 2026)
        self.assertEqual(recap["stats"], [])
        self.assertEqual(recap["uncertain_seconds"], 86400)

    def test_cli_writes_html_and_rejects_year_for_lifetime_data(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = self.write_json(directory, {"source": "GoldHEN", "records": [
                {"title": "Example", "launches": 2, "playtime_seconds": 5400},
            ]})
            output_path = Path(directory) / "wrapped.html"
            result = subprocess.run([sys.executable, str(CLI), str(input_path), str(output_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            page = output_path.read_text(encoding="utf-8")
            self.assertIn("1h 30m", page)
            self.assertIn("IMPORTED · GOLDHEN", page)
            failed = subprocess.run([sys.executable, str(CLI), str(input_path), str(output_path), "--year", "2026"], capture_output=True, text=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("have no dates", failed.stderr)

    def test_invalid_integer_types_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "launches"):
            wrapped.build_recap({"records": [{"title": "Game", "launches": True, "playtime_seconds": 1}]}, None)

    def test_native_goldhen_ini_raw_units_attribution_and_local_filtering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stats = root / "stats"
            stats.mkdir()
            (stats / "CUSA00001.ini").write_text(
                "[GoldHEN Game Stats]\nTime_Played = 9000\nGame_Starts = 9\n", encoding="utf-8"
            )
            (stats / "CUSA00002.ini").write_text(
                "[GoldHEN Game Stats]\nTime_Played = 4000\nGame_Starts = 3\n", encoding="utf-8"
            )
            (stats / ".ini").write_text(
                "[GoldHEN Game Stats]\nTime_Played = 2\nGame_Starts = 1\n", encoding="utf-8"
            )
            inventory = root / "inventory.txt"
            inventory.write_text(
                "TID base_GB patch_GB title\nCUSA00001 1.0 0.0 Visible Game\nCUSA00002 1.0 0.0 Netflix\n",
                encoding="utf-8",
            )
            payload = wrapped.load_input(stats, inventory=inventory, excluded_title_ids={"cusa00002"})
            recap = wrapped.build_recap(payload, None)
            page = wrapped.render(recap)
            self.assertEqual(len(recap["stats"]), 1)
            self.assertEqual(recap["stats"][0]["raw"], 9000)
            self.assertEqual(recap["time_format"], "raw")
            self.assertIn("Visible Game", page)
            self.assertNotIn("Netflix", page)
            self.assertIn("1 stats file(s) lacked a title ID", page)
            self.assertIn("raw units", page)
            verified = wrapped.build_recap(
                wrapped.load_input(stats, goldhen_time_unit="seconds"), None
            )
            self.assertEqual(verified["time_format"], "seconds")
            self.assertIn("2h 30m", wrapped.render(verified))

    def test_native_jsonl_ledger_converts_only_monotonic_active_intervals(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sessions.jsonl"
            path.write_text(
                '{"state":"active","title_id":"CUSA00001","wall_start":1767225600,"wall_end":1767225660,"mono_delta_us":60000000}\n'
                '{"state":"unknown","title_id":"CUSA00001","wall_start":1767225660,"wall_end":1767225720,"mono_delta_us":60000000}\n'
                '{"state":"gap","wall_at":1767225720}\n',
                encoding="utf-8",
            )
            recap = wrapped.build_recap(wrapped.load_input(path), 2026)
            self.assertEqual(recap["stats"][0]["seconds"], 60)
            self.assertEqual(recap["uncertain_seconds"], 60)
            self.assertTrue(any("discontinuity marker" in note for note in recap["notes"]))

    def test_native_sampler_output_runs_through_wrapped_cli(self):
        ledger = ROOT / "build" / "sampler-ledger.jsonl"
        if not ledger.is_file():
            self.skipTest("make test generates the native sampler ledger fixture")
        recap = wrapped.build_recap(wrapped.load_input(ledger), 2026)
        self.assertEqual(sum(row["seconds"] for row in recap["stats"]), 85)
        self.assertEqual(recap["uncertain_seconds"], 10)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "wrapped.html"
            result = subprocess.run(
                [sys.executable, str(CLI), str(ledger), str(output), "--year", "2026"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            page = output.read_text(encoding="utf-8")
            self.assertIn("0h 01m", page)
            self.assertIn("Unknown / excluded interval", page)
            self.assertIn("0h 00m", page)

    def test_goldhen_directory_rejects_symlinked_ini(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root / "outside.ini"
            outside.write_text("[GoldHEN Game Stats]\nTime_Played=1\nGame_Starts=1\n", encoding="utf-8")
            stats = root / "stats"
            stats.mkdir()
            (stats / "CUSA00001.ini").symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "symlinked"):
                wrapped.parse_goldhen_directory(stats, "raw")


if __name__ == "__main__":
    unittest.main()

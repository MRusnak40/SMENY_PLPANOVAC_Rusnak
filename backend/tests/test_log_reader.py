"""Bounded local log reads, rotation, multiline records and untrusted text."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import log_reader


class LogReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def write(self, name, text):
        path = self.directory / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_missing_directory_is_empty(self):
        result = log_reader.read_log_tail(self.directory / "missing")
        self.assertEqual(result["entries"], [])
        self.assertEqual(result["files"], 0)

    def test_merges_current_and_rotated_workers_in_timestamp_order(self):
        self.write("backend-1.log", "2027-01-01 10:00:02,000 INFO Main: Third\n")
        self.write(
            "backend-1.log.1",
            "2027-01-01 10:00:00,000 ERROR Main: First\nTraceback detail\n",
        )
        self.write("backend-2.log", "2027-01-01 10:00:01,000 INFO Worker: Second\n")
        result = log_reader.read_log_tail(self.directory)
        self.assertEqual(
            [r["file"] for r in result["entries"]],
            ["backend-1.log.1", "backend-2.log", "backend-1.log"],
        )
        self.assertIn("\nTraceback detail", result["entries"][0]["text"])

    def test_unrelated_files_are_not_exposed_and_entry_limit_is_bounded(self):
        self.write("private.env", "DO_NOT_EXPOSE\n")
        self.write("backend-private.log", "DO_NOT_EXPOSE\n")
        self.write("backend-1.log.4", "DO_NOT_EXPOSE\n")
        self.write(
            "backend-1.log",
            "2027-01-01 10:00:00,000 INFO: First\n2027-01-01 10:00:01,000 INFO: Last\n",
        )
        result = log_reader.read_log_tail(self.directory, 1)
        self.assertEqual(len(result["entries"]), 1)
        self.assertTrue(result["truncated"])
        self.assertIn("Last", result["entries"][0]["text"])
        self.assertNotIn("DO_NOT_EXPOSE", str(result))

    def test_incomplete_line_waits_for_the_next_poll(self):
        path = self.write(
            "backend-1.log",
            "2027-01-01 10:00:00,000 INFO: First\n2027-01-01 10:00:01,000 INFO: Částečně",
        )
        self.assertEqual(len(log_reader.read_log_tail(self.directory)["entries"]), 1)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(" hotovo\n")
        result = log_reader.read_log_tail(self.directory)
        self.assertEqual(len(result["entries"]), 2)
        self.assertIn("Částečně hotovo", result["entries"][-1]["text"])

    def test_large_file_discards_a_partial_initial_line(self):
        self.write(
            "backend-1.log", "old" * 100 + "\n2027-01-01 10:00:00,000 INFO: Živě\n"
        )
        with patch.object(log_reader, "MAX_READ_BYTES", 60):
            result = log_reader.read_log_tail(self.directory)
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["entries"]), 1)
        self.assertIn("Živě", result["entries"][0]["text"])

    def test_rotated_file_count_and_payload_are_limited(self):
        for i in range(3):
            path = self.write(
                f"backend-{i}.log", f"2027-01-01 10:00:0{i},000 INFO: {'x' * 100}\n"
            )
            os.utime(path, (1000 + i, 1000 + i))
        with (
            patch.object(log_reader, "MAX_FILES", 2),
            patch.object(log_reader, "MAX_RESPONSE_CHARS", 160),
        ):
            result = log_reader.read_log_tail(self.directory)
        self.assertEqual(result["files"], 2)
        self.assertEqual(len(result["entries"]), 1)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["entries"][0]["file"], "backend-2.log")

    def test_unreadable_files_are_reported(self):
        self.write("backend-1.log", "2027-01-01 10:00:00,000 INFO: Test\n")
        with patch.object(log_reader, "_records", side_effect=PermissionError):
            result = log_reader.read_log_tail(self.directory)
        self.assertEqual(result["unavailable"], 1)
        self.assertEqual(result["entries"], [])

    def test_html_is_returned_as_literal_text_and_long_records_are_capped(self):
        self.write(
            "backend-1.log",
            "2027-01-01 10:00:00,000 INFO: <script>alert(1)</script>\n"
            + "x" * 10000
            + "\n",
        )
        record = log_reader.read_log_tail(self.directory)["entries"][0]
        self.assertIn("<script>", record["text"])
        self.assertLessEqual(len(record["text"]), log_reader.MAX_RECORD_CHARS)

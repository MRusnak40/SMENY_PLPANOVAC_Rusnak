"""Bounded local log reads, rotation, multiline records and untrusted text."""
# - Inputs: Artificial values from tests.
# - self: Test instance created by unittest.
# - fixtures: Shared data from fixtures.py.
# - patch: Temporary method or value replacement.
# - Assertions: Actual value, then expected value.

# - Operating system and environment helpers.
import os
# - Python import path helpers.
import sys
# - Automatically cleaned temporary test folders.
import tempfile
# - Python test framework and replacements.
import unittest
# - Filesystem path objects.
from pathlib import Path
# - Python test framework and replacements.
from unittest.mock import patch

# - Make backend modules importable here.
# - Read and validate URL identifier.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# - Limited log file reading helpers.
import log_reader


# === Class: LogReaderTests ===
# Groups tests that Python unittest discovers and runs.
class LogReaderTests(unittest.TestCase):
    # === Method: setUp ===
    # Prepares fresh test data before unittest runs each test method.
    # Input self: Test instance created by unittest.
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        # - Register automatic unittest resource cleanup.
        self.addCleanup(self.temp.cleanup)
        # - Read and validate URL identifier.
        self.directory = Path(self.temp.name)

    # === Method: write ===
    # Writes artificial log text into a file inside the temporary test folder.
    # Input self: Test instance created by unittest.
    # Input name: Log filename supplied by test.
    # Input text: Artificial log text from test.
    def write(self, name, text):
        # - Selected log or temporary file.
        path = self.directory / name
        # - Write text into test file.
        # - encoding='utf-8': Text file character encoding.
        path.write_text(text, encoding="utf-8")
        # - Return the prepared result.
        return path

    # === Method: test_missing_directory_is_empty ===
    # Checks this behavior: missing directory is empty.
    # Input self: Test instance created by unittest.
    def test_missing_directory_is_empty(self):
        # - Operation output for further checks.
        result = log_reader.read_log_tail(self.directory / "missing")
        # - Compare actual and expected values.
        self.assertEqual(result["entries"], [])
        # - Compare actual and expected values.
        self.assertEqual(result["files"], 0)

    # === Method: test_merges_current_and_rotated_workers_in_timestamp_order ===
    # Checks this behavior: merges current and rotated workers in timestamp order.
    # Input self: Test instance created by unittest.
    def test_merges_current_and_rotated_workers_in_timestamp_order(self):
        self.write("backend-1.log", "2027-01-01 10:00:02,000 INFO Main: Third\n")
        self.write(
            "backend-1.log.1",
            "2027-01-01 10:00:00,000 ERROR Main: First\nTraceback detail\n",
        )
        self.write("backend-2.log", "2027-01-01 10:00:01,000 INFO Worker: Second\n")
        # - Operation output for further checks.
        result = log_reader.read_log_tail(self.directory)
        # - Compare actual and expected values.
        self.assertEqual(
            # - Comprehension: Build collection using loop.
            [r["file"] for r in result["entries"]],
            ["backend-1.log.1", "backend-2.log", "backend-1.log"],
        )
        # - Require expected item or text.
        self.assertIn("\nTraceback detail", result["entries"][0]["text"])

    # === Method: test_unrelated_files_are_not_exposed_and_entry_limit_is_bounded ===
    # Checks this behavior: unrelated files are not exposed and entry limit is bounded.
    # Input self: Test instance created by unittest.
    def test_unrelated_files_are_not_exposed_and_entry_limit_is_bounded(self):
        self.write("private.env", "DO_NOT_EXPOSE\n")
        self.write("backend-private.log", "DO_NOT_EXPOSE\n")
        self.write("backend-1.log.4", "DO_NOT_EXPOSE\n")
        self.write(
            "backend-1.log",
            "2027-01-01 10:00:00,000 INFO: First\n2027-01-01 10:00:01,000 INFO: Last\n",
        )
        # - Operation output for further checks.
        result = log_reader.read_log_tail(self.directory, 1)
        # - Compare actual and expected values.
        self.assertEqual(len(result["entries"]), 1)
        # - Require a true condition.
        self.assertTrue(result["truncated"])
        # - Require expected item or text.
        self.assertIn("Last", result["entries"][0]["text"])
        # - Reject unexpected item or text.
        self.assertNotIn("DO_NOT_EXPOSE", str(result))

    # === Method: test_incomplete_line_waits_for_the_next_poll ===
    # Checks this behavior: incomplete line waits for the next poll.
    # Input self: Test instance created by unittest.
    def test_incomplete_line_waits_for_the_next_poll(self):
        # - Selected log or temporary file.
        path = self.write(
            "backend-1.log",
            "2027-01-01 10:00:00,000 INFO: First\n2027-01-01 10:00:01,000 INFO: Částečně",
        )
        # - Compare actual and expected values.
        self.assertEqual(len(log_reader.read_log_tail(self.directory)["entries"]), 1)
        # - Close file automatically after block.
        # - encoding='utf-8': Text file character encoding.
        with path.open("a", encoding="utf-8") as stream:
            stream.write(" hotovo\n")
        # - Operation output for further checks.
        result = log_reader.read_log_tail(self.directory)
        # - Compare actual and expected values.
        self.assertEqual(len(result["entries"]), 2)
        # - Require expected item or text.
        self.assertIn("Částečně hotovo", result["entries"][-1]["text"])

    # === Method: test_large_file_discards_a_partial_initial_line ===
    # Checks this behavior: large file discards a partial initial line.
    # Input self: Test instance created by unittest.
    def test_large_file_discards_a_partial_initial_line(self):
        self.write(
            "backend-1.log", "old" * 100 + "\n2027-01-01 10:00:00,000 INFO: Živě\n"
        )
        # - Temporarily replace selected method behavior.
        with patch.object(log_reader, "MAX_READ_BYTES", 60):
            # - Operation output for further checks.
            result = log_reader.read_log_tail(self.directory)
        # - Require a true condition.
        self.assertTrue(result["truncated"])
        # - Compare actual and expected values.
        self.assertEqual(len(result["entries"]), 1)
        # - Require expected item or text.
        self.assertIn("Živě", result["entries"][0]["text"])

    # === Method: test_rotated_file_count_and_payload_are_limited ===
    # Checks this behavior: rotated file count and payload are limited.
    # Input self: Test instance created by unittest.
    def test_rotated_file_count_and_payload_are_limited(self):
        # - Process each item or condition.
        for i in range(3):
            # - Selected log or temporary file.
            path = self.write(
                f"backend-{i}.log", f"2027-01-01 10:00:0{i},000 INFO: {'x' * 100}\n"
            )
            os.utime(path, (1000 + i, 1000 + i))
        # - Temporarily replace selected method behavior.
        with (
            patch.object(log_reader, "MAX_FILES", 2),
            patch.object(log_reader, "MAX_RESPONSE_CHARS", 160),
        ):
            # - Operation output for further checks.
            result = log_reader.read_log_tail(self.directory)
        # - Compare actual and expected values.
        self.assertEqual(result["files"], 2)
        # - Compare actual and expected values.
        self.assertEqual(len(result["entries"]), 1)
        # - Require a true condition.
        self.assertTrue(result["truncated"])
        # - Compare actual and expected values.
        self.assertEqual(result["entries"][0]["file"], "backend-2.log")

    # === Method: test_unreadable_files_are_reported ===
    # Checks this behavior: unreadable files are reported.
    # Input self: Test instance created by unittest.
    def test_unreadable_files_are_reported(self):
        self.write("backend-1.log", "2027-01-01 10:00:00,000 INFO: Test\n")
        # - Temporarily replace selected method behavior.
        # - side_effect: Replacement behavior for this test.
        with patch.object(log_reader, "_records", side_effect=PermissionError):
            # - Operation output for further checks.
            result = log_reader.read_log_tail(self.directory)
        # - Compare actual and expected values.
        self.assertEqual(result["unavailable"], 1)
        # - Compare actual and expected values.
        self.assertEqual(result["entries"], [])

    # === Method: test_html_is_returned_as_literal_text_and_long_records_are_capped ===
    # Checks this behavior: HTML is returned as literal text and long records are capped.
    # Input self: Test instance created by unittest.
    def test_html_is_returned_as_literal_text_and_long_records_are_capped(self):
        self.write(
            "backend-1.log",
            "2027-01-01 10:00:00,000 INFO: <script>alert(1)</script>\n"
            + "x" * 10000
            + "\n",
        )
        # - Selected database record.
        record = log_reader.read_log_tail(self.directory)["entries"][0]
        # - Require expected item or text.
        self.assertIn("<script>", record["text"])
        # - Check the expected test outcome.
        self.assertLessEqual(len(record["text"]), log_reader.MAX_RECORD_CHARS)

"""Tests for per-run CLI logging."""

import re
import tempfile
import unittest
from pathlib import Path

import cli


class CliLogTests(unittest.TestCase):
    def tearDown(self) -> None:
        cli.close_log()

    def test_each_start_uses_next_run_number_and_plain_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "log"
            first = cli.start_log(folder)
            self.assertEqual(first, folder / "run_001.log")
            cli.banner()
            cli.status("Model", True, "rules only")
            cli.event("PINCH1  >  TOGGLE NO DEVICE SET")
            cli.close_log()

            text = first.read_text(encoding="utf-8")
            self.assertIn("G E S T U R E G R I D", text)
            self.assertIn("Model", text)
            self.assertRegex(
                text,
                re.compile(
                    r"(?m)^\d{2}:\d{2}:\d{2}  ▸ PINCH1  >  TOGGLE NO DEVICE SET$"
                ),
            )
            self.assertNotIn("\x1b[", text)

            second = cli.start_log(folder)
            self.assertEqual(second, folder / "run_002.log")
            cli.close_log()

    def test_skips_existing_run_numbers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "run_001.log").write_text("old\n", encoding="utf-8")
            (folder / "run_004.log").write_text("old\n", encoding="utf-8")
            self.assertEqual(cli.start_log(folder), folder / "run_005.log")
            self.assertTrue((folder / "run_005.log").exists())


if __name__ == "__main__":
    unittest.main()

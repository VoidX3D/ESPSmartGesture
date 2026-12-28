"""Tests for clean CLI errors and quiet native-library output."""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cli


class CliErrorOutputTests(unittest.TestCase):
    def tearDown(self) -> None:
        cli.close_log()

    def test_error_prints_message_hint_and_writes_plain_log(self) -> None:
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            log = cli.start_log(Path(tmp) / "log")
            with contextlib.redirect_stderr(stderr):
                cli.error("Cannot open camera 0.", "Try --camera 1.")
            cli.close_log()
            text = log.read_text(encoding="utf-8")
        output = stderr.getvalue()
        self.assertIn("Cannot open camera 0.", output)
        self.assertIn("Try --camera 1.", output)
        self.assertNotIn("Traceback", output)
        self.assertIn("Cannot open camera 0.", text)
        self.assertIn("Try --camera 1.", text)
        self.assertNotIn("\x1b[", text)

    def test_cli_error_exception_holds_message_hint_and_code(self) -> None:
        error = cli.CliError("Bad config.", "Fix config.json.", 3)
        self.assertEqual(str(error), "Bad config.")
        self.assertEqual(error.hint, "Fix config.json.")
        self.assertEqual(error.code, 3)

    def test_argparse_errors_stop_cleanly_with_help_hint(self) -> None:
        stderr = io.StringIO()
        parser = cli.CliParser(prog="GestureGrid")
        parser.add_argument("--camera", type=int)
        with contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as caught:
                parser.parse_args(["--camera", "nope"])
        self.assertEqual(caught.exception.code, 2)
        output = stderr.getvalue()
        self.assertIn("invalid int value", output)
        self.assertIn("--help", output)
        self.assertNotIn("Traceback", output)


class NativeQuietTests(unittest.TestCase):
    def tearDown(self) -> None:
        cli.close_log()

    def test_quiet_native_suppresses_fd_level_stderr_until_context_exits(self) -> None:
        code = (
            "import os, cli\n"
            "with cli.quiet_native():\n"
            "    os.write(2, b'inside-noise\\n')\n"
            "os.write(2, b'after-error\\n')\n"
        )
        env = {k: v for k, v in os.environ.items() if k != "GESTUREGRID_DEBUG"}
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(Path(__file__).resolve().parents[1]),
            timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("inside-noise", result.stderr)
        self.assertIn("after-error", result.stderr)

    def test_quiet_native_is_disabled_in_debug_mode(self) -> None:
        code = (
            "import os, cli\n"
            "with cli.quiet_native():\n"
            "    os.write(2, b'debug-noise\\n')\n"
        )
        env = dict(os.environ, GESTUREGRID_DEBUG="1")
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(Path(__file__).resolve().parents[1]),
            timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("debug-noise", result.stderr)


class CleanFailureTests(unittest.TestCase):
    def tearDown(self) -> None:
        cli.close_log()

    def test_bad_app_argument_shows_clean_error_without_library_noise(self) -> None:
        env = {k: v for k, v in os.environ.items() if k != "GESTUREGRID_DEBUG"}
        result = subprocess.run(
            [sys.executable, "main.py", "--bad-option"],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(Path(__file__).resolve().parents[1]),
            timeout=30,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--bad-option", result.stderr)
        self.assertIn("--help", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("INFO:", result.stderr)
        self.assertNotIn("INFO:", result.stdout)

    def test_camera_failure_raises_clean_cli_error(self) -> None:
        from vision import camera

        with mock.patch.object(camera.Camera, "_open", return_value=None):
            with self.assertRaises(cli.CliError) as caught:
                camera.Camera(99)
        error = caught.exception
        self.assertIn("camera 99", error.message.lower())
        self.assertIn("--camera", error.hint)
        self.assertNotIn("Traceback", str(error))

    def test_launcher_setup_rejects_extra_arguments_cleanly(self) -> None:
        import run

        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = run.main(["setup", "extra"])
        self.assertEqual(code, 2)
        output = stderr.getvalue()
        self.assertIn("Unexpected argument for setup: extra", output)
        self.assertIn("Usage: python run.py setup", output)
        self.assertNotIn("Traceback", output)

    def test_missing_model_raises_clean_cli_error(self) -> None:
        from vision import recognizer

        with mock.patch.object(recognizer, "MODEL", Path("/missing/model.task")):
            with self.assertRaises(cli.CliError) as caught:
                recognizer.Recognizer()
        error = caught.exception
        self.assertIn("model", error.message.lower())
        self.assertIn("run.py setup", error.hint)


if __name__ == "__main__":
    unittest.main()

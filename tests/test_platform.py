"""Tests for cross-platform launcher and camera helpers."""

import unittest
from pathlib import Path
from unittest import mock

import cv2

import bootstrap
import run
from vision import camera


class VenvPathTests(unittest.TestCase):
    def test_venv_python_path_on_posix_and_windows(self) -> None:
        root = Path("/project")
        self.assertEqual(
            bootstrap.venv_python(root, windows=False),
            Path("/project/.venv/bin/python"),
        )
        self.assertEqual(
            bootstrap.venv_python(root, windows=True),
            Path("/project/.venv/Scripts/python.exe"),
        )


class LauncherArgTests(unittest.TestCase):
    def test_defaults_connect_to_esp(self) -> None:
        self.assertEqual(
            run.app_args([]),
            ["--esp", "192.168.4.1", "--pin", "2468"],
        )

    def test_positional_pin_is_kept_for_run_sh_compatibility(self) -> None:
        self.assertEqual(
            run.app_args(["1234", "--camera", "1"]),
            ["--esp", "192.168.4.1", "--pin", "1234", "--camera", "1"],
        )

    def test_main_options_get_default_esp_and_pin(self) -> None:
        self.assertEqual(
            run.app_args(["--camera", "1"]),
            ["--esp", "192.168.4.1", "--pin", "2468", "--camera", "1"],
        )

    def test_explicit_esp_is_not_overridden(self) -> None:
        self.assertEqual(
            run.app_args(["--esp", "127.0.0.1:8080", "--camera", "1"]),
            ["--esp", "127.0.0.1:8080", "--camera", "1"],
        )
        self.assertEqual(
            run.app_args(["--esp=127.0.0.1:8080", "--pin=9999"]),
            ["--esp=127.0.0.1:8080", "--pin=9999"],
        )

    def test_explicit_pin_adds_only_missing_esp(self) -> None:
        self.assertEqual(
            run.app_args(["--pin", "1111", "--camera", "1"]),
            ["--esp", "192.168.4.1", "--pin", "1111", "--camera", "1"],
        )


class CameraPlatformTests(unittest.TestCase):
    def test_backend_choice_per_platform(self) -> None:
        self.assertEqual(
            camera.camera_backends("linux"),
            [cv2.CAP_V4L2, cv2.CAP_ANY],
        )
        self.assertEqual(
            camera.camera_backends("darwin")[0],
            getattr(cv2, "CAP_AVFOUNDATION", cv2.CAP_ANY),
        )
        self.assertEqual(
            camera.camera_backends("win32")[0],
            getattr(cv2, "CAP_DSHOW", cv2.CAP_ANY),
        )
        self.assertEqual(camera.camera_backends("win32")[-1], cv2.CAP_ANY)

    def test_camera_indices_linux_uses_video_nodes(self) -> None:
        with mock.patch(
            "vision.camera.glob.glob",
            return_value=["/dev/video0", "/dev/video2", "/dev/video7"],
        ):
            self.assertEqual(camera.camera_indices(0, "linux"), [0, 2, 7])

    def test_camera_indices_fallback_on_windows_and_mac(self) -> None:
        self.assertEqual(camera.camera_indices(0, "win32"), [0, 1, 2, 3])
        self.assertEqual(camera.camera_indices(2, "darwin"), [0, 1, 2, 3])


if __name__ == "__main__":
    unittest.main()

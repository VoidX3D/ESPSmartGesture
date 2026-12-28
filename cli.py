"""Coloured terminal output, clean errors, and per-run logging."""

import argparse
import atexit
import contextlib
import os
import sys
import time
from pathlib import Path


def _enable_windows_ansi():
    """Turn on ANSI colour support in Windows consoles when possible."""
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        ok = False
        for handle_id, stream in ((-11, sys.stdout), (-12, sys.stderr)):
            if stream is None or not stream.isatty():
                continue
            handle = kernel32.GetStdHandle(handle_id)
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                enabled = kernel32.SetConsoleMode(handle, mode.value | 0x0004)
                if handle_id == -11:
                    ok = bool(enabled)
        return ok
    except (AttributeError, OSError):
        return False


for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass

_ANSI = _enable_windows_ansi()
TTY = bool(sys.stdout and sys.stdout.isatty()) and _ANSI
_log = None
_log_path = None
_atexit_registered = False


def paint(code, text):
    return f"\033[{code}m{text}\033[0m" if TTY else text


def debug_enabled():
    """Show native library logs and full tracebacks when this is set."""
    return os.environ.get("GESTUREGRID_DEBUG", "").strip().lower() not in (
        "",
        "0",
        "false",
        "no",
        "off",
    )


class CliError(Exception):
    """An expected error that should be shown as a short message, not a traceback."""

    def __init__(self, message, hint=None, code=1):
        super().__init__(message)
        self.message, self.hint, self.code = message, hint, code


class CliParser(argparse.ArgumentParser):
    """ArgumentParser that reports mistakes in the same clean style as other errors."""

    def error(self, message):
        error(message, "Re-run with --help to see the available options.")
        raise SystemExit(2)


@contextlib.contextmanager
def quiet_native():
    """Silence C/C++ library noise on stderr, but keep Python exceptions and debug mode."""
    if debug_enabled():
        yield
        return
    try:
        fd = sys.stderr.fileno()
        saved = os.dup(fd)
        sys.stderr.flush()
    except (AttributeError, OSError, ValueError):
        yield
        return
    try:
        sink = os.open(os.devnull, os.O_WRONLY)
        os.dup2(sink, fd)
        try:
            yield
        finally:
            try:
                sys.stderr.flush()
            except (AttributeError, OSError, ValueError):
                pass
            os.dup2(saved, fd)
            os.close(sink)
    finally:
        os.close(saved)


def error(message, hint=None):
    """Print a clean error message to stderr and write a plain copy to the run log."""
    try:
        sys.stdout.flush()
    except (AttributeError, OSError, ValueError):
        pass
    print(f"  {paint('31;1', '✖')}  {paint('1', str(message))}", file=sys.stderr)
    lines = [str(message)]
    if hint:
        for line in str(hint).splitlines():
            print(f"     {paint('90', line)}", file=sys.stderr)
            lines.append(line)
    _write(f"  ✖ {lines[0]}")
    for line in lines[1:]:
        _write(f"    {line}")


def start_log(folder):
    """Open the next numbered run log in folder and return its path."""
    global _log, _log_path, _atexit_registered
    close_log()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    numbers = []
    for path in folder.glob("run_*.log"):
        suffix = path.stem[4:]
        if suffix.isdigit():
            numbers.append(int(suffix))
    number = max(numbers, default=0) + 1
    _log_path = folder / f"run_{number:03d}.log"
    _log = _log_path.open("a", encoding="utf-8")
    if not _atexit_registered:
        atexit.register(close_log)
        _atexit_registered = True
    return _log_path


def close_log():
    global _log
    if _log is not None:
        _log.close()
        _log = None


def _write(line):
    if _log is not None:
        _log.write(line + "\n")
        _log.flush()


def banner():
    print(paint("38;5;121;1", "\n  ◆ G E S T U R E G R I D"), flush=True)
    print(paint("90", "  " + "─" * 44), flush=True)
    _write("  ◆ G E S T U R E G R I D")
    _write("  " + "─" * 44)


def status(name, ok, detail):
    print(
        f"  {paint('32' if ok else '33', '✔' if ok else '!')} {name:<8} {paint('90', detail)}",
        flush=True,
    )
    _write(f"  {'✔' if ok else '!'} {name:<8} {detail}")


def event(text):
    stamp = time.strftime("%H:%M:%S")
    print(
        f"  {paint('90', stamp)}  {paint('38;5;215', '▸')} {text}",
        flush=True,
    )
    _write(f"{stamp}  ▸ {text}")

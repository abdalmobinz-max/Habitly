"""Entry point for the native PySide6 Habitly Pro Desktop Application."""

from __future__ import annotations

import argparse
import ctypes
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication

from habitly_desktop import APP_ID, APP_TITLE, APP_VERSION, MUTEX_NAME, SHOW_EVENT_NAME
from habitly_desktop.main_window import HabitlyMainWindow
from habitly_desktop.theme import apply_light_palette

_ROOT_DIR = Path(__file__).resolve().parent.parent
_RPC_ASSETS_DIR = _ROOT_DIR / "RPC Assets"
if _RPC_ASSETS_DIR.is_dir() and str(_RPC_ASSETS_DIR) not in sys.path:
    sys.path.insert(0, str(_RPC_ASSETS_DIR))

from smartrpc.logging_setup import configure_console_encoding, setup_logging


class _SingleInstanceMutex:
    def __init__(self) -> None:
        self._handle = None

    def acquire(self) -> bool:
        try:
            import win32api
            import win32event
            import winerror

            self._handle = win32event.CreateMutex(None, False, MUTEX_NAME)
            return win32api.GetLastError() != winerror.ERROR_ALREADY_EXISTS
        except Exception:
            return True

    def release(self) -> None:
        if self._handle is not None:
            try:
                import win32api

                win32api.CloseHandle(self._handle)
            except Exception:
                pass
            self._handle = None

    @staticmethod
    def signal_existing() -> None:
        try:
            import win32api
            import win32event

            evt = win32event.OpenEvent(win32event.EVENT_MODIFY_STATE, False, SHOW_EVENT_NAME)
            win32event.SetEvent(evt)
            win32api.CloseHandle(evt)
        except Exception:
            pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=f"{APP_TITLE} v{APP_VERSION} Native Desktop App")
    parser.add_argument("--version", action="version", version=f"{APP_TITLE} {APP_VERSION}")
    parser.add_argument("--minimized", action="store_true", help="Start minimized to system tray")
    parser.add_argument("--dry-run", action="store_true", help="Detect activity without connecting to Discord")
    parser.add_argument("--allow-multiple", action="store_true", help="Allow multiple instances")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configure_console_encoding()
    args = parse_args(argv)
    setup_logging("INFO")

    mutex = None
    if not args.allow_multiple and not args.dry_run:
        mutex = _SingleInstanceMutex()
        if not mutex.acquire():
            _SingleInstanceMutex.signal_existing()
            return 0

    try:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass

        app = QApplication(sys.argv)
        apply_light_palette(app)
        app.setApplicationName(APP_TITLE)
        app.setApplicationVersion(APP_VERSION)
        app.setQuitOnLastWindowClosed(False)

        win = HabitlyMainWindow(dry_run=args.dry_run, start_minimized=args.minimized)
        if not args.minimized:
            win.show()
        return app.exec()
    finally:
        if mutex:
            mutex.release()


if __name__ == "__main__":
    raise SystemExit(main())

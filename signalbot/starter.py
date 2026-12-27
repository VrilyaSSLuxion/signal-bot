"""Startet den Bot als eigenen Prozess und nach einem gewünschten Neustart wieder. So wird jedes Mal aller Speicher frei."""
from __future__ import annotations

import subprocess
import sys

import win32api
import win32event
import winerror

from .common import RESTART_CODE, ROOT, STOP_FILE

if __name__ == "__main__":
    mutex = win32event.CreateMutex(None, False, "signalbot_251126_starter")
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        raise SystemExit("Der Bot läuft schon.")
    STOP_FILE.unlink(missing_ok=True)
    code = RESTART_CODE
    while code == RESTART_CODE and not STOP_FILE.exists():
        code = subprocess.call([sys.executable, "-m", "signalbot.main", "--vom-starter"], cwd=ROOT, stdout=sys.stdout,
                               stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    STOP_FILE.unlink(missing_ok=True)
    raise SystemExit(0 if code == RESTART_CODE else code)

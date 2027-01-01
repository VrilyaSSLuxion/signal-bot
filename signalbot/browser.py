"""Streams in normalen Edge-Fenstern öffnen und jedes Fenster einzeln ablesen.

Die Fenster liegen außerhalb des Bildschirms und stehen nicht in der Taskleiste. Edge zeichnet sie trotzdem weiter.
"""
from __future__ import annotations

import ctypes
import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import pywintypes
import win32api
import win32con
import win32event
import win32gui
import win32process
import win32ui

from .chart_reader import ocr_boxes
from .common import ROOT

WATCH = "https://www.youtube.com/watch?v={}"
SIZE = (1900, 1040)
INNER = (1884, 1032)  # Größe des Fensterinhalts, dazu passt VIDEO
HIDDEN_X = -6000  # links neben allen Bildschirmen
VIDEO = (16, 99, 1327, 836)  # links, oben, rechts, unten: Lage des Videos bei dieser Fenstergröße
BIG_SIZE = (2560, 1500)            # einzelnes Fenster für ein scharfes Bild in 1080p
BIG_VIDEO = (16, 99, 1816, 1112)
GEAR = (1190, 808)  # Zahnrad des Players
PROFILE = ROOT / "state" / "edge-profil"
ctypes.windll.user32.SetProcessDPIAware()


def _edge() -> str:
    for base in ("ProgramFiles(x86)", "ProgramFiles"):
        p = Path(os.environ.get(base, "")) / "Microsoft/Edge/Application/msedge.exe"
        if p.exists():
            return str(p)
    raise RuntimeError("Microsoft Edge nicht gefunden")


def _windows() -> set[int]:
    found = set()

    def cb(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetClassName(h) == "Chrome_WidgetWin_1":
            found.add(h)
    win32gui.EnumWindows(cb, None)
    return found


def _own_pids() -> set[int]:
    """Edge-Prozesse, die mit dem Profil des Bots laufen. Der normale Edge des Nutzers gehört nie dazu."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
                          "Where-Object { "
                          f"$_.CommandLine -like '*{PROFILE}*' }} | ForEach-Object ProcessId"],
                         capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW).stdout
    return {int(x) for x in out.split()}


class StreamBrowser:
    def __init__(self):
        self.windows: dict[str, int] = {}
        self.visible = False
        self.last_focus = 0  # Fenster, in dem der Nutzer zuletzt gearbeitet hat
        self.notice_tries: dict[str, int] = {}
        self.is_covered = False  # beim letzten frame() lag ein YouTube-Hinweis über dem Bild
        left = _windows()
        if left and (pids := _own_pids()):  # Fenster eines früheren, hart beendeten Laufs schließen
            for h in left:
                if win32process.GetWindowThreadProcessId(h)[1] in pids:
                    win32gui.PostMessage(h, win32con.WM_CLOSE, 0, 0)
            time.sleep(2)

    def open(self, key: str, video: str) -> None:
        """Nur ein Programm öffnet zur selben Zeit ein Fenster, sonst könnten sie ihre Fenster verwechseln."""
        lock = win32event.CreateMutex(None, False, "signalbot_fenster_oeffnen")
        win32event.WaitForSingleObject(lock, 40_000)
        try:
            self._open(key, video)
        finally:
            win32event.ReleaseMutex(lock)
            lock.Close()

    def _open(self, key: str, video: str) -> None:
        self.close(key)
        self.return_focus()
        before = _windows()
        self.notice_tries[key] = 0
        command = [
            _edge(), f"--app={WATCH.format(video)}", f"--user-data-dir={PROFILE}", "--no-first-run",
            "--mute-audio", "--autoplay-policy=no-user-gesture-required",
            "--disable-features=CalculateNativeWinOcclusion",  # verdeckte Fenster weiter zeichnen
            f"--window-size={SIZE[0]},{SIZE[1]}", f"--window-position={HIDDEN_X},0"]
        subprocess.Popen(command)
        end, again = time.time() + 30, time.time() + 8
        while time.time() < end:
            time.sleep(0.02)
            if time.time() > again:  # Edge war noch beim Beenden und hat den Start verschluckt
                again = end
                subprocess.Popen(command)
            if new := _windows() - before:
                h = new.pop()
                self.windows[key] = h
                self._place(h, len(self.windows) - 1)
                for _ in range(40):  # Edge holt sich die Tastatur manchmal erst kurz danach
                    self.return_focus()
                    time.sleep(0.02)
                return
        raise RuntimeError("Fenster ist nicht erschienen")

    def close(self, key: str) -> None:
        h = self.windows.pop(key, None)
        if h and win32gui.IsWindow(h):
            win32gui.PostMessage(h, win32con.WM_CLOSE, 0, 0)

    @staticmethod
    def _to_back(h: int) -> None:
        win32gui.SetWindowPos(h, win32con.HWND_BOTTOM, 0, 0, 0, 0,
                              win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE)

    def _place(self, h: int, n: int = 0) -> None:
        """Unsichtbar: neben den Bildschirm und aus der Taskleiste. Sichtbar: leicht versetzt auf den Bildschirm."""
        style = win32gui.GetWindowLong(h, win32con.GWL_EXSTYLE)
        if self.visible:
            style = style & ~win32con.WS_EX_TOOLWINDOW
            x, y = 20 + 30 * n, 10 + 12 * n
        else:
            style = (style | win32con.WS_EX_TOOLWINDOW) & ~win32con.WS_EX_APPWINDOW
            x, y = HIDDEN_X, 0
        win32gui.ShowWindow(h, win32con.SW_HIDE)
        win32gui.SetWindowLong(h, win32con.GWL_EXSTYLE, style)
        win32gui.SetWindowPos(h, win32con.HWND_TOP if self.visible else win32con.HWND_BOTTOM, x, y, *SIZE,
                              win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW | win32con.SWP_FRAMECHANGED)

    def return_focus(self) -> None:
        """Hat ein unsichtbares Stream-Fenster die Tastatur, bekommt sie das letzte Fenster des Nutzers zurück."""
        h = win32gui.GetForegroundWindow()
        if h and h not in self.windows.values():
            self.last_focus = h
        elif h and not self.visible:
            target = self.last_focus if win32gui.IsWindow(self.last_focus) else win32gui.FindWindow("Shell_TrayWnd", None)
            me, other = win32api.GetCurrentThreadId(), win32process.GetWindowThreadProcessId(h)[0]
            try:  # Windows erlaubt den Wechsel nur aus der Eingabe-Gruppe des aktiven Fensters
                win32gui.PeekMessage(0, 0, 0, 0)  # legt die Nachrichten-Warteschlange an, ohne die es nicht geht
                win32process.AttachThreadInput(me, other, True)
                try:
                    win32gui.BringWindowToTop(target)
                    win32gui.SetForegroundWindow(target)
                finally:
                    win32process.AttachThreadInput(me, other, False)
            except (win32gui.error, win32process.error):
                pass

    @staticmethod
    def _fit(h: int) -> None:
        """Fenster so groß machen, dass der Inhalt genau INNER ist, egal wie dick der Rahmen ist."""
        x0, y0, x1, y1 = win32gui.GetWindowRect(h)
        _, _, w, hh = win32gui.GetClientRect(h)
        win32gui.SetWindowPos(h, 0, 0, 0, x1 - x0 + INNER[0] - w, y1 - y0 + INNER[1] - hh,
                              win32con.SWP_NOMOVE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)

    def grow(self, key: str) -> None:
        """Fenster größer als der Bildschirm, damit das Video in 1080p Platz hat. Nur unsichtbar neben dem Bildschirm."""
        win32gui.SetWindowPos(self.windows[key], 0, 0, 0, *BIG_SIZE, win32con.SWP_NOMOVE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | 0x0400)

    def shrink(self, key: str) -> None:
        self._fit(self.windows[key])

    def big_frame(self, key: str) -> np.ndarray | None:
        img = self.window_image(key)
        x0, y0, x1, y1 = BIG_VIDEO
        return img[y0:y1, x0:x1].copy() if img is not None and (img.shape[1], img.shape[0]) == BIG_SIZE else None

    def show(self, visible: bool) -> None:
        self.visible = visible
        for n, h in enumerate(self.windows.values()):
            if win32gui.IsWindow(h):
                if win32gui.IsIconic(h):
                    win32gui.ShowWindow(h, win32con.SW_SHOWNOACTIVATE)
                self._place(h, n)

    def keep_hidden(self) -> None:
        """Windows holt Fenster beim Wechsel der Bildschirme manchmal zurück ins Bild: wieder nach draußen schieben."""
        if not self.visible:
            for h in self.windows.values():
                if win32gui.IsWindow(h) and not win32gui.IsIconic(h) and win32gui.GetWindowRect(h)[0] > HIDDEN_X + 500:
                    self._place(h)

    def pids(self) -> set[int]:
        """Die Edge-Prozesse, denen die Stream-Fenster gehören, für die Anzeige des Speichers."""
        return {win32process.GetWindowThreadProcessId(h)[1] for h in self.windows.values() if win32gui.IsWindow(h)}

    def minimized(self) -> list[str]:
        return [k for k, h in self.windows.items() if win32gui.IsWindow(h) and win32gui.IsIconic(h)]

    def restore(self, key: str) -> None:
        """Minimiertes Fenster wieder aufklappen, ohne es nach vorn zu holen."""
        win32gui.ShowWindow(self.windows[key], win32con.SW_SHOWNOACTIVATE)
        self._to_back(self.windows[key])
        self.keep_hidden()

    def alive(self, key: str) -> bool:
        return win32gui.IsWindow(self.windows.get(key, 0))

    def window_image(self, key: str) -> np.ndarray | None:
        """Bild des ganzen Fensterinhalts (BGR), None wenn minimiert oder geschlossen."""
        h = self.windows.get(key, 0)
        if not win32gui.IsWindow(h) or win32gui.IsIconic(h):
            return None
        _, _, w, hh = win32gui.GetClientRect(h)
        hdc = win32gui.GetWindowDC(h)
        src = win32ui.CreateDCFromHandle(hdc)
        mem, bmp = src.CreateCompatibleDC(), win32ui.CreateBitmap()
        try:
            bmp.CreateCompatibleBitmap(src, w, hh)
            mem.SelectObject(bmp)
            ok = ctypes.windll.user32.PrintWindow(h, mem.GetSafeHdc(), 3)  # nur Inhalt, volle Darstellung
            img = np.frombuffer(bmp.GetBitmapBits(True), np.uint8).reshape(hh, w, 4)[:, :, :3].copy()
        finally:
            win32gui.DeleteObject(bmp.GetHandle())
            mem.DeleteDC()
            src.DeleteDC()
            win32gui.ReleaseDC(h, hdc)
        return img if ok and img.std() > 5 else None

    @staticmethod
    def covered(img: np.ndarray) -> bool:
        """YouTube dunkelt die Seite ab, wenn ein eigener Hinweis über dem Bild liegt (Titel 169 statt 241 hell)."""
        return 100 < np.percentile(img[848:880, 16:900].max(axis=2), 99.5) < 205

    def frame(self, key: str) -> np.ndarray | None:
        """Nur das Video. None, solange die Seite lädt oder etwas darüber liegt."""
        self.is_covered = False
        img = self.window_image(key)
        if img is None:
            return None
        if (img.shape[1], img.shape[0]) != INNER:
            self._fit(self.windows[key])
            return None
        if self.covered(img):
            if not self._dismiss_notice(key, img):
                self.is_covered = True
            return None
        if np.percentile(img[848:880, 16:900].max(axis=2), 99.5) < 205:
            return None  # Seite lädt noch
        x0, y0, x1, y1 = VIDEO
        return img[y0:y1, x0:x1]

    def _widget(self, key: str) -> int:
        found = []
        win32gui.EnumChildWindows(self.windows[key], lambda c, _: found.append(c) if win32gui.GetClassName(c)
                                  == "Chrome_RenderWidgetHostHWND" else None, None)
        return found[0] if found else self.windows[key]

    def _click(self, key: str, x: int, y: int) -> None:
        c = self._widget(key)
        a, b = win32gui.ClientToScreen(self.windows[key], (0, 0)), win32gui.ClientToScreen(c, (0, 0))
        pos = win32api.MAKELONG(x + a[0] - b[0], y + a[1] - b[1])
        for msg, w in ((win32con.WM_MOUSEMOVE, 0), (win32con.WM_LBUTTONDOWN, 1), (win32con.WM_LBUTTONUP, 0)):
            win32gui.PostMessage(c, msg, w, pos)
            time.sleep(0.1)

    def _dismiss_notice(self, key: str, img: np.ndarray) -> bool:
        """Den bekannten Hinweis "Wir haben einige deiner Einstellungen geändert" mit OK schließen, sonst nichts."""
        x0, y0 = 500, 300
        boxes = ocr_boxes(img[y0:760, x0:1380])
        text = " ".join(t for t, *_ in boxes)
        if not re.search(r"EINSTELLUNGEN.*GE.{1,2}NDERT", text):
            return False
        ok = [(x, y) for t, _, x, y in boxes if re.fullmatch(r"\W*[O0]K\W*", t)]
        if len(ok) != 1 or self.notice_tries.get(key, 0) >= 3:
            return False
        self.notice_tries[key] = self.notice_tries.get(key, 0) + 1
        self._click(key, int(x0 + ok[0][0] * 880), int(y0 + ok[0][1] * 460))
        return True

    def set_quality(self, key: str, wanted: str = "720P") -> bool:
        """Videoqualität über das Zahnrad des Players wählen. YouTube bleibt sonst manchmal auf kleiner Auflösung."""
        x0, y0, x1, y1 = 860, 330, 1327, 836  # hier klappt das Menü auf

        def find(pattern):
            img = self.window_image(key)
            boxes = ocr_boxes(img[y0:y1, x0:x1]) if img is not None else []
            return next(((int(x0 + x * (x1 - x0)), int(y0 + y * (y1 - y0))) for t, c, x, y in boxes
                         if c >= 0.6 and re.search(pattern, t)), None)
        img = self.window_image(key)
        if img is None or re.search(r"GESPONSERT|SPONSORED|BERSPRINGEN|SKIP", " ".join(t for t, *_ in ocr_boxes(img[99:836, 16:1327]))):
            return False  # Werbung: dort gibt es kein Zahnrad, und ein Klick würde sie öffnen
        self._click(key, *GEAR)
        time.sleep(0.8)
        if row := find("QUALIT"):
            self._click(key, *row)
            time.sleep(0.8)
            if row := find(rf"(?<!\d){wanted}"):
                self._click(key, *row)
                return True
        self._click(key, *GEAR)  # Menü wieder schließen
        return False

    def stop(self) -> None:
        for key in list(self.windows):
            self.close(key)

    def restart(self) -> None:
        """Den Edge des Bots ganz beenden, z. B. nach einem Absturz. Der normale Edge des Nutzers bleibt unberührt."""
        self.stop()
        time.sleep(3)
        for pid in _own_pids():
            try:
                p = win32api.OpenProcess(win32con.PROCESS_TERMINATE, False, pid)
                win32api.TerminateProcess(p, 0)
            except pywintypes.error:
                pass  # schon beendet
        time.sleep(1)

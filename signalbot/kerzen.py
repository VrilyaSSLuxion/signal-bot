"""Kerzenvergleich: Liegen die echten Kerzen des Brokers genau auf den Kerzen im Bild, und sind die neuesten schon gezeichnet?

Die Uhrzeit im Stream spielt keine Rolle. Die Preisskala am Rand sagt, auf welcher Höhe jede Kerze stehen muss,
gesucht werden nur noch Abstand und Lage der Kerzen."""
from __future__ import annotations

import re
import warnings

import cv2
import numpy as np

from .parser import to_float

BARS = 60      # so viele der neuesten Kerzen werden verglichen
WIDTH = 900    # Breite, auf die der Ausschnitt gebracht wird


def scale(boxes, price: float) -> tuple[float, float, float] | None:
    """(Steigung, Anfang, x der Skala): Höhe 0..1 = (Preis - Anfang) / Steigung. Auch wenn rechts neben der Skala noch Tafeln stehen."""
    marks = [(x, y, v) for t, conf, x, y in boxes if conf >= 0.6 and x > 0.3 and re.fullmatch(r"\$?[\d.,]{3,}", t.strip())
             and (v := to_float(t.strip().lstrip("$"))) and abs(v - price) / price < 0.15]
    best: list = []
    for i, (xa, ya, va) in enumerate(marks):
        for xb, yb, vb in marks[i + 1:]:
            if abs(xa - xb) > 0.03 or abs(yb - ya) < 0.1 or (k := (vb - va) / (yb - ya)) >= 0:
                continue
            fits = [m for m in marks if abs(m[0] - xa) < 0.03 and abs(m[2] - va - k * (m[1] - ya)) < 0.006 * -k]
            if len(fits) > len(best):
                best = fits
    if len(best) < 4:
        return None
    k, start = np.polyfit([m[1] for m in best], [m[2] for m in best], 1)
    return float(k), float(start), min(m[0] for m in best)


def edges(img: np.ndarray) -> np.ndarray:
    """1, wo eine senkrechte Kante ist (Ränder von Kerzen und Dochten), sonst 0. Farbflächen und waagerechte Linien fallen weg."""
    f = cv2.GaussianBlur(img, (1, 3), 0).astype(np.int16)
    g = np.zeros(img.shape[:2], np.int16)
    g[:, 1:-1] = np.abs(f[:, 2:] - f[:, :-2]).max(axis=2)
    return (g > 45).astype(np.uint8)


class _Picture:
    def __init__(self, img: np.ndarray, sc: tuple[float, float, float]):
        self.k, self.start, axis = sc
        z = WIDTH / img.shape[1]
        img = cv2.resize(img, None, fx=z, fy=z, interpolation=cv2.INTER_AREA if z < 1 else cv2.INTER_LINEAR)
        self.h, self.right = img.shape[0], int((axis - 0.035) * WIDTH)
        e = edges(img[:, :self.right])
        self.cum = {}
        for size in (3, 5, 9, 15):  # breite Kerzen haben ihre Kanten weiter weg von der Mitte
            wide = cv2.dilate(e, np.ones((1, size), np.uint8))
            self.cum[size] = np.vstack([np.zeros((1, self.right), np.float32), np.cumsum(wide, axis=0, dtype=np.float32)])

    def rate(self, top: np.ndarray, low: np.ndarray, dy: float, size: int) -> np.ndarray:
        """Je Kerze und Bildspalte: Kanten auf der Kerze minus Kanten knapp darüber und darunter."""
        h, cum, margin = self.h, self.cum[size], max(10, int(0.035 * self.h))
        a, b = np.clip(np.round(top + dy), 0, h - 3).astype(int), np.clip(np.round(low + dy), 2, h - 1).astype(int)
        b = np.maximum(b, a + 2)
        inside = (cum[b + 1] - cum[a]) / (b + 1 - a)[:, None]
        u0, u1, d0, d1 = np.maximum(a - 2 - margin, 0), np.maximum(a - 2, 0), np.minimum(b + 3, h), np.minimum(b + 3 + margin, h)
        outside = ((cum[u1] - cum[u0]) + (cum[d1] - cum[d0])) / np.maximum(u1 - u0 + d1 - d0, 1)[:, None]
        s = inside - outside
        s[(top + dy < -5) | (low + dy > h + 5)] = -0.2
        return s

    def search(self, s, widths, x0s):
        n, best = np.arange(s.shape[0]), (-9.0, 0.0, 0.0)
        for w in widths:
            xs = np.round(x0s[:, None] - w * n[None, :]).astype(int)
            ok = (xs >= 0) & (xs < self.right)
            count = ok.sum(axis=1)
            m = np.where(count >= 0.6 * len(n), np.where(ok, s[n[None, :], np.clip(xs, 0, self.right - 1)], 0).sum(axis=1) / np.maximum(count, 1), -9)
            j = int(m.argmax())
            if m[j] > best[0]:
                best = (float(m[j]), float(w), float(x0s[j]))
        return best

    def fit(self, newest: np.ndarray, near: dict | None = None):
        """Beste Lage der Kerzen: (Wert, Abstand, x der neuesten, Höhenversatz, Wert je Kerze)."""
        top, low = (newest[:, 0] - self.start) / self.k * self.h, (newest[:, 1] - self.start) / self.k * self.h
        x0s, best = np.arange(0.25 * self.right, self.right, 1.0), (-9.0,)
        groups = {3: np.geomspace(2.2, 5, 84), 5: np.geomspace(5, 8, 48), 9: np.geomspace(8, 14, 57), 15: np.geomspace(14, 26, 63)}
        shifts = np.arange(-0.06, 0.061, 0.0075) * self.h
        if near:  # Lage vom letzten Mal: nur dort suchen, das geht zehnmal so schnell
            shifts = near["dy"] + np.arange(-2, 3) * 0.0075 * self.h
            groups = {near["size"]: near["breite"] * np.linspace(0.97, 1.03, 13)}
        for dy in shifts:
            for size, widths in groups.items():
                best = max(best, self.search(self.rate(top, low, dy, size), widths, x0s) + (dy, size), key=lambda r: r[0])
        _, w, x0, dy, size = best
        best = max((self.search(self.rate(top, low, d, size), np.linspace(w * .985, w * 1.015, 25), np.arange(x0 - 4, x0 + 4.1)) + (d,)
                    for d in np.arange(dy - 5, dy + 5.1, 1)), key=lambda r: r[0])
        value, w, x0, dy = best
        s, xs = self.rate(top, low, dy, size), np.round(x0 - w * np.arange(len(newest))).astype(int)
        return value, w, x0, dy, size, np.array([s[i, x] if 0 <= x < self.right else np.nan for i, x in enumerate(xs)])


def fits(r: dict | None) -> bool:
    return bool(r) and r["wert"] >= 0.38 and r["wert"] >= r["zufall"] + 0.13


def compare(img: np.ndarray, boxes, bars: np.ndarray, price: float, near: dict | None = None, full: bool = True) -> dict | None:
    """bars = Zeilen (Hoch, Tief), die neueste zuletzt. None ohne lesbare Skala.

    wert: wie gut die Kerzen passen. zufall: wie gut dieselben Kerzen rückwärts passen würden. fehlt: so viele der neuesten sind nicht im Bild."""
    if (sc := scale(boxes, price)) is None or len(bars) < BARS:
        return None
    pic, newest = _Picture(img, sc), bars[::-1][:BARS]
    value, w, x0, dy, size, each = pic.fit(newest, near) if near else (-9.0, 0, 0, 0, 3, None)
    chance = near["zufall"] if near else 0.0
    if value < max(0.38, chance + 0.13):
        if not full:
            return None
        value, w, x0, dy, size, each = pic.fit(newest)
        chance = pic.fit(newest[::-1])[0] if value >= 0.38 else value
    e = np.where(np.isfinite(each), each, 0.0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        level = float(np.nanmedian(each[6:]))
    gain = np.concatenate([[0.0], np.cumsum(e - max(level, 0.2) / 2)])[:BARS // 2]  # solange Kerzen fehlen, fällt die Summe
    # versatz: so viel liegen die echten Kurse über denen im Bild. fein: so viel Kurs ist ein Bildpunkt
    return {"wert": value, "zufall": chance, "versatz": -pic.k * dy / pic.h, "fein": abs(pic.k) / pic.h, "fehlt": int(gain.argmin()), "tiefe": float(gain.min()), "breite": w, "size": size, "x": x0, "dy": dy, "je": each}

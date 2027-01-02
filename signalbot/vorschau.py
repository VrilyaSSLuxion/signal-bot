"""Vorschaubilder für die Einrichtung: So sieht jede Auswahl im Chart aus. Alles gezeichnet, es sind keine echten Kurse."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .levels import TP_SPLITS
from .stil import AMBER, DIM, EDGE, GOLD, GREEN, RED, TEXT

W, H, Z = 304, 150, 3          # Größe eines Bildes, gezeichnet wird dreimal so groß, dann sind die Kanten glatt
BACK, GRID, PANEL = "#100e18", "#1e1a2a", "#1b1626"
FONTS = Path("C:/Windows/Fonts")


@lru_cache(maxsize=64)
def _font(size: int, bold: bool) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / ("segoeuib.ttf" if bold else "segoeui.ttf")), size)


def mix(color: str, share: float, back: str = BACK) -> str:
    """Farbe mit dem Hintergrund gemischt, statt durchsichtig."""
    a, b = ([int(x[i:i + 2], 16) for i in (1, 3, 5)] for x in (color, back))
    return "#" + "".join(f"{round(share * p + (1 - share) * q):02x}" for p, q in zip(a, b))


def number(s: dict, key: str, default: float) -> float:
    try:
        return float(str(s.get(key, default)).replace(",", "."))
    except ValueError:
        return default


def de(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}f}".rstrip("0").rstrip(".").replace(".", ",") if digits else f"{v:.0f}"


class Pic:
    """Zeichenfläche mit 304 x 150 Punkten. Preise gehen von 0 (unten) bis 100 (oben)."""

    def __init__(self, scale: float = 1.0, w: int = W, h: int = H):
        self.z, self.w, self.h, self.out = Z * scale, w, h, (round(w * scale), round(h * scale))
        self.img = Image.new("RGB", (self.out[0] * Z, self.out[1] * Z), BACK)
        self.d = ImageDraw.Draw(self.img)

    def done(self) -> Image.Image:
        return self.img.resize(self.out, Image.LANCZOS)

    def y(self, price: float) -> float:
        return 10 + (100 - price) / 100 * (self.h - 20)

    def _s(self, *v: float) -> list[float]:
        return [x * self.z for x in v]

    def grid(self, x1: float = 228) -> None:
        for v in range(10, 100, 20):
            self.d.line(self._s(0, self.y(v), x1, self.y(v)), fill=GRID, width=round(self.z * .6))
        for x in range(20, int(x1), 34):
            self.d.line(self._s(x, 0, x, self.h), fill=GRID, width=round(self.z * .6))

    def text(self, x: float, y: float, text: str, color: str = TEXT, size: float = 10, bold: bool = False, anchor: str = "lm") -> None:
        self.d.text(self._s(x, y), text, fill=color, font=_font(round(size * self.z), bold), anchor=anchor)

    def line(self, points: list[tuple], color: str, width: float = 1.8, dash: tuple | None = None) -> None:
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            if not dash:
                self.d.line(self._s(x0, y0, x1, y1), fill=color, width=round(width * self.z))
                continue
            long_ = max(1e-6, ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5)
            at = 0.0
            while at < long_:
                a, b = at / long_, min(1, (at + dash[0]) / long_)
                self.d.line(self._s(x0 + a * (x1 - x0), y0 + a * (y1 - y0), x0 + b * (x1 - x0), y0 + b * (y1 - y0)), fill=color, width=round(width * self.z))
                at += sum(dash)
        if not dash:
            for x, y in points[1:-1]:
                self.dot(x, y, width / 2, color)

    def dot(self, x: float, y: float, r: float, color: str, ring: str = "") -> None:
        if ring:
            self.d.ellipse(self._s(x - r - 2, y - r - 2, x + r + 2, y + r + 2), fill=ring)
        self.d.ellipse(self._s(x - r, y - r, x + r, y + r), fill=color)

    def box(self, x0: float, y0: float, x1: float, y1: float, fill: str | None, outline: str | None = None, r: float = 0, width: float = 1.2) -> None:
        self.d.rounded_rectangle(self._s(x0, min(y0, y1), x1, max(y0, y1)), radius=r * self.z, fill=fill, outline=outline, width=round(width * self.z))

    def head(self, x: float, y: float, dx: float, dy: float, color: str, size: float = 6) -> None:
        """Pfeilspitze bei x, y in Richtung dx, dy."""
        n = max(1e-6, (dx * dx + dy * dy) ** .5)
        dx, dy = dx / n * size, dy / n * size
        self.d.polygon(self._s(x + dx, y + dy, x - dx * .5 - dy * .8, y - dy * .5 + dx * .8, x - dx * .5 + dy * .8, y - dy * .5 - dx * .8), fill=color)

    def arrow(self, points: list[tuple], color: str, width: float = 1.8, dash: tuple | None = None) -> None:
        self.line(points, color, width, dash)
        (x0, y0), (x1, y1) = points[-2:]
        self.head(x1, y1, x1 - x0, y1 - y0, color)

    def tag(self, x: float, y: float, text: str, color: str, front: str = "white", size: float = 9.5, anchor: str = "m") -> None:
        """Schild mit abgerundeten Ecken, x ist die Mitte (m), der Anfang (l) oder das Ende (r)."""
        wide = self.d.textlength(text, font=_font(round(size * self.z), True)) / self.z + 12
        x0 = x - wide / 2 if anchor == "m" else x if anchor == "l" else x - wide
        x0 = max(3, min(x0, self.w - wide - 3))
        self.box(x0, y - 8.5, x0 + wide, y + 8.5, color, r=5)
        self.text(x0 + wide / 2, y - .5, text, front, size, True, "mm")

    def check(self, x: float, y: float, r: float = 9, good: bool = True) -> None:
        self.dot(x, y, r, GREEN if good else RED)
        k = r * .5
        if good:
            self.d.line(self._s(x - k, y, x - k * .2, y + k * .8, x + k, y - k * .7), fill="white", width=round(self.z * r * .22), joint="curve")
        else:
            for a in (1, -1):
                self.d.line(self._s(x - k * .8, y - a * k * .8, x + k * .8, y + a * k * .8), fill="white", width=round(self.z * r * .22))

    def level(self, price: float, text: str, color: str, x0: float = 8, x1: float = 228, dash: tuple | None = None, bold: bool = True) -> None:
        self.line([(x0, self.y(price)), (x1, self.y(price))], color, 1.5, dash)
        self.text(x1 + 5, self.y(price), text, color, 9.5, bold)

    def candles(self, closes: list[float], x0: float = 14, step: float = 12, pale: float = 1.0, start: float | None = None) -> float:
        """Kerzen aus Schlusskursen. Rückgabe: x der letzten."""
        last = closes[0] - 5 if start is None else start
        for i, v in enumerate(closes):
            x, color = x0 + i * step, GREEN if v >= last else RED
            color = mix(color, pale)
            up, low = max(v, last) + (3, 5, 2, 4)[i % 4], min(v, last) - (4, 2, 5, 3)[i % 4]
            self.d.line(self._s(x, self.y(up), x, self.y(low)), fill=color, width=round(self.z * 1.1))
            self.d.rectangle(self._s(x - step * .32, self.y(max(v, last, min(v, last) + 1.5)), x + step * .32, self.y(min(v, last))), fill=color)
            last = v
        return x0 + (len(closes) - 1) * step

    def trade(self, entry: float, sl: float, tp: float, x0: float, x1: float = 228) -> None:
        """Grünes Feld bis zum Ziel, rotes bis zum Stop-Loss, wie das Werkzeug in TradingView."""
        self.box(x0, self.y(tp), x1, self.y(entry), mix(GREEN, .28))
        self.box(x0, self.y(entry), x1, self.y(sl), mix(RED, .28))


# ---------- Einstieg ----------
def late(p: Pic, s: dict, v: str) -> None:
    """Der Kurs ist schon über den Einstieg hinaus."""
    entry, goal = 36, 92
    share = number(s, "markt_bis", 30)
    edge = entry + (goal - entry) * min(95, max(1, share)) / 100
    p.grid()
    if v == "nah":
        p.box(0, p.y(edge), 228, p.y(entry), mix(GREEN, .3))
    path = [18, 27, 23, 33, 30, 41, 48, 45, 50] if v == "nah" else [18, 27, 23, 33, 30, 41, 52, 50, 62]
    x = p.candles(path)
    now = path[-1]
    p.level(goal, "Ziel (TP)", GREEN)
    p.level(entry, "Einstieg", GOLD)
    p.level(8, "Stop-Loss", RED)
    if v == "limit":
        p.line([(x + 8, p.y(now)), (x + 24, p.y(50)), (x + 42, p.y(entry))], TEXT, 1.6, (4, 3))
        p.arrow([(x + 42, p.y(entry)), (x + 62, p.y(58)), (x + 74, p.y(54)), (x + 100, p.y(84))], GREEN)
        p.dot(x + 42, p.y(entry), 4.5, GREEN, "white")
        p.tag(x + 42, p.y(entry) + 17, "kauft hier", GREEN)
        p.tag(x + 2, p.y(now) - 18, "Kurs jetzt", AMBER, BACK)
    elif v == "markt":
        p.arrow([(x + 10, p.y(now)), (x + 40, p.y(72)), (x + 56, p.y(68)), (x + 96, p.y(86))], GREEN)
        p.dot(x + 10, p.y(now), 4.5, GREEN, "white")
        p.tag(x + 14, p.y(now) + 19, "kauft sofort", GREEN)
    else:
        p.line([(0, p.y(edge)), (228, p.y(edge))], GREEN, 1.3, (4, 3))
        p.text(233, p.y(edge), f"{de(share)} % Weg", GREEN, 9.5, True)
        p.tag(x + 54, (p.y(edge) + p.y(entry)) / 2, "kauft sofort", GREEN)
        p.tag(x + 54, (p.y(goal) + p.y(edge)) / 2, "wartet (Limit)", mix(AMBER, .75))


def before(p: Pic, s: dict, v: str) -> None:
    """Der Kurs hat den Einstieg noch nicht erreicht."""
    entry = 56
    p.grid()
    x = p.candles([62, 53, 57, 46, 49, 38, 42, 31], start=68)
    p.level(94, "Ziel (TP)", GREEN)
    p.level(entry, "Einstieg", GOLD)
    p.level(8, "Stop-Loss", RED)
    if v == "stop":
        p.line([(x + 8, p.y(31)), (x + 24, p.y(40)), (x + 36, p.y(36)), (x + 56, p.y(entry))], TEXT, 1.6, (4, 3))
        p.arrow([(x + 56, p.y(entry)), (x + 76, p.y(70)), (x + 88, p.y(66)), (x + 110, p.y(87))], GREEN)
        p.dot(x + 56, p.y(entry), 4.5, GREEN, "white")
        p.tag(x + 64, p.y(entry) + 17, "kauft erst hier", GREEN)
        p.tag(x - 2, p.y(31) + 20, "Kurs jetzt", AMBER, BACK)
    else:
        p.line([(x + 10, p.y(31)), (x + 34, p.y(42)), (x + 48, p.y(38)), (x + 72, p.y(entry))], mix(GREEN, .8), 1.8)
        p.arrow([(x + 72, p.y(entry)), (x + 108, p.y(86))], GREEN)
        p.dot(x + 10, p.y(31), 4.5, GREEN, "white")
        p.tag(x + 16, p.y(31) + 18, "kauft sofort", GREEN)


def adjust(p: Pic, s: dict, v: bool) -> None:
    """Stream und Broker zeigen etwas andere Kurse."""
    p.box(0, 0, 148, H, "#14111f")
    shape = [44, 52, 48, 57, 53, 64, 60]
    p.candles(shape, 18, 16, start=40)
    p.candles([x - 18 for x in shape], 172, 16, start=22)
    p.text(74, 13, "Kurs im Stream", DIM, 10, True, "mm")
    p.text(226, 13, "Kurs bei deinem Broker", DIM, 10, True, "mm")
    p.line([(4, p.y(70)), (146, p.y(70))], GOLD, 1.8)
    p.tag(74, p.y(70) - 13, "Einstieg 47 200", GOLD, BACK)
    at = 52 if v else 70
    p.line([(152, p.y(at)), (300, p.y(at))], GOLD if v else RED, 1.8)
    p.tag(232, p.y(at) - 13, "Einstieg 47 130" if v else "Einstieg 47 200", GOLD if v else RED, BACK if v else "white")
    if v:
        p.arrow([(150, p.y(70)), (150, p.y(56))], GREEN, 2)
        p.check(288, 134)
    else:
        p.text(226, 136, "70 zu hoch, der Trade verpasst den Kurs", DIM, 7.8, False, "mm")


# ---------- Stop-Loss und Take-Profit ----------
def sltp(p: Pic, s: dict, v: str) -> None:
    if v == "stream":
        p.box(8, 20, 116, 130, PANEL, EDGE, 6)
        p.box(50, 27, 74, 43, "#e62117", r=4)
        p.d.polygon(p._s(59, 31, 59, 39, 67, 35), fill="white")
        for y, text, color in ((60, "TP        47 500", GREEN), (82, "Entry   47 200", GOLD), (104, "SL         47 000", RED)):
            p.text(20, y, text, color, 10.5, True)
        p.arrow([(121, 75), (135, 75)], TEXT, 2.4)
        p.trade(44, 20, 82, 152)
        p.candles([30, 38, 35, 44], 150, 9)
        p.level(82, "47 500", GREEN, 146)
        p.level(44, "47 200", GOLD, 146)
        p.level(20, "47 000", RED, 146)
        return
    p.grid()
    entry = 42
    if v == "bot":
        x = p.candles([24, 33, 29, 38, 34, 42], 14, 12)
        for i, (a, b) in enumerate(((8, 12), (13, 20), (18, 30), (25, 42))):
            x0, chosen = x + 14 + i * 34, i == 2
            p.box(x0, p.y(entry + b), x0 + 28, p.y(entry), mix(GREEN, .75 if chosen else .22), TEXT if chosen else None)
            p.box(x0, p.y(entry), x0 + 28, p.y(entry - a), mix(RED, .75 if chosen else .22), TEXT if chosen else None)
        p.level(entry, "Einstieg", GOLD)
        p.tag(x + 96, p.y(88), "das lief auf Papier am besten", GREEN, size=8.5)
        return
    if v == "atr":
        a, b = number(s, "atr.sl", 1.5), number(s, "atr.tp", 2.0)
        unit = min(17.0, 78 / max(.2, a + b))
        entry = 9 + a * unit + (78 - (a + b) * unit) / 2
        p.trade(entry, entry - a * unit, entry + b * unit, 96)
        p.box(40, p.y(entry + unit / 2), 54, p.y(entry - unit / 2), GREEN)
        p.line([(47, p.y(entry + unit / 2) - 4), (47, p.y(entry - unit / 2) + 4)], GREEN, 1.3)
        p.text(47, p.y(entry - unit / 2) + 15, "1 Kerze (ATR)", TEXT, 8.5, False, "mm")
        up, low = f"{de(a, 2)} x", f"{de(b, 2)} x"
        p.text(162, p.y(entry + b * unit / 2), low + " Kerze", TEXT, 10.5, True, "mm")
        p.text(162, p.y(entry - a * unit / 2), up + " Kerze", TEXT, 10.5, True, "mm")
    else:
        a, b = number(s, "prozent.sl", 1.0), number(s, "prozent.tp", 1.5)
        unit = 78 / max(.1, a + b)
        entry = 9 + a * unit
        p.trade(entry, entry - a * unit, entry + b * unit, 84)
        p.candles([entry - 16, entry - 7, entry - 11, entry], 22, 14, start=entry - 22)
        p.text(156, p.y(entry + b * unit / 2), f"+ {de(b, 2)} %", TEXT, 12, True, "mm")
        p.text(156, p.y(entry - a * unit / 2), f"− {de(a, 2)} %", TEXT, 12, True, "mm")
    p.level(entry + b * unit, "Ziel (TP)", GREEN)
    p.level(entry, "Einstieg", GOLD)
    p.level(entry - a * unit, "Stop-Loss", RED)


def rule(p: Pic, s: dict, v: str) -> None:
    """Chance-Risiko: wie weit ist das Ziel weg, verglichen mit dem Stop-Loss."""
    x = max(.2, number(s, "crv", 1.5))
    unit = min(24.0, 58 / max(x, 1.0))
    entry = 12 + unit
    goal, stream = entry + x * unit, entry + .55 * max(x, .9) * unit
    p.grid()
    end = stream if v == "stream" else goal
    p.trade(entry, entry - unit, end, 84)
    p.candles([entry - 15, entry - 6, entry - 10, entry], 22, 14, start=entry - 20)
    p.level(entry, "Einstieg", GOLD)
    p.level(entry - unit, "Stop-Loss", RED)
    p.text(156, p.y(entry - unit / 2), "Risiko 1", TEXT, 10, True, "mm")
    if v == "stream":
        p.level(stream, "Ziel (TP)", GREEN)
        p.tag(120, p.y(stream) - 16, "bleibt, auch wenn es nah ist", mix(AMBER, .8), size=8.5)
        return
    p.level(goal, "Ziel (TP)", GREEN)
    p.text(156, p.y(entry + x * unit * (.5 if v == "fest" else .8)), f"Chance {de(x, 2)}", TEXT, 10, True, "mm")
    if v == "mindestens":
        p.level(stream, "Stream-Ziel", DIM, 84, dash=(4, 3), bold=False)
        p.arrow([(104, p.y(stream) - 2), (104, p.y(goal) + 8)], TEXT, 2)


def goals(p: Pic, s: dict, v: str) -> None:
    parts = [*TP_SPLITS[v], 0, 0][:3]
    p.grid(150)
    p.line([(8, p.y(8)), (34, p.y(18)), (54, p.y(44)), (70, p.y(36)), (92, p.y(68)), (108, p.y(60)), (138, p.y(93))], TEXT, 1.8)
    for price, n, share in zip((38, 64, 90), (1, 2, 3), parts):
        color = GREEN if share else mix(DIM, .55)
        p.line([(4, p.y(price)), (150, p.y(price))], color, 1.4, None if share else (3, 3))
        p.text(156, p.y(price), f"TP{n}", color, 10, True)
        if share:
            p.box(180, p.y(price) - 9, 180 + 82 * share, p.y(price) + 9, GREEN, r=3)
            p.text(186 + 82 * share, p.y(price), f"{100 * share:.0f} %", TEXT, 10.5, True)
        else:
            p.text(182, p.y(price), "nichts mehr offen", color, 9.5)
    p.line([(4, p.y(14)), (150, p.y(14))], GOLD, 1.4)
    p.text(156, p.y(14), "Einstieg", GOLD, 10, True)


# ---------- Signale ----------
def count(p: Pic, s: dict, v: int) -> None:
    for i in range(3):
        x, on = 14 + i * 97, i < v
        p.box(x, 14, x + 82, 68, mix(GREEN, .2) if on else PANEL, GREEN if on else mix(EDGE, .5), 6, 1.6)
        p.text(x + 41, 28, f"Stream {i + 1}", TEXT if on else DIM, 9.5, False, "mm")
        if on:
            p.d.polygon(p._s(x + 14, 53, x + 20, 43, x + 26, 53), fill=GREEN)
            p.text(x + 32, 48, "Long", GREEN, 12, True)
            p.line([(x + 41, 72), (x + 41, 84)], GREEN, 1.8)
        else:
            p.text(x + 41, 48, "egal", DIM, 10.5, False, "mm")
    p.line([(55, 84), (55 + 97 * (v - 1), 84)], GREEN, 1.8)
    mid = 55 + 97 * (v - 1) / 2
    p.arrow([(mid, 84), (mid, 98)], GREEN, 2)
    p.tag(mid, 118, "Trade", GREEN, size=11)


def multi(p: Pic, s: dict, v: bool) -> None:
    p.grid(304)
    p.candles([22, 31, 27, 38, 34, 46, 42, 54, 50, 60, 56, 66, 62, 72], 16, 15, start=16)
    p.box(61, p.y(38) + 20, 286, p.y(38) + 27, mix(GREEN, .7), r=3)
    p.dot(61, p.y(38), 4.5, GREEN, "white")
    p.tag(64, p.y(38) - 20, "Signal 1", GREEN)
    p.text(292, p.y(38) + 23.5, "1", TEXT, 10, True)
    if v:
        p.box(151, p.y(38) + 33, 286, p.y(38) + 40, mix(GREEN, .7), r=3)
        p.text(292, p.y(38) + 36.5, "2", TEXT, 10, True)
    p.dot(151, p.y(60), 4.5, GREEN if v else DIM, "white")
    p.tag(150, p.y(60) - 22, "Signal 2" if v else "Signal 2 ausgelassen", GREEN if v else mix(DIM, .6))


def bots(p: Pic, s: dict, v: bool) -> None:
    p.box(26, 44, 96, 104, PANEL, EDGE, 10, 2)
    p.line([(61, 44), (61, 32)], EDGE, 2)
    p.dot(61, 29, 4, GOLD)
    for x in (46, 76):
        p.dot(x, 67, 7, GOLD)
        p.dot(x, 67, 3, BACK)
    p.box(44, 86, 78, 91, GOLD, r=2)
    p.text(61, 121, "fremder Trading-Bot", DIM, 9, False, "mm")
    p.arrow([(106, 74), (150, 74)], GREEN if v else DIM, 2.4, None if v else (5, 4))
    p.box(164, 42, 288, 106, mix(GREEN, .2) if v else PANEL, GREEN if v else DIM, 8, 1.6)
    p.text(226, 64, "Demo-Trade" if v else "nur Papier", GREEN if v else TEXT, 13, True, "mm")
    p.text(226, 86, "wird mitgehandelt" if v else "wird nur mitgerechnet", TEXT if v else DIM, 9.5, False, "mm")


def popup(p: Pic, s: dict, v: bool) -> None:
    p.box(40, 8, 264, 130, PANEL, mix(EDGE, .8), 7, 2)
    p.box(130, 130, 174, 142, mix(EDGE, .5))
    for i, wide in enumerate((120, 150, 96, 134)):
        p.box(54, 24 + 20 * i, 54 + wide, 31 + 20 * i, GRID, r=3)
    if v:
        p.box(150, 78, 258, 124, "#241733", GOLD, 6, 1.6)
        p.d.polygon(p._s(161, 99, 167, 89, 173, 99), fill=GREEN)
        p.text(179, 94, "Long BTC", GREEN, 11, True)
        p.text(161, 112, "Bild   YouTube", GOLD, 9, True)
    else:
        p.tag(206, 24, "Meldungen (3)", "#1d1526", GOLD)


def watch(p: Pic, s: dict, v: bool) -> None:
    shape = [40, 58, 46, 66, 60, 82, 70, 88]
    if v:
        for base, name in ((0, "im Stream"), (74, "echte Kerzen")):
            last = 30
            for i, c in enumerate(shape):
                x, color = 86 + i * 19, GREEN if c >= last else RED
                ya, yb = (66 + base - q * .56 for q in (c, last))
                p.d.line(p._s(x, min(ya, yb) - 4, x, max(ya, yb) + 4), fill=color, width=round(p.z * 1.2))
                p.d.rectangle(p._s(x - 5, min(ya, yb), x + 5, max(ya, yb)), fill=color)
                last = c
            p.text(12, 40 + base, name, TEXT, 9.5, True)
        for i in (0, 3, 5, 7):
            p.line([(86 + i * 19, 60), (86 + i * 19, 84)], GOLD, 1, (2, 2))
        p.check(272, 74, 15)
    else:
        p.grid(304)
        p.candles([30, 42, 36, 48, 44, 58, 52, 62], 16, 15, start=24)
        p.tag(222, p.y(62), "47 131", GREEN, size=11)
        p.text(150, p.y(62), "Kurs", DIM, 9.5)
        p.tag(222, 122, "14:05:32 UTC", "#33243f", size=11)
        p.text(150, 122, "Uhr", DIM, 9.5)
        p.check(284, p.y(62))
        p.check(284, 122)


# ---------- Größe ----------
def size(p: Pic, s: dict, v: str) -> None:
    usd, share = number(s, "risiko_usd", 100), number(s, "risiko", .5)
    bars = {"usd": (1, 1, 1, 1), "risiko": (.55, .7, .85, 1), "lot": (.5, 1, .32, .75)}[v]
    for i, b in enumerate(bars):
        x, high = 24 + i * 70, 74 * b
        if v == "risiko":  # Konto violett, davon der rote Anteil
            p.box(x, 112 - high, x + 46, 112, mix(EDGE, .75), r=3)
            p.box(x, 112 - high, x + 46, 112 - high + max(5, high * .14), RED, r=2)
            p.text(x + 23, 102 - high, f"{de(share, 2)} %", TEXT, 10, True, "mm")
        else:
            p.box(x, 112 - high, x + 46, 112, RED, r=3)
            p.text(x + 23, 102 - high, f"−{de(usd, 0)} $" if v == "usd" else f"−{170 * b:.0f} $", TEXT, 10, True, "mm")
        p.text(x + 23, 122, f"Trade {i + 1}", DIM, 8.5, False, "mm")
    p.text(W / 2, 139, {"usd": "jeder Verlust ist gleich groß", "risiko": "wächst und schrumpft mit dem Konto", "lot": "gleiche Lot, aber jeder Verlust anders"}[v], GOLD, 9.5, True, "mm")


def ladder(p: Pic, s: dict, v: bool) -> None:
    factor = number(s, "martingale.faktor", 1.5)
    sizes = [factor ** i if v else 1 for i in range(4)] + [1]
    for i, b in enumerate(sizes):
        x, high = 16 + i * 57, 6 + 66 * b / max(sizes) if v else 30
        p.box(x, 112 - high, x + 42, 112, (RED, RED, RED, GREEN, mix(EDGE, .8))[i], r=3)
        p.text(x + 21, 103 - high, f"x {de(b, 1)}", TEXT, 10, True, "mm")
        p.text(x + 21, 122, ("Verlust", "Verlust", "Verlust", "Gewinn", "nächster")[i], DIM, 8.5, False, "mm")
    p.text(W / 2, 139, "nach dem Gewinn wieder klein" if v else "jeder Trade ist gleich groß", GOLD, 9.5, True, "mm")


# ---------- Märkte ----------
COINS = {"BTCUSD": ("₿", "#f7931a", "Bitcoin"), "ETHUSD": ("Ξ", "#627eea", "Ethereum"), "XRPUSD": ("X", "#8a94a6", "Ripple"), "SOLUSD": ("S", "#9945ff", "Solana"),
         "ADAUSD": ("A", "#2a6df4", "Cardano"), "DOGEUSD": ("Ð", "#c2a633", "Dogecoin"), "XAUUSD": ("Au", "#e6b422", "Gold"), "XAGUSD": ("Ag", "#b8c0cc", "Silber")}


def market(sym: str, on: bool) -> Image.Image:
    p = Pic(1.0, 224, 84)
    sign, color, name = COINS.get(sym, (sym[:1], GOLD, sym.removesuffix("USD")))
    color = color if on else mix(color, .35)
    p.dot(44, 42, 26, color, mix(color, .45))
    p.text(44, 41, sign, "white" if on else DIM, 26 if len(sign) == 1 else 20, True, "mm")
    p.text(84, 32, name, TEXT if on else DIM, 14, True)
    p.text(84, 53, sym.removesuffix("USD"), color, 11, True)
    if on:
        p.check(204, 18, 8)
    return p.done()


PICTURES = {"limit": late, "vorher": before, "ausgleich": adjust, "sl_tp": sltp, "tp_regel": rule, "tp_teile": goals, "min_streams": count,
            "mehrfach": multi, "ea_handeln": bots, "melden": popup, "kerzen": watch, "groesse": size, "martingale": ladder}


def draw(key: str, value, settings: dict, scale: float = 1.0) -> Image.Image:
    """Bild zu einer Auswahl. settings = die Werte aus der Einrichtung, damit auch eigene Zahlen zu sehen sind."""
    p = Pic(scale)
    PICTURES[key](p, settings, value)
    return p.done()

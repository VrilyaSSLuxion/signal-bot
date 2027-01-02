"""Signale aus Chart-Streams lesen.

Drei Arten werden erkannt (in streams.yaml mit "art" auf eine festlegbar):
1. Level-Kästchen (Entry / SL / TP): Die Richtung folgt aus der Lage. SL über Entry = short, darunter = long.
2. Buy-/Sell-Schilder im Chart: Das am weitesten rechts stehende ist das neueste.
3. Farbige Pfeil-Kästchen ohne Text (Lux Algo): grün = long, rot = short, rechts = neu.

Steht das erwartete Symbol nicht im Chart (z. B. Werbung, Pausenbild), gibt es kein Ergebnis.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from .parser import NUM, to_float


@dataclass
class ChartSignal:
    symbol: str
    direction: str            # long | short
    kind: str                 # "level" | "schild"
    entry: float | None = None
    sl: float | None = None
    tp: float | None = None
    position: float = 1.0     # wo im Chart das Schild steht (0 = links/alt, 1 = rechts/neu)
    timeframe: str | None = None  # aus der Kopfzeile, falls lesbar
    tps: list[float] = field(default_factory=list)  # alle Take-Profits, TP1 zuerst
    spot: tuple | None = None     # wo im Bild das Signal steht (0..1), für den Screenshot


SEP = r"\s*[:;.=(]?\s*\$?\s*"
ENTRY_RE = re.compile(r"(?:\b[EM]?NTRY" + SEP + r"|\b(?:ABOVE|BELOW)\s*)" + NUM)
SL_RE = re.compile(r"\b(?:SL|STOP\s*LOSS|STOP)(?:\s*AT\s*|" + SEP + ")" + NUM)
TP_RE = re.compile(r"\b(?:TP?|TAKE\s*PROFIT)\s*1\s*(?:[:;.=($]|AT|\s?★|\s(?=[\d.,]{4}))\s*\$?\s*" + NUM)
# Vorwort ("Smart", "Strong") darf verlesen sein; "SAL"/"SALL" sind typische Lesefehler für "SELL"
TP_MORE = [re.compile(r"\b(?:TP?|TAKE\s*PROFIT)\s*" + n + r"\s*(?:[:;.=($]|AT|\s?★|\s(?=[\d.,]{4}))\s*\$?\s*" + NUM) for n in "234"]
LABEL_RE = re.compile(r"^\W*(?:[A-Z]{2,10}\s*)?(BUY|SELL|SALL?|SEL|LONG|SHORT)\W*$")
FRAGMENT_RE = re.compile(r"BUY|SEL|SAL|LONG|SHORT")


_engine = None


def ocr_boxes(img: np.ndarray) -> list[tuple[str, float, float, float]]:
    """[(TEXT, Konfidenz, x-Mitte, y-Mitte)] mit Koordinaten als Anteil 0..1."""
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR
        # gemessen: 4 Kerne sind schneller als alle 16, und der PC bleibt frei. Gedrehten Text gibt es nicht.
        _engine = RapidOCR(params={"Global.use_cls": False, "EngineConfig.onnxruntime.intra_op_num_threads": 4})
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
    res = _engine(img)
    if res.txts is None:
        return []
    h, w = img.shape[:2]
    out = []
    for box, text, conf in zip(res.boxes, res.txts, res.scores):
        cx, cy = np.asarray(box).mean(axis=0)
        text = re.sub(r"(?<![\d.,])(\d{1,3})\.(\d{3})\.(\d\d)(?!\d)", r"\1,\2.\3", str(text).upper())  # "48.961.98" ist 48,961.98
        out.append((text, float(conf), float(cx) / w, float(cy) / h))
    return out


def shows_symbol(boxes, aliases: list[str]) -> bool:
    header = " ".join(t for t, conf, _, y in boxes if conf >= 0.6 and y < 0.2)
    return any(re.search(r"(?<![A-Z0-9])" + re.escape(a.upper()), header) for a in aliases)


TF_NAMES = {"1": "M1", "3": "M3", "5": "M5", "15": "M15", "30": "M30", "45": "M45", "60": "H1", "120": "H2",
            "240": "H4", "1M": "M1", "3M": "M3", "5M": "M5", "15M": "M15", "30M": "M30", "1H": "H1", "2H": "H2",
            "4H": "H4", "12H": "H12", "D": "D1", "1D": "D1", "W": "W1", "1W": "W1"}
TF_AFTER_SYMBOL = re.compile(r"(?:DOLLAR|TETHERUS|USDT?|CONTRACT|OUNCE|\.P)\W{1,4}(\d{1,3}[HMDW]?|[DW])(?![.,]\d)(?=\W|$)")
TF_BEFORE_STYLE = re.compile(r"(?:^|\W)(\d{1,3}[HMDW])\W{1,4}HEIKIN")


def read_timeframe(boxes) -> str | None:
    """Zeitebene aus der Kopfzeile, z. B. "Bitcoin / U.S. Dollar · 15 · CRYPTO" oder "5m - Heikin Ashi"."""
    for t, conf, _, y in boxes:
        if conf >= 0.6 and y < 0.2 and (m := TF_BEFORE_STYLE.search(t) or TF_AFTER_SYMBOL.search(t)):
            if m.group(1) in TF_NAMES:
                return TF_NAMES[m.group(1)]
    return None


def symbol_by_price(boxes, prices: dict[str, float], aliases: dict[str, list[str]],
                    expected: str | None = None) -> str | None:
    """Welcher Markt ist das wirklich? 3 Zahlen nahe am echten MT5-Kurs, oder Name in der Kopfzeile und 1 Zahl."""
    hits = dict.fromkeys(prices, 0)
    for t, conf, *_ in boxes:
        if conf < 0.6 or not (m := re.search(NUM, t)):
            continue
        value = to_float(m.group(1))
        for s, p in prices.items():
            hits[s] += bool(value and abs(value - p) / p < 0.08)
    named = [s for s in hits if hits[s] and shows_symbol(boxes, aliases[s])]
    if expected in named:
        return expected
    if named:
        return max(named, key=hits.get)
    if expected:  # ohne Namen nur der erwartete Markt: Skalen von Indikatoren sehen sonst wie Kurse aus
        return expected if hits.get(expected, 0) >= 3 else None
    best = max(hits, key=hits.get, default=None)
    return best if best and hits[best] >= 3 else None


ZONES = {"UTC": 0, "GMT": 0, "IST": 5.5, "CET": 1, "CEST": 2, "EST": -5, "EDT": -4}
CLOCK_RE = re.compile(r"(?<!\d)(\d{1,2}):(\d{2}):(\d{2})\s*(AM|PM)?\s*\(?(UTC|GMT|IST|CEST|CET|EST|EDT)\s*(?:([+-])\s*(\d{1,2})(?::?(30|45))?)?")


def clock_lag(boxes, now: float) -> float | None:
    """So viele Sekunden geht die Uhr im Bild gegen die echte nach (minus = vor). None = keine Uhr mit Zeitzone zu sehen.

    Ohne Datum im Bild fällt ein Unterschied von genau 24 Stunden nicht auf."""
    lags = []
    for t, conf, *_ in boxes:
        if conf < 0.6 or not (m := CLOCK_RE.search(t)) or int(m[1]) > 23 or int(m[2]) > 59 or int(m[3]) > 59:
            continue
        hour = int(m[1]) % 12 + 12 * (m[4] == "PM") if m[4] else int(m[1])
        zone = ZONES[m[5]] + (int(m[7]) + int(m[8] or 0) / 60) * (1 if m[6] == "+" else -1) if m[6] else ZONES[m[5]]
        shown = hour * 3600 + int(m[2]) * 60 + int(m[3]) - zone * 3600
        lags.append((now - shown + 43200) % 86400 - 43200)
    return min(lags, key=abs) if lags else None


def shown_price(boxes, price: float) -> float | None:
    """Der laufende Kurs im Chart: Schlusskurs der Kopfzeile ("C49,917.68") oder das Schild über dem Kerzen-Countdown."""
    boxes = [b for b in boxes if b[1] >= 0.6]

    def value(text):
        v = to_float(text)
        return v if v and abs(v - price) / price < 0.15 else None
    for t, _, _, y in boxes:
        if y < 0.2 and re.search(r"[HL]\s?\d", t) and (m := re.search(r"C\s?" + NUM, t)) and (v := value(m[1])):
            return v
    for t, _, x, y in boxes:
        if not re.fullmatch(r"\d\d:\d\d(:\d\d)?", t):
            continue
        scale = [(b, v) for u, _, a, b in boxes if abs(a - x) < 0.04 and re.fullmatch(NUM, u) and (v := value(u))]
        values = sorted({v for _, v in scale})
        if not (step := _grid_step(values)):
            continue

        def on_grid(v):  # so weit wie die Linien der Skala auseinander: eine Linie, nicht der Kurs
            return sum(abs((v - w) / step - round((v - w) / step)) < 0.01 for w in values) > len(values) / 2
        near = sorted((abs(b - y), v) for b, v in scale if not on_grid(v) and abs(b - y) < 0.045)
        if near:
            return near[0][1]
    return None


def _grid_step(values: list[float]) -> float:
    """Abstand der Linien auf der Preisskala: der häufigste Unterschied zwischen zwei Nachbarn."""
    gaps = [float(f"{b - a:.6g}") for a, b in zip(values, values[1:])]
    best = max(gaps, key=gaps.count, default=0)
    return best if gaps.count(best) > 1 else 0


def table_position(boxes) -> str | None:
    """Richtung aus der Tabellenzeile "Current Position: Long/Short/Buy/Sell"."""
    row = next(((x, y) for t, conf, x, y in boxes if conf >= 0.6 and re.search(r"CURRENT\s*POSITION", t)), None)
    if not row:
        return None
    words = {m.group(1) for t, conf, x, y in boxes if conf >= 0.6 and abs(y - row[1]) < 0.012 and x >= row[0]
             and (m := re.search(r"(LONG|SHORT|BUY|SELL)\W*$", t))}
    return None if len(words) != 1 else "long" if words <= {"LONG", "BUY"} else "short"


def text_signal(boxes, pattern: str) -> tuple[str, float, float] | None:
    """Richtung aus einem festen Satz, (Richtung, x, y). Widersprechen sich zwei Stellen, lieber nichts."""
    rx = re.compile(pattern)
    hits = [("long" if m.group(1) in ("BUY", "LONG", "UP") else "short", x, y) for t, conf, x, y in boxes if conf >= 0.6 and (m := rx.search(t))]
    return hits[0] if len({h[0] for h in hits}) == 1 else None


def condition_sign(boxes) -> tuple[float, str] | None:
    """Neuestes Schild "Bullish/Bearish Condition". None, wenn das am weitesten rechts nicht sicher lesbar ist."""
    signs = [(x, conf, re.search(r"(BULL|BEAR)ISH", t)) for t, conf, x, _ in boxes if "CONDITION" in t]
    if not signs:
        return None
    x, conf, m = max(signs, key=lambda s: s[0])
    return (x, "long" if m.group(1) == "BULL" else "short") if m and conf >= 0.6 else None


def open_position(boxes, name: str, price: float | None) -> tuple[str, float] | None:
    """(Richtung, Einstieg) der offenen Position aus der Tabelle eines Streamers oder Trading-Bots, z. B.
    "BTC SHORT $1,795 $49,229.9" oder die Orderzeile im MetaTrader. Der Einstieg muss zum Kurs passen."""
    found = {}
    for t, conf, x, y in boxes:
        if conf < 0.6 or not price or not re.search(rf"(?<![A-Z]){name}(?:USDT?)?(?![A-Z])", t):
            continue
        row = [(a, u) for u, c, a, b in boxes if c >= 0.6 and abs(b - y) < 0.012 and abs(a - x) < 0.6]
        text = " ".join(u for _, u in sorted(row))
        side = {"long" if s in ("LONG", "BUY") else "short" for s in re.findall(r"\b(LONG|SHORT|BUY|SELL)\b", text)}
        values = [v for v in map(to_float, re.findall(NUM, text)) if v and abs(v - price) / price < 0.08]
        if len(side) == 1 and values:  # ganz links steht der Einstieg
            found[side.pop()] = values[0]
    return next(iter(found.items())) if len(found) == 1 else None  # Long und Short zugleich: keine klare Richtung


SIDE_RE = re.compile(r"\W*(LONG|SHORT|SHRT|BUY|SELL)\b(?!\s*(?:STOP|LIMIT))")


def listed_position(boxes, name: str, price: float | None) -> tuple[str, float | None, float | None, float | None] | None:
    """(Richtung, Einstieg, SL, TP) aus der Trade-Liste eines Trading-Bots, z. B. "ETH SHORT 1,559.1 ... 1,822.7 1,328.2".
    Manche Bots nennen nur Markt und Richtung ("BTC SHORT 3x"), dann bleiben die Werte leer."""
    boxes = [b for b in boxes if b[1] >= 0.6]
    heads = {k: next(((x, y) for t, _, x, y in boxes if t.strip() == k), None) for k in ("ENTRY", "STOP", "TARGET")}
    found = set()
    for t, _, x, y in boxes:
        if not (m := re.match(rf"\W*(?:{name})(?:/?USDT?)?(?![A-Z])", t)):
            continue
        side = SIDE_RE.match(t[m.end():])
        if not side:  # das nächste Schild rechts daneben in derselben Zeile
            right = sorted((a, s) for u, _, a, b in boxes if abs(b - y) < 0.025 and 0 < a - x < 0.3 and (s := SIDE_RE.match(u)))
            side = right[0][1] if right else None
        if not side:
            continue
        values = []
        for h in heads.values():
            hit = [v for u, _, a, b in boxes if h and b > h[1] and abs(b - y) < 0.025 and abs(a - h[0]) < 0.04
                   and re.fullmatch(NUM, u) and (v := to_float(u))]
            values.append(hit[0] if len(hit) == 1 else None)
        entry, sl, tp = values
        if entry and price and abs(entry - price) / price > 0.15:
            return None  # Lesefehler oder anderer Markt
        up = side.group(1) in ("LONG", "BUY")
        if entry:  # SL und TP müssen auf der richtigen Seite liegen
            sl = sl if sl and (sl < entry) == up and abs(sl - entry) / entry < 0.3 else None
            tp = tp if tp and (tp > entry) == up and abs(tp - entry) / entry < 0.3 else None
        found.add(("long" if up else "short", entry, sl, tp))
    if len({f[0] for f in found}) != 1:  # nichts offen, oder Long und Short zugleich
        return None
    return found.pop() if len(found) == 1 else (found.pop()[0], None, None, None)


def terminal_levels(boxes, name: str, side: str, entry: float) -> tuple[float | None, float | None]:
    """SL und TP aus den Spalten "S / L" und "T / P" im MetaTrader-Fenster. Bei mehreren Trades nur, wenn sie gleich sind."""
    heads = {k: next(((x, y) for t, c, x, y in boxes if c >= 0.6 and re.fullmatch(rx, t)), None)
             for k, rx in (("sl", r"S\s*/\s*L"), ("tp", r"T\s*/\s*P"))}
    found = {"sl": set(), "tp": set()}
    rows = [y for t, c, x, y in boxes if c >= 0.6 and re.search(rf"(?<![A-Z]){name}(?:USDT?)?(?![A-Z])", t)]
    for key, head in heads.items():
        if not head:
            continue
        for t, c, x, y in boxes:
            v = to_float(t) if c >= 0.6 and re.fullmatch(NUM, t) else None
            if v and y > head[1] and abs(x - head[0]) < 0.035 and any(abs(y - r) < 0.012 for r in rows):
                right_side = (v > entry) == ((side == "long") == (key == "tp"))
                if right_side and abs(v - entry) / entry < 0.15:
                    found[key].add(v)
    return tuple(found[k].pop() if len(found[k]) == 1 else None for k in ("sl", "tp"))


def chart_position(boxes, price: float | None) -> tuple[ChartSignal | None, bool]:
    """Offene Position im Chart von MetaTrader, auch am Handy: links an der Linie „SELL 0.05, +2.14 USD“, „SL, -14.52 USD“, rechts der Preis.

    Zurück kommt (Signal ohne Symbol, zu sehen und für diesen Markt?). Der Preis rechts steht etwas tiefer als die Schrift links."""
    boxes = [b for b in boxes if b[1] >= 0.6]
    scale = [(y, v) for t, _, x, y in boxes if x > 0.78 and re.fullmatch(NUM, t) and (v := to_float(t)) and price and abs(v - price) / price < 0.12]
    heads = [t for t, _, _, y in boxes if y < 0.25 and re.fullmatch(r"(SELL|BUY)( [\d.,]+)?", t)]
    if len(scale) < 5 or len({h[:3] for h in heads}) < 2:  # die Knöpfe SELL und BUY oben gehören immer dazu
        return None, False

    def at(y):
        near = sorted((abs(b - y - 0.009), v) for b, v in scale)
        return near[0][1] if near[0][0] < 0.02 else None
    sides = [(m[1], x, y) for t, _, x, y in boxes if x < 0.5 and y > 0.2 and (m := re.match(r"(SELL|BUY)\s*\d+[.,]\d+", t))]
    if len({s for s, *_ in sides}) != 1:
        return None, not any(0.25 < y < 0.86 and x < 0.5 and re.search(r"SELL|BUY|SL|TP|USD", t) for t, _, x, y in boxes)  # nur „nichts offen“, wenn dort gar nichts steht
    side, x, y = sides[0]
    if not (entry := at(y)):
        return None, False
    up, levels = side == "BUY", {"SL": set(), "TP": set()}
    for t, _, a, b in boxes:
        if a < 0.5 and (m := re.match(r"(SL|TP)\s*[,.]?\s*[-+\d]", t)) and (v := at(b)) and (v > entry) == (up == (m[1] == "TP")):
            levels[m[1]].add(v)
    sl, tp = (levels[k].pop() if len(levels[k]) == 1 else None for k in ("SL", "TP"))
    return ChartSignal("", "long" if up else "short", "tabelle", entry, sl, tp), True


def box_levels(img: np.ndarray, boxes, side: str, entry: float, price: float) -> tuple[float | None, float | None]:
    """SL und TP der eingezeichneten Long-/Short-Box: farbige Zahlen an der Preisskala, rot = SL, grün = TP.

    Auch der laufende Kurs steht dort farbig. Deshalb zählen nur Werte auf der richtigen Seite, die nicht der Kurs sind."""
    h, w = img.shape[:2]
    sl, tp = set(), set()
    for t, conf, x, y in boxes:
        v = to_float(t) if conf >= 0.6 and re.fullmatch(NUM, t) else None
        if not v or abs(v - entry) / entry > 0.15 or abs(v - price) / price < 0.001:
            continue
        cx, cy = int(x * w), int(y * h)
        patch = cv2.cvtColor(img[max(0, cy - 6):cy + 7, max(0, cx - 28):cx + 29], cv2.COLOR_BGR2HSV).reshape(-1, 3)
        hue, sat, val = np.median(patch, axis=0)
        if sat < 75 or val < 90:
            continue
        above = v > entry
        if (hue < 8 or hue > 172) and above == (side == "short"):
            sl.add(v)
        elif 45 < hue < 90 and above == (side == "long"):
            tp.add(v)
    return tuple(s.pop() if len(s) == 1 else None for s in (sl, tp))


def sharpness(img: np.ndarray) -> float:
    """Wie fein ist das Bild an den Kanten? Gemessen: 720p ab 0,13, von YouTube verkleinert 0,03 bis 0,10."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = g.shape
    small = cv2.resize(g, (int(w * 0.65), int(h * 0.65)), interpolation=cv2.INTER_AREA)
    lost = np.abs(g - cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC))
    edges = np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 2), cv2.CV_32F))
    edges = edges > np.percentile(edges, 95)
    if not edges.any():
        return 0.0
    return float(lost[edges].mean() / (np.abs(g - cv2.GaussianBlur(g, (0, 0), 4))[edges].mean() + 1e-3))


def find_arrows(img: np.ndarray) -> list[tuple[float, str]]:
    """Gefüllte rote/grüne Kästchen: [(x-Position 0..1, long|short)]. Kerzen sind dafür zu schmal."""
    hsv, w = cv2.cvtColor(img, cv2.COLOR_BGR2HSV), img.shape[1]
    red = cv2.inRange(hsv, (0, 215, 140), (6, 255, 255)) | cv2.inRange(hsv, (174, 215, 140), (180, 255, 255))
    green = cv2.inRange(hsv, (60, 110, 90), (85, 255, 200))
    out = []
    for mask, direction in ((red, "short"), (green, "long")):
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        k = max(3, int(0.01 * w))  # anhängende Kerzen und Linien entfernen
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
        for x, y, bw, bh, area in cv2.connectedComponentsWithStats(mask)[2][1:]:
            if 0.012 * w < bw < 0.035 * w and 0.7 < bw / bh < 1.5 and area > 0.6 * bw * bh:
                out.append((float((x + bw / 2) / w), direction))
    return sorted(out)


# Farbton rot ab, Farbton grün von-bis, Helligkeit grün bis, Breite von-bis, Höhe von-bis, Füllung (Kerzengruppen sind anders)
SIGN_STYLES = {"farbschild": (172, 50, 70, 215, 10, 30, 8, 18, 0.7),       # ForexLia
               "diamondschild": (166, 78, 92, 255, 21, 28, 12, 17, 0.9)}   # Diamond Algo mit zwei Charts


_Y, _X = np.mgrid[0:9, 0:9]
RAUTE, DREIECK = (abs(_X - 4) + abs(_Y - 4) <= 4).astype(np.uint8), (abs(_X[:7, 1:8] - 4) <= (_Y[:7, 1:8] + 1) / 2).astype(np.uint8)
PUNKT = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))


def find_marks(img: np.ndarray, style: str) -> list[tuple[float, float, str]]:
    """Kleine Zeichen an Farbe und Form erkennen: [(x, y, long|short)] von links nach rechts.

    dreiecke = Market Liberator: türkises Dreieck = long, große rote Raute = short, die kleinen Rauten zählen nicht.
    punkte = AutoFX: runder Punkt am Anfang der Stop-Linie, grün = long, rot = short."""
    hsv, (h, w) = cv2.cvtColor(img, cv2.COLOR_BGR2HSV), img.shape[:2]
    if style == "dreiecke":
        kinds = ((cv2.inRange(hsv, (85, 90, 140), (98, 255, 255)), DREIECK, "long"), (cv2.inRange(hsv, (0, 130, 200), (7, 190, 255)), RAUTE, "short"))
        small, big = 8, 12
    else:
        red = cv2.inRange(hsv, (0, 200, 130), (6, 255, 255)) | cv2.inRange(hsv, (174, 200, 130), (180, 255, 255))
        kinds = ((cv2.inRange(hsv, (52, 120, 130), (68, 255, 255)), PUNKT, "long"), (red, PUNKT, "short"))
        small, big = 5, 7
    return sorted((float((x + bw / 2) / w), float((y + bh / 2) / h), side) for mask, shape, side in kinds
                  for x, y, bw, bh, _ in cv2.connectedComponentsWithStats(cv2.morphologyEx(mask, cv2.MORPH_OPEN, shape))[2][1:]
                  if small <= bw <= big and small <= bh <= big and x + bw / 2 < 0.93 * w)  # rechts davon ist die Preisskala


def dashboard(img: np.ndarray) -> tuple[int, int, int, int] | None:
    """Tabelle von ForexLia unter ihrer gelben Kopfzeile: (links, oben, rechts, unten). Ihre Felder sind so groß und bunt wie Schilder."""
    mask = cv2.inRange(cv2.cvtColor(img, cv2.COLOR_BGR2HSV), (18, 170, 200), (30, 255, 255))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 15), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((9, 31), np.uint8))
    heads = [(w, x, y, h) for x, y, w, h, _ in cv2.connectedComponentsWithStats(mask)[2][1:] if w > 65 and 11 < h < 26]
    if not heads:
        return None
    w, x, y, h = max(heads)
    return int(x - 8), int(y - 4), int(x + w + 8), int(y + 12 * h)


def find_signs(img: np.ndarray, style: str = "farbschild") -> list[tuple[float, str]]:
    """Kleine rote/grüne Schilder "Sell"/"Buy" an der Farbe erkennen, die Schrift ist zu klein zum Lesen."""
    r0, g0, g1, v1, w0, w1, h0, h1, fill = SIGN_STYLES[style]
    hsv, w = cv2.cvtColor(img, cv2.COLOR_BGR2HSV), img.shape[1]
    red = cv2.inRange(hsv, (0, 130, 170), (6, 255, 255)) | cv2.inRange(hsv, (r0, 130, 170), (180, 255, 255))
    green = cv2.inRange(hsv, (g0, 90, 110), (g1, 255, v1))
    found, table = [], None
    if style == "farbschild" and (table := dashboard(img)) is None:
        return []  # ohne die Tabelle ist nicht sicher, was Schild und was Tabellenfeld ist: lieber nichts melden
    for mask, direction in ((red, "short"), (green, "long")):
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))  # Schrift füllen
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((9, 11), np.uint8))  # Kerzen und Linien weg
        for x, y, bw, bh, area in cv2.connectedComponentsWithStats(mask)[2][1:]:
            if table and table[0] < x + bw / 2 < table[2] and table[1] < y + bh / 2 < table[3]:
                continue
            if w0 < bw < w1 and h0 < bh < h1 and area > fill * bw * bh:
                found.append((x + bw / 2, direction))
    # mehrere genau untereinander sind die Tabelle, kein Schild
    return sorted((float(x / w), d) for x, d in found
                  if x < 0.93 * w and sum(abs(x - a) < 8 for a, _ in found) < 3)  # rechts davon ist die Preisskala


def price_scale(boxes) -> tuple[float, float] | None:
    """Preisskala am rechten Rand: (Steigung, Anfang), Preis = Steigung * Höhe + Anfang. None, wenn sie nicht sicher lesbar ist."""
    marks = [(y, v) for t, conf, x, y in boxes if conf >= 0.6 and x > 0.85 and re.fullmatch(r"[\d.,]{3,}", t.strip()) and (v := to_float(t.strip()))]
    best: list = []
    for i, (y1, v1) in enumerate(marks):
        for y2, v2 in marks[i + 1:]:
            if abs(y2 - y1) < 0.1 or (k := (v2 - v1) / (y2 - y1)) >= 0:  # oben steht immer der höhere Preis
                continue
            fits = [(y, v) for y, v in marks if abs(v - v1 - k * (y - y1)) < 0.006 * -k]
            if len(fits) > len(best):
                best = fits
    if len(best) < 5 or len(best) < 0.6 * len(marks):
        return None
    k, start = np.polyfit([y for y, _ in best], [v for _, v in best], 1)
    return float(k), float(start)


def check_digits(boxes) -> tuple[list, bool]:
    """Falsch gelesene Ziffern finden: Ein Schild im Chart steht auf der Höhe seines Preises.

    Passt genau eine andere Ziffer, wird sie eingesetzt. Sonst fällt die Zahl weg, und True heißt: Einstieg oder SL unklar.
    Mindestens ein anderes Schild muss zur Skala passen, zum Weglassen zwei, denn Zahlen in einer Tabelle stehen irgendwo."""
    found = []  # (Nummer, Treffer, wichtig)
    for n, (t, conf, *_) in enumerate(boxes):
        for rx, main in ((ENTRY_RE, True), (SL_RE, True), (TP_RE, False), *((r, False) for r in TP_MORE)):
            if conf >= 0.6 and (m := rx.search(t)) and to_float(m[1]):
                found.append((n, m, main))
                break
    if len(found) < 2 or not (scale := price_scale(boxes)):
        return boxes, False
    k, start = scale

    def fits(raw, n):
        v, cut = to_float(raw), re.search(r"\.(\d+)$", raw)
        rounding = 0.55 * 10 ** -len(cut[1]) if cut else 0.55  # „0.0465“ kann auch 0,04645 sein
        return v is not None and abs(v - (k * boxes[n][3] + start)) < 0.015 * -k + rounding
    wrong = [f for f in found if not fits(f[1][1], f[0])]
    sure = len(found) - len(wrong)
    if not wrong or not sure:
        return boxes, False
    out, unclear = list(boxes), False
    for n, m, main in wrong:
        raw = m[1]
        if sure < 2 and k + start <= to_float(raw) <= start:
            continue  # nur ein Schild passt, vielleicht zufällig: dann nur Zahlen berichtigen, die gar nicht im Bild liegen können
        options = {s for i, c in enumerate(raw) if c.isdigit() for d in "0123456789" if d != c and fits(s := raw[:i] + d + raw[i + 1:], n)}
        t, *rest = boxes[n]
        if len(options) == 1:
            out[n] = (t[:m.start(1)] + options.pop() + t[m.end(1):], *rest)
        elif sure >= 2:
            out[n], unclear = ("", *rest), unclear or main
    return out, unclear


def join_targets(boxes) -> list:
    """Ziele lesbar machen: „TP147,412“ ohne Leerzeichen, und Kacheln nebeneinander mit „TP1“ oben und der Zahl darunter (TradeVector)."""
    out = list(boxes)
    entry = next((v for t, *_ in boxes if (m := ENTRY_RE.search(t)) and (v := to_float(m[1]))), None)
    for n, (t, *rest) in enumerate(boxes):
        if entry and (m := re.fullmatch(r"TP([1-4])([\d.,]{4,})", t)) and (v := to_float(m[2])) and abs(v - entry) / entry < 0.1 < abs((to_float(m[1] + m[2]) or 0) - entry) / entry:
            out[n] = (f"TP{m[1]} {m[2]}", *rest)
    tiles = []  # (Nummer der Box, Ziel, Zahl, Höhe der Schrift, Höhe der Zahl)
    for n, (t, conf, x, y) in enumerate(boxes):
        if conf >= 0.6 and re.fullmatch(r"TP[1-4]", t):
            below = min(((b - y, u) for u, c, a, b in boxes if c >= 0.6 and abs(a - x) < 0.02 and 0 < b - y < 0.05 and re.fullmatch(r"[\d.,]{4,}", u)), default=None)
            if below:
                tiles.append((n, t, below[1], y, y + below[0]))
    for n, t, number, y, low in tiles:  # mindestens zwei Kacheln in einer Reihe, sonst ist die Zahl darunter vielleicht etwas anderes
        if any(o != t and abs(y2 - y) < 0.01 and abs(low2 - low) < 0.01 for _, o, _, y2, low2 in tiles):
            out[n] = (f"{t} {number}", *boxes[n][1:])
            if not entry:  # über den Kacheln steht „BUY  47,320“: das ist der Einstieg
                sides = [b for a, c, _, b in boxes if c >= 0.6 and 0 < y - b < 0.06 and re.fullmatch(r"\W*(BUY|SELL|LONG|SHORT)\W*", a)]
                for k, (u, c, a, b) in enumerate(boxes):
                    if c >= 0.6 and re.fullmatch(r"[\d.,]{4,}", u) and abs(a - boxes[n][2]) < 0.15 and any(abs(b - s) < 0.01 for s in sides):
                        out[k] = (f"ENTRY {u}", c, a, b)
    return out


def interpret(boxes, symbol: str, aliases: list[str], art: str | None = None, sure: bool = False) -> ChartSignal | None:
    if not sure and not shows_symbol(boxes, aliases):
        return None
    boxes, unclear_level = check_digits(join_targets(boxes))
    if unclear_level:
        return None  # beim nächsten Bild noch einmal
    all_boxes, boxes = boxes, [b for b in boxes if b[1] >= 0.6]

    text = " ".join(t for t, *_ in boxes)
    if re.search(r"NOT\s*TRIGGERED", text):  # Plan steht im Chart, Einstieg aber noch nicht erreicht
        return None

    if re.search(r"\bCLOSED\s*AT\s*(STOP|SL|TP|TARGET|PROFIT|ENTRY|BREAK)", text):  # die Tafel zeigt noch den alten, beendeten Trade
        return None

    def level(rx):
        # nur eindeutige Werte: steht ein Level mehrfach verschieden im Bild, lieber nichts
        vals = {to_float(m.group(1)) for t, *_ in boxes if (m := rx.search(t))} - {None}
        if vals and max(vals) - min(vals) < 0.0003 * max(vals):  # 49,583 und 49,583.38 sind dasselbe
            return max(vals, key=lambda v: len(str(v)))
        return None

    entry, sl, tp = (None,) * 3 if art == "schild" else (level(ENTRY_RE), level(SL_RE), level(TP_RE))
    if entry is None and sl and tp and art != "schild":  # Tafel: links „Entry“, in derselben Zeile rechts die Zahl
        beside = {v for t, _, x, y in boxes if t.strip(" :") == "ENTRY" for u, _, x2, y2 in boxes
                  if 0 < x2 - x < 0.2 and abs(y2 - y) < 0.01 and (v := to_float(u) if re.fullmatch(r"[\d.,]+", u) else None)}
        if len(beside) == 1 and min(sl, tp) < min(beside) < max(sl, tp):
            entry = beside.pop()
    if entry is not None and tp is not None and abs(tp - entry) / entry > 0.1:
        tp = None  # Lesefehler
    spot = next(((x, y) for t, _, x, y in boxes if ENTRY_RE.search(t)), None)

    def targets():
        """TP1, TP2, ... solange jeder weiter weg liegt als der davor."""
        out, up = [tp] if tp else [], tp is not None and ref is not None and tp > (sl if ref == tp and sl else ref)
        for rx in TP_MORE:
            v = level(rx) if out else None
            if v is None or (v > out[-1]) != up or abs(v - out[-1]) / v > 0.1:
                break
            out.append(v)
        return out
    ref = entry if entry is not None else tp
    if sl is not None and ref is not None and sl != ref:
        direction = "short" if sl > ref else "long"
        lo, hi = sorted((sl, tp)) if tp is not None else (None, None)
        ordered = entry is None or tp is None or lo < entry < hi
        near = abs(sl - ref) / ref < 0.1  # 10 % Abstand wäre ein Lesefehler
        return ChartSignal(symbol, direction, "level", entry, sl, tp, tps=targets(), spot=spot) if ordered and near else None

    if entry is not None and tp is not None and entry != tp and abs(tp - entry) / entry < 0.1:
        # SL verdeckt: Richtung folgt auch aus der Lage von TP1. Ein Lesefehler würde sie umdrehen, deshalb muss sie
        # zu den Schildern passen, falls welche da sind
        signs = {"long" if m.group(1) in ("BUY", "LONG") else "short" for t, *_ in boxes if (m := LABEL_RE.match(t))}
        if signs and ("long" if tp > entry else "short") not in signs:
            return None
        return ChartSignal(symbol, "long" if tp > entry else "short", "level", entry, None, tp, tps=targets(), spot=spot)

    if art == "level":
        return None
    labels, unclear = [], []
    for t, conf, x, y in all_boxes:
        words = FRAGMENT_RE.findall(t)
        if not words or len(t) > 16:
            continue
        m = LABEL_RE.match(t)
        if m and len(words) == 1 and conf >= 0.6:
            labels.append((x, m.group(1), y))
        else:
            unclear.append(x)
    # "Long | Short" nebeneinander in einer Zeile ist eine Tabelle, kein Signal
    labels = [a for a in labels if not any(a[1] != b[1] and abs(a[2] - b[2]) < 0.02 and abs(a[0] - b[0]) < 0.2
                                           for b in labels)]
    if labels:
        x, word, y = max(labels)
        if any(u > x for u in unclear):  # neueres Schild nicht sicher lesbar -> kein altes Signal melden
            return None
        return ChartSignal(symbol, "long" if word in ("BUY", "LONG") else "short", "schild", position=round(x, 2), spot=(x, y))
    return None


def read_charts(img: np.ndarray, charts: list[str], aliases: dict[str, list[str]],
                bereiche: list[list[float]] | None = None, art: str | None = None,
                prices: dict[str, float] | None = None, zoom: float = 2.0) -> tuple[dict[str, ChartSignal | None], dict[str, dict]]:
    """Je Chart einen Bildteil lesen: bereiche = [[links, oben, rechts, unten], ...] als Anteil 0..1,
    ohne Angabe gleich breite Spalten. Mit prices (echte Kurse) wird geprüft, welcher Markt wirklich zu sehen ist.

    Rückgabe: Signale je Symbol und dazu {"tf": Zeitebene, "grund": warum kein Signal}."""
    out: dict[str, ChartSignal | None] = {}
    info: dict[str, dict] = {}
    n, (h, w) = len(charts), img.shape[:2]
    done: dict[tuple, list] = {}  # mehrere Märkte im selben Ausschnitt: nur einmal lesen
    for i, expected in enumerate(charts):
        x0, y0, x1, y1 = bereiche[i] if bereiche else (i / n, 0, (i + 1) / n, 1)
        part = img[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        z = zoom * 1311 / w
        if (key := (x0, y0, x1, y1)) not in done:
            done[key] = ocr_boxes(cv2.resize(part, None, fx=z, fy=z, interpolation=cv2.INTER_CUBIC))
        boxes = done[key]
        symbol, reason = expected, ""
        lag = clock_lag(boxes, time.time())
        if art == "liste":  # Trade-Liste eines Bots. Sie blättert oft, ein fehlender Markt heißt also nicht "geschlossen"
            pos = listed_position(boxes, {"XAUUSD": "GOLD|XAU", "XAGUSD": "SILVER|XAG"}[expected] if expected.startswith("XA") else expected.removesuffix("USD"),
                                  (prices or {}).get(expected))
            table = sum(conf >= 0.6 and bool(re.search(r"\b(LONG|SHORT|SHRT|BUY|SELL)\b", t)) for t, conf, *_ in boxes) >= 3
            pos = pos if table else None
            out[expected] = ChartSignal(expected, pos[0], "tabelle", *pos[1:]) if pos else None
            info[expected] = {"tf": None, "grund": "" if pos else "gerade nicht in der Liste" if table else "keine Liste erkennbar",
                              "leer": False}
            continue
        if art == "position":  # Tabelle des Streamers, der Chart daneben ist egal
            price = (prices or {}).get(expected)
            pos = open_position(boxes, expected.removesuffix("USD"), price)
            levels = (None, None)
            if pos:
                levels = terminal_levels(boxes, expected.removesuffix("USD"), *pos)
                if levels == (None, None):
                    levels = box_levels(part, boxes, *pos, price)
            out[expected] = ChartSignal(expected, pos[0], "tabelle", pos[1], *levels) if pos else None
            # Tabelle zu sehen, aber keine Zeile für diesen Markt: der Streamer hat gerade nichts offen
            text = " ".join(t for t, conf, *_ in boxes if conf >= 0.6)
            terminal = bool(re.search(r"FREE\s*MARG", text))  # MetaTrader: Markt steht auch in der Kursliste
            table = terminal or bool(re.search(r"\bENTRY\b", text))
            named = any(re.search(rf"(?<![A-Z]){expected.removesuffix('USD')}\W*(LONG|SHORT|BUY|SELL)?$", t) for t, *_ in boxes)
            info[expected] = {"tf": None, "grund": "" if pos else "keine offene Position" if table else "keine Tabelle erkennbar",
                              "leer": table and not pos and not (re.search(r"\b(BUY|SELL)\b", text) if terminal else named)}
            continue
        if art == "mt5chart":  # Mensch, der im MetaTrader handelt: die Position steht an der Linie im Chart
            pos, seen = chart_position(boxes, (prices or {}).get(expected))
            if pos:
                pos.symbol = expected
            out[expected], info[expected] = pos, {"tf": None, "uhr": lag, "leer": seen and not pos,
                                                  "grund": "" if pos else "keine offene Position" if seen else "MetaTrader gerade nicht oder mit anderem Markt zu sehen"}
            continue
        if prices:
            symbol = symbol_by_price(boxes, prices, aliases, expected)
            if symbol is None:
                out.setdefault(expected, None)
                info.setdefault(expected, {"tf": None, "grund": "kein Chart erkennbar (Werbung?)", "uhr": lag})
                continue
        if art == "pfeile" or art in SIGN_STYLES:
            arrows = (find_arrows(part) if art == "pfeile" else find_signs(part, art)) if shows_symbol(boxes, aliases[symbol]) else []
            sig = ChartSignal(symbol, arrows[-1][1], "pfeil", position=round(arrows[-1][0], 2), spot=(arrows[-1][0], None)) if arrows else None
        elif art in ("dreiecke", "punkte"):
            marks = find_marks(part, art) if prices or shows_symbol(boxes, aliases[symbol]) else []
            sig = None
            if marks and symbol == expected:
                mx, my, side = marks[-1]
                sig = ChartSignal(symbol, side, "pfeil", position=round(mx, 2), spot=(mx, my))
                if art == "punkte" and prices and (scale := price_scale(boxes)):  # der Punkt steht auf der Höhe des Stop-Loss
                    stop, now = scale[0] * my + scale[1], prices[symbol]
                    if (stop < now) == (side == "long") and abs(stop - now) / now < 0.04:
                        sig.sl = round(stop, 2)
        elif art == "bedingung":
            sign = condition_sign(boxes) if shows_symbol(boxes, aliases[symbol]) else None
            sig = ChartSignal(symbol, sign[1], "schild", position=round(sign[0], 2), spot=(sign[0], None)) if sign else None
        elif art and art.startswith("text:"):  # fester Satz im Bild, z. B. „Bot signal (4H): SHORT“. Das Muster steht in streams.yaml
            found = text_signal(boxes, art[5:]) if symbol == expected and (prices or shows_symbol(boxes, aliases[symbol])) else None  # der Kurs hat den Markt schon bestätigt
            sig = ChartSignal(symbol, found[0], "schild", position=round(found[1], 2), spot=found[1:]) if found else None
        elif art == "tabelle":
            side = table_position(boxes) if shows_symbol(boxes, aliases[symbol]) else None
            sig = ChartSignal(symbol, side, "tabelle") if side else None
        elif art == "preis":  # Stream ohne Marktnamen: der Kurs passt (symbol_by_price), und es steht kein anderer Markt da
            other = any(shows_symbol(boxes, a) for s, a in aliases.items() if s != symbol)
            sig = interpret(boxes, symbol, aliases[symbol], "level", sure=bool(prices) and not other)
            sig = sig if sig and sig.entry and sig.sl else None
        else:
            sig = interpret(boxes, symbol, aliases[symbol], art)
        tf = None if art and art.startswith("text:") else read_timeframe(boxes)  # der Satz hat seine feste Zeitebene, der Chart daneben darf wechseln
        if sig:
            sig.timeframe = tf
            levels = [v for v in (sig.entry, sig.sl, sig.tp) if v]
            if prices and any(abs(v - prices[symbol]) / prices[symbol] > 0.1 for v in levels):
                sig, reason = None, "Werte passen nicht zum Kurs"
            elif prices and sig.kind == "level" and tf in ("M1", "M3", "M5"):  # so kurz und trotzdem so weit weg: verlesene Ziffer
                far = [v for v in (sig.entry, sig.sl, sig.tp) if v and abs(v - prices[symbol]) / prices[symbol] > 0.04]
                sig.tps = [v for v in sig.tps if abs(v - prices[symbol]) / prices[symbol] <= 0.06]
                if far:
                    sig, reason = None, "Zahl unklar, wird noch einmal gelesen"
        else:
            reason = "kein Signal im Chart"
        if out.get(symbol) and sig and out[symbol].direction != sig.direction:
            sig, reason = None, "zwei Charts widersprechen sich"
        elif out.get(symbol) and not sig:
            continue
        if sig and sig.spot:  # vom Ausschnitt auf das ganze Bild umrechnen
            sig.spot = (x0 + sig.spot[0] * (x1 - x0), None if sig.spot[1] is None else y0 + sig.spot[1] * (y1 - y0))
        shown = shown_price(boxes, prices[symbol]) if prices else None
        out[symbol], info[symbol] = sig, {"tf": tf, "grund": reason, "uhr": lag, "teil": (part, boxes), "kurs": shown, "nah": bool(prices) and any(
            c >= 0.6 and (m := re.search(NUM, t)) and (v := to_float(m[1])) and abs(v - prices[symbol]) / prices[symbol] < 0.0025 for t, c, *_ in boxes)}
    return out, info

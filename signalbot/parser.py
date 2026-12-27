"""Regelbasierter Parser: OCR-Text -> Signal."""
from __future__ import annotations

import re

from .common import Signal

LONG_WORDS = r"\b(LONG|BUY|KAUF|KAUFEN|BULLISH)\b"
SHORT_WORDS = r"\b(SHORT|SELL|VERKAUF|VERKAUFEN|BEARISH)\b"
NUM = r"(\d[\d.,]*\d|\d)"

ENTRY_RE = re.compile(r"(?:\bENTRY\b|\bEINSTIEG\b|\bPRICE\b|@)\s*[:=]?\s*" + NUM)
SL_RE = re.compile(r"(?:\bSL\b|\bSTOP\s*LOSS\b|\bSTOP\b)\s*[:=]?\s*" + NUM)
TP_RE = re.compile(r"(?:\bTP\s*1?\b|\bTAKE\s*PROFIT\b|\bTARGET\b|\bZIEL\b)\s*[:=]?\s*" + NUM)


def to_float(s: str) -> float | None:
    """Versteht 2045.5, 2.045,50, 95,000, 95000 und 0,805."""
    s = s.strip(".,")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = s.replace(",", "") if len(tail) == 3 and head.strip("0") else head.replace(",", "") + "." + tail
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def _first(regex: re.Pattern, text: str) -> float | None:
    m = regex.search(text)
    return to_float(m.group(1)) if m else None


def _find_symbol(text: str, aliases: dict[str, list[str]]) -> str | None:
    for canonical, names in aliases.items():
        for name in sorted(names, key=len, reverse=True):
            if re.search(r"\b" + re.escape(name.upper()) + r"\b", text):
                return canonical
    return None


def parse(text: str, stream_id: str, aliases: dict[str, list[str]]) -> Signal | None:
    up = text.upper().replace("\n", " ")
    is_long = re.search(LONG_WORDS, up) is not None
    is_short = re.search(SHORT_WORDS, up) is not None
    if is_long == is_short:  # keines oder beides -> unklar
        return None
    symbol = _find_symbol(up, aliases)
    if not symbol:
        return None

    direction = "long" if is_long else "short"
    entry, sl, tp = _first(ENTRY_RE, up), _first(SL_RE, up), _first(TP_RE, up)

    # Plausibilität: falsche Seite -> Level verwerfen (häufig OCR-Fehler)
    if entry is not None:
        sign = 1 if direction == "long" else -1
        if sl is not None and sign * (entry - sl) <= 0:
            sl = None
        if tp is not None and sign * (tp - entry) <= 0:
            tp = None

    return Signal(stream_id=stream_id, symbol=symbol, direction=direction,
                  entry=entry, sl=sl, tp=tp, raw=text[:300])

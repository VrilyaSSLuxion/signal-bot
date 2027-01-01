"""Was im Titel eines Livestreams steht: Markt, Zeitebene, Ähnlichkeit."""
from __future__ import annotations

import re
from difflib import SequenceMatcher

MARKETS = {"BTC": r"BTC\w*|BITCOIN", "ETH": r"ETH\w*", "XAU": r"XAU\w*|GOLD", "XAG": r"XAG\w*|SILVER", "SOL": r"SOL|SOLUSD\w*|SOLANA", "XRP": r"XRP\w*|RIPPLE", "ADA": r"ADA|ADAUSD\w*|CARDANO",
           "DOGE": r"DOGE\w*", "FX": r"EUR\w*|GBP\w*|USDJPY|FOREX", "AKTIEN": r"NAS100|NASDAQ|SPY|TSLA|TESLA|NVDA|NVIDIA"}
NOISE = re.compile(r"\b(LIVE|TODAY|NOW|20\d\d|JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER|JAN|FEB|MAR|APR|JUN|JUL|AUG|SEP|OCT|NOV|DEC|\d{1,2}(ST|ND|RD|TH)?)\b")


def markets(title: str) -> set[str]:
    return {k for k, rx in MARKETS.items() if re.search(rf"\b(?:{rx})\b", title.upper())}


def frames(title: str) -> set[str]:
    """Zeitebenen im Titel: „5-Min“, „M5“ und „5 minute“ sind dasselbe."""
    t = title.upper()
    return ({f"M{n}" for n in re.findall(r"\b(\d{1,2})\s*-?\s*M(?:IN\w*)?\b", t)} | {f"M{n}" for n in re.findall(r"\bM(\d{1,2})\b", t)}
            | {f"H{n}" for n in re.findall(r"\b(\d)\s*-?\s*H(?:OURS?|R)?\b", t)} | {f"H{n}" for n in re.findall(r"\bH(\d)\b", t)})


def alike(a: str, b: str) -> float:
    a, b = (" ".join(re.findall(r"\w+", NOISE.sub(" ", t.upper()))) for t in (a, b))
    return SequenceMatcher(None, a, b).ratio()

"""Eigene Einstellungen des Nutzers für SL/TP und Tradegröße (Bedienfenster)."""
from __future__ import annotations

import re
import time

DEFAULTS = {
    "sl_tp": "stream",                               # stream (1:1, sonst bot) | bot | atr | prozent | mitte | eng | weit
    "tp_regel": "stream",                            # stream (so wie oben gewählt) | fest | mindestens (Chance-Risiko)
    "tp_teile": "drittel",                           # nennt der Stream TP1, TP2, TP3: so wird die Position aufgeteilt
    "ausgleich": False,                              # Kursunterschied zwischen Stream und Broker bei Einstieg, SL und TP ausgleichen
    "crv": 1.5,                                      # Chance-Risiko 1 : x, der TP liegt x-mal so weit weg wie der SL
    "ea_handeln": False,                             # Trades fremder Trading-Bots nachhandeln, sonst nur auf Papier messen
    "stumm": False,                                  # Streams mit schlechter Trefferquote von selbst nur auf Papier
    "melden": True,                                  # kleines Fenster bei jedem neuen Signal
    "atr": {"tf": "M15", "periode": 14, "sl": 1.5, "tp": 2.0},   # Abstand = Faktor x ATR
    "prozent": {"sl": 1.0, "tp": 1.5},               # Abstand in Prozent vom Kurs
    "groesse": "usd",                                # usd (fester Betrag) | risiko (Prozent) | lot
    "risiko_usd": 100.0,                             # so viel USD kostet ein Trade, wenn er den SL trifft
    "risiko": 0.5,                                   # Prozent des Kontos je Trade
    "lot": 0.01,
    # Lot je Markt: 1 Lot ist je Coin sehr verschieden groß, diese Werte bewegen alle rund 5000 USD
    "lots": {"BTCUSD": 0.1, "ETHUSD": 0.3, "XRPUSD": 0.06, "SOLUSD": 0.08, "ADAUSD": 0.04, "DOGEUSD": 0.1, "XAUUSD": 0.01, "XAGUSD": 0.02},
    "min_streams": 2,                                # 1 = jeder Stream handelt einzeln
    # Nach einem Verlust größer weitermachen, je Stream und Markt. ab = Zeitpunkt des Einschaltens, Älteres zählt nicht
    "martingale": {"an": False, "faktor": 1.5, "stufen": 3, "max_verlust": 2.0, "ab": 0.0},
    "mehrfach": False,                               # neues Signal auch handeln, wenn schon ein Trade offen ist
    "max_trades": 5,                                 # höchstens so viele Bot-Trades gleichzeitig
    "max_spread": 50,                                # Spread höchstens so viel Prozent vom SL-Abstand
    "spread_auto": True,                             # Spreadfilter mit den gemessenen Werten statt der eigenen
    # Eigener Spreadfilter je Markt in Punkten, so wie MetaTrader den Spread anzeigt. 0 = aus
    "spreads": {"BTCUSD": 2000, "ETHUSD": 0, "XRPUSD": 0, "SOLUSD": 0, "ADAUSD": 0, "DOGEUSD": 0, "XAUUSD": 33, "XAGUSD": 0},
    "zeit": {"an": False, "von": "10:00", "bis": "23:00"},   # nur in dieser Zeit neue Trades (Uhrzeit des PCs)
    "neustart": 12,                                  # alle x Stunden Programm und Streams frisch starten, 0 = nie
    "max_offen": 35,                                 # höchstens so viele Streams gleichzeitig, das Internet kann weniger erlauben
    "stall": 120,                                    # Sekunden ohne Bewegung, dann gilt ein Stream als eingefroren
    "durchschalten": False,                          # wartende Streams reihum kurz öffnen
    "fest": 2,                                       # so viele Streams bleiben beim Durchschalten immer offen, M1 zuerst
    "offline_min": 15,                               # Streams, die nicht live sind, so oft nachsehen (Minuten)
    "pruefen": 5,                                    # die anderen werden so oft geprüft (Minuten)
    "nachholen": 10,                                 # später entdeckte Signale so viele Minuten lang noch handeln
    "limit": "markt",                                # ist der Kurs schlechter als der Einstieg des Streams: Limit-Order dort
    "vorher": "markt",                               # Kurs noch nicht am Einstieg: gleich zum Marktpreis | stop = Stop-Order dort
    "kerzen": True,                                  # Kerzen im Bild mit den echten vergleichen, sonst zählen nur Uhr und Kurs
    "markt_bis": 30,                                 # bei "nah": bis so viel % des Weges zum TP1 noch zum Marktpreis
    "limit_min": 240,                                # so lange bleibt die Limit-Order liegen
    "magic": 251126,                                 # Hauptnummer
    "magic_stream": True,                            # Stream-Nummer zweistellig anhängen: 251126 + 03
}
TP_SPLITS = {"tp1": (1.0,), "drittel": (1 / 3, 1 / 3, 1 / 3), "70": (0.7, 0.15, 0.15), "50": (0.5, 0.3, 0.2)}
# (kleinster, größter) erlaubter Wert, für Bedienfenster und Bot
TP_RULES = ["stream", "fest", "mindestens"]
LIMITS = {"martingale.faktor": (1.1, 3), "martingale.stufen": (1, 20), "martingale.max_verlust": (0.1, 10), "crv": (0.2, 20), "atr.periode": (2, 200), "atr.sl": (0.1, 20), "atr.tp": (0.1, 50), "prozent.sl": (0.05, 20),
          "prozent.tp": (0.05, 50), "risiko": (0.05, 5), "risiko_usd": (1, 10_000), "spread": (0, 1_000_000), "neustart": (0, 168), "max_offen": (1, 60), "stall": (60, 900), "fest": (0, 20), "pruefen": (1, 120),
          "nachholen": (1, 120), "offline_min": (5, 240), "limit_min": (5, 1440), "markt_bis": (1, 95), "lot": (0.01, 10), "magic": (1, 9_999_999),
          "min_streams": (1, 9), "max_trades": (1, 50), "max_spread": (5, 100)}
TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1", "H4"]
MODES = ["stream", "bot", "atr", "prozent", "mitte", "eng", "weit"]


def _number(value, key: str, default):
    lo, hi = LIMITS[key]
    return value if isinstance(value, (int, float)) and lo <= value <= hi else default


def clean(s: dict) -> dict:
    """Unvollständige oder unsinnige Werte durch Standardwerte ersetzen."""
    d, out = DEFAULTS, {}
    out["sl_tp"] = s.get("sl_tp") if s.get("sl_tp") in MODES else d["sl_tp"]
    out["tp_regel"] = s.get("tp_regel") if s.get("tp_regel") in TP_RULES else d["tp_regel"]
    out["crv"] = _number(s.get("crv"), "crv", d["crv"])
    out["tp_teile"] = s.get("tp_teile") if s.get("tp_teile") in TP_SPLITS else d["tp_teile"]
    out["ausgleich"], out["spread_auto"] = s.get("ausgleich") is True, s.get("spread_auto") is not False
    out["ea_handeln"] = s.get("ea_handeln") is True
    out["stumm"] = s.get("stumm") is True
    out["melden"] = s.get("melden") is not False
    a, p = s.get("atr") or {}, s.get("prozent") or {}
    out["atr"] = {"tf": a.get("tf") if a.get("tf") in TIMEFRAMES else d["atr"]["tf"],
                  "periode": int(_number(a.get("periode"), "atr.periode", d["atr"]["periode"])),
                  "sl": _number(a.get("sl"), "atr.sl", d["atr"]["sl"]),
                  "tp": _number(a.get("tp"), "atr.tp", d["atr"]["tp"])}
    out["prozent"] = {k: _number(p.get(k), f"prozent.{k}", d["prozent"][k]) for k in ("sl", "tp")}
    m = s.get("martingale") or {}
    out["martingale"] = {"an": m.get("an") is True, "ab": m["ab"] if isinstance(m.get("ab"), (int, float)) else 0.0,
                         **{k: _number(m.get(k), f"martingale.{k}", d["martingale"][k]) for k in ("faktor", "stufen", "max_verlust")}}
    out["martingale"]["stufen"] = int(out["martingale"]["stufen"])
    out["groesse"] = s.get("groesse") if s.get("groesse") in ("usd", "risiko", "lot") else d["groesse"]
    out["risiko"] = _number(s.get("risiko"), "risiko", d["risiko"])
    out["risiko_usd"] = _number(s.get("risiko_usd"), "risiko_usd", d["risiko_usd"])
    spreads, z = s.get("spreads") or {}, s.get("zeit") or {}
    out["spreads"] = {k: int(_number(spreads.get(k), "spread", v)) for k, v in d["spreads"].items()}
    out["zeit"] = {"an": z.get("an") is True, **{k: clock(z.get(k)) or d["zeit"][k] for k in ("von", "bis")}}
    for k in ("neustart", "max_offen", "stall", "nachholen", "limit_min", "fest", "pruefen", "markt_bis", "offline_min"):
        out[k] = int(_number(s.get(k), k, d[k]))
    out["durchschalten"], way = s.get("durchschalten") is True, s.get("limit")
    out["limit"] = way if way in ("limit", "markt", "nah") else "limit" if way is True else "markt"  # bis V3.1 ein Haken
    out["vorher"], out["kerzen"] = "stop" if s.get("vorher") == "stop" else "markt", s.get("kerzen") is not False
    out["lot"] = _number(s.get("lot"), "lot", d["lot"])
    lots = s.get("lots") or {"BTCUSD": out["lot"]}  # frühere Einstellung: ein Lot-Wert, damals nur Bitcoin
    out["lots"] = {k: _number(lots.get(k), "lot", v) for k, v in d["lots"].items()}
    for k in ("min_streams", "max_trades", "max_spread"):
        out[k] = int(_number(s.get(k), k, d[k]))
    out["magic"] = int(_number(s.get("magic"), "magic", d["magic"]))
    out["mehrfach"] = s.get("mehrfach") is True
    out["magic_stream"] = s.get("magic_stream") is not False
    return out


def clock(text) -> str | None:
    """Uhrzeit aus der Eingabe: 9, 9:30, 9.30 oder 09:30 -> 09:30. Sonst None."""
    m = re.fullmatch(r"\s*(\d{1,2})(?:[:.](\d{2}))?\s*(?:uhr)?\s*", str(text or "").lower())
    h, minute = (int(m[1]), int(m[2] or 0)) if m else (99, 0)
    if h == 24 and minute == 0:
        h = 0
    return f"{h:02}:{minute:02}" if h < 24 and minute < 60 else None


def in_hours(s: dict, now: float | None = None) -> bool:
    """Darf jetzt gehandelt werden? 22:00 bis 06:00 geht über Mitternacht, gleiche Zeiten = rund um die Uhr."""
    z, t = s["zeit"], time.strftime("%H:%M", time.localtime(now))
    if not z["an"] or z["von"] == z["bis"]:
        return True
    return z["von"] <= t < z["bis"] if z["von"] < z["bis"] else t >= z["von"] or t < z["bis"]


def coin(symbol: str) -> str:
    return "XAU (Gold)" if symbol.startswith("XAU") else "XAG (Silber)" if symbol.startswith("XAG") else symbol.removesuffix("USD")


def market_group(symbol: str) -> str:
    """Gold und Silber laufen beim Broker wie Währungspaare, der Rest sind Coins."""
    return "forex" if symbol.startswith(("XAU", "XAG")) else "krypto"


def fmt(v: float | None) -> str:
    """Kurs mit so vielen Stellen, wie der Coin braucht: 49 565.48, 60.284, 0.04932."""
    if not v:
        return "–"
    return f"{v:,.{2 if v >= 100 else 3 if v >= 10 else 4 if v >= 1 else 5}f}".replace(",", " ")


def with_ratio(s: dict, direction: str, price: float, sl: float, tp: float) -> float:
    """Take-Profit nach der Chance-Risiko-Einstellung: fest = genau 1 : crv, mindestens = nur weiter weg, nie näher."""
    if s["tp_regel"] == "stream":
        return tp
    wanted = s["crv"] * abs(price - sl)
    if s["tp_regel"] == "mindestens":
        wanted = max(wanted, abs(tp - price))
    return price + (wanted if direction == "long" else -wanted)


def shares(s: dict, n: int) -> list[float]:
    """Anteile für n Take-Profits, zusammen 1."""
    part = TP_SPLITS[s["tp_teile"]][:n]
    return [x / sum(part) for x in part]


def chain(symbol: str, streams: list[str]) -> tuple[str, str]:
    """Wessen Verluste zusammen zählen: jeder Stream je Markt für sich, gemeinsame Signale je Markt zusammen."""
    return symbol, streams[0] if len(streams) == 1 else "gemeinsam"


def next_ladder(s: dict, closed: list[dict], active: list[dict], symbol: str, streams: list[str]) -> tuple[int, int]:
    """(Leiter, Stufe) für den nächsten Trade. Stufe 0 = normale Größe, angezeigt wird sie als Stufe 1.

    Jeder Trade gehört zu einer Leiter. Läuft auf einer Leiter noch ein Trade, fängt ein neues Signal auf einer anderen an.
    Hat eine freie Leiter zuletzt verloren, geht es dort eine Stufe höher weiter. Nach Gewinn oder letzter Stufe wieder 0."""
    m, me = s["martingale"], chain(symbol, streams)
    busy = {t.get("leiter", 1) for t in active if chain(t["symbol"], t["streams"]) == me}
    free = next(n for n in range(1, len(busy) + 2) if n not in busy)
    if not m["an"]:
        return free, 0
    last: dict[int, dict] = {}
    for t in closed:
        n = t.get("leiter", 1)
        if n not in busy and t["ts"] >= m["ab"] and chain(t["symbol"], t["streams"]) == me and (
                n not in last or t["closed_ts"] >= last[n]["closed_ts"]):
            last[n] = t
    for n, t in sorted(last.items()):
        step = t.get("stufe", 0) + (t["pnl"] < 0) if t["pnl"] <= 0 else 0
        if 0 < step <= m["stufen"]:
            return n, step
    return free, 0


def martingale_step(s: dict, closed: list[dict], symbol: str, streams: list[str]) -> int:
    return next_ladder(s, closed, [], symbol, streams)[1]


def trade_magic(s: dict, stream_nr: int) -> int:
    return s["magic"] * 100 + stream_nr if s["magic_stream"] else s["magic"]


def is_own(s: dict, magic: int) -> bool:
    return magic == s["magic"] or magic // 100 == s["magic"]


def own_variants(s: dict, direction: str, price: float, atr: float | None) -> dict[str, tuple[str, float, float]]:
    """{"atr"|"prozent": (Name mit Werten, SL, TP)}. atr gehört zur Zeitebene und Periode aus s["atr"]."""
    sign = 1 if direction == "long" else -1
    p, a = s["prozent"], s["atr"]
    out = {"prozent": (f"{p['sl']}%/{p['tp']}%", price * (1 - sign * p["sl"] / 100), price * (1 + sign * p["tp"] / 100))}
    if atr:
        out["atr"] = (f"ATR {a['tf']} {a['periode']} {a['sl']}/{a['tp']}",
                      price - sign * a["sl"] * atr, price + sign * a["tp"] * atr)
    return out

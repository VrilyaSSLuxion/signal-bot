"""Gemeinsame Datentypen, Konfiguration und Zustandsdateien."""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from .levels import clean

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "state"
STATE_DIR.mkdir(exist_ok=True)
VERSION = "V5.1.1"
RESTART_CODE = 42            # damit bittet der Bot um einen frischen Neustart

PAUSE_FILE = STATE_DIR / "PAUSED"
STATUS_FILE = STATE_DIR / "status.json"
SIGNALS_LOG = STATE_DIR / "signals.jsonl"
LEARNER_FILE = STATE_DIR / "learner.json"
TRADES_FILE = STATE_DIR / "trades.json"
WIDTHS_FILE = STATE_DIR / "spalten.json"          # Spaltenbreiten, die der Nutzer mit der Maus gezogen hat
HISTORY_FILE = STATE_DIR / "verlauf_alt.jsonl"   # ältere fertige Einträge des Verlaufs, für die Auswertung
NET_FILE = STATE_DIR / "netz.json"            # höchste gemessene Geschwindigkeit je Stunde
SWITCH_FILE = STATE_DIR / "schalter.json"   # vom Bedienfenster geschrieben, gilt vor config.yaml
STOP_FILE = STATE_DIR / "STOP"
ROUNDS_FILE = STATE_DIR / "runden.json"
FRESH_FILE = STATE_DIR / "NEUSTART"          # Knopf im Bedienfenster: Programm samt Streams frisch starten
RELOAD_FILE = STATE_DIR / "neu_laden.json"   # vom Bedienfenster: [Stream-Nummern] oder ["alle"]
PREVIEW_DIR = STATE_DIR / "vorschau"         # Miniaturbilder, nur solange das Bedienfenster sie anfordert
PREVIEW_FILE = STATE_DIR / "vorschau.json"   # {"ts": Anforderung, "gross": Stream-Nummer oder null}
SPREAD_FILE = STATE_DIR / "spread.json"      # normaler Spread je Markt, schreibt signalbot.spread
QUALITY_FILE = STATE_DIR / "qualitaet.json"  # welchem Stream 480p reicht
PICTURE_DIR = STATE_DIR / "bilder"           # Screenshot zu jedem neuen Signal
MESSAGE_FILE = STATE_DIR / "meldungen.jsonl"   # alle Meldungen und Signale, zum Nachlesen
SHARP_FILE = STATE_DIR / "scharf.json"      # Wunsch aus dem Bedienfenster: {"ts", "nr", "bild"} noch einmal in 1080p
ORDER_DIR = STATE_DIR / "auftraege"          # Klick auf „In MT5“ im Bedienfenster: ein Auftrag je Datei
WATCH_LOG = STATE_DIR / "lesbar.jsonl"      # wann welcher Stream lesbar war, für den Backtest


@dataclass
class Signal:
    stream_id: str
    symbol: str
    direction: str  # "long" | "short"
    entry: float | None = None
    sl: float | None = None
    tp: float | None = None
    raw: str = ""
    ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


def load_config(path: Path | None = None) -> dict:
    with open(path or ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _patient(action, seconds: float = 3.0):
    """Bot und Bedienfenster benutzen dieselben Dateien. Windows sperrt sie dabei kurz: warten und noch einmal."""
    end = time.time() + seconds
    while True:
        try:
            return action()
        except PermissionError:
            if time.time() > end:
                raise
            time.sleep(0.02)


def read_json(path: Path, default):
    try:
        return json.loads(_patient(lambda: path.read_text(encoding="utf-8")))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    text = json.dumps(data, indent=2, ensure_ascii=False)
    _patient(lambda: tmp.write_text(text, encoding="utf-8"))
    _patient(lambda: tmp.replace(path))


def load_switches(cfg: dict) -> dict:
    s = read_json(SWITCH_FILE, {})
    return {"handeln": s.get("handeln", cfg["trading"]["enabled"]) is True,
            "fensterschutz": s.get("fensterschutz", True) is not False,
            "sichtbar": s.get("sichtbar") is True,
            "symbole": s.get("symbole") or cfg["watch"]["symbols"],
            **clean({"sl_tp": cfg["trading"]["sl_tp"], **s})}


def append_jsonl(path: Path, record: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def setup_logging() -> logging.Logger:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(STATE_DIR / "bot.log", encoding="utf-8")],
    )
    return logging.getLogger("signalbot")

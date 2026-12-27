"""MCP-Server: gibt Claude Lese- und Steuerzugriff auf den Signal-Bot.

Bewusst ohne Order-Tool – Trades setzt nur der Bot selbst (deterministisch, nur Demo).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from mcp.server.mcpserver import MCPServer as FastMCP  # mcp >= 2
except ImportError:
    from mcp.server.fastmcp import FastMCP  # mcp 1.x

from signalbot.common import (LEARNER_FILE, PAUSE_FILE, SIGNALS_LOG, STATUS_FILE, TRADES_FILE,  # noqa: E402
                              load_config, load_switches, read_json)
from signalbot.levels import is_own  # noqa: E402

mcp = FastMCP("signalbot")


def _mt5():
    import MetaTrader5 as mt5
    path = load_config().get("mt5", {}).get("path")
    if not (mt5.initialize(path) if path else mt5.initialize()):
        raise RuntimeError(f"MT5 nicht erreichbar: {mt5.last_error()}")
    return mt5


@mcp.tool()
def account_status() -> dict:
    """Kontostand, Equity und ob das MT5-Konto ein Demo-Konto ist."""
    mt5 = _mt5()
    a = mt5.account_info()
    return {"login": a.login, "server": a.server, "demo": a.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO,
            "balance": a.balance, "equity": a.equity, "currency": a.currency,
            "bot_status": read_json(STATUS_FILE, {})}


@mcp.tool()
def open_positions() -> list[dict]:
    """Offene Positionen des Bots (per Magic Number)."""
    mt5 = _mt5()
    switches = load_switches(load_config())
    return [{"ticket": p.ticket, "magic": p.magic, "symbol": p.symbol, "type": "long" if p.type == 0 else "short",
             "volume": p.volume, "open": p.price_open, "sl": p.sl, "tp": p.tp, "profit": p.profit}
            for p in (mt5.positions_get() or []) if is_own(switches, p.magic)]


@mcp.tool()
def recent_signals(limit: int = 30) -> list[dict]:
    """Die letzten erkannten Einzelsignale aus den Streams (inkl. OCR-Rohtext)."""
    if not SIGNALS_LOG.exists():
        return []
    lines = SIGNALS_LOG.read_text(encoding="utf-8").splitlines()[-limit:]
    return [json.loads(line) for line in lines]


@mcp.tool()
def stream_stats() -> dict:
    """Gelernte Qualität je Stream (Beta-Verteilung, Gewicht, Stichproben)."""
    streams = read_json(LEARNER_FILE, {}).get("streams", {})
    return {sid: {**s, "weight": round(s["a"] / (s["a"] + s["b"]), 3)} for sid, s in streams.items()}


@mcp.tool()
def sltp_stats() -> dict:
    """Ergebnis je SL/TP-Kombination (ATR-Multiplikator x Chance-Risiko) in R-Vielfachen, plus Trade-Historie."""
    sltp = read_json(LEARNER_FILE, {}).get("sltp", {})
    ranked = {sym: sorted(({"arm": a, "trades": s["n"], "avg_R": round(s["mean"], 3)}
                           for a, s in arms.items() if s["n"]), key=lambda x: -x["avg_R"])
              for sym, arms in sltp.items()}
    closed = read_json(TRADES_FILE, {}).get("closed", [])
    total_r = sum(t.get("R", 0) for t in closed)
    return {"arms": ranked, "closed_trades": len(closed), "total_R": round(total_r, 2),
            "last_trades": closed[-10:]}


@mcp.tool()
def pause_bot() -> str:
    """Stoppt neue Trades (Beobachten und Lernen laufen weiter)."""
    PAUSE_FILE.touch()
    return "Bot pausiert – keine neuen Trades."


@mcp.tool()
def resume_bot() -> str:
    """Hebt die Pause auf."""
    PAUSE_FILE.unlink(missing_ok=True)
    return "Bot handelt wieder (nur Demo)."


if __name__ == "__main__":
    mcp.run()

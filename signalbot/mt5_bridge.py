"""MetaTrader-5-Anbindung. Handelt AUSSCHLIESSLICH auf Demo-Konten."""
from __future__ import annotations

import math
import time

import MetaTrader5 as mt5

TIMEFRAMES = {"M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15,
              "M30": mt5.TIMEFRAME_M30,
              "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4}


class NotDemoAccount(RuntimeError):
    pass


def connect(cfg: dict) -> None:
    path = cfg.get("mt5", {}).get("path")
    if not (mt5.initialize(path) if path else mt5.initialize()):
        raise RuntimeError(f"MT5 initialize fehlgeschlagen: {mt5.last_error()}")
    acc = mt5.account_info()
    if acc is None:
        raise RuntimeError("Kein Konto im MT5-Terminal eingeloggt.")
    if acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        mt5.shutdown()
        raise NotDemoAccount(f"Konto {acc.login} ist KEIN Demo-Konto – Bot verweigert den Start.")


def ensure_demo() -> None:
    acc = mt5.account_info()
    if acc is None or acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        raise NotDemoAccount("Konto ist nicht (mehr) Demo – keine Order.")


def mid_price(symbol: str) -> float | None:
    mt5.symbol_select(symbol, True)
    t = mt5.symbol_info_tick(symbol)
    return (t.bid + t.ask) / 2 if t else None


def bid_ask(symbol: str) -> tuple[float, float] | None:
    mt5.symbol_select(symbol, True)
    t = mt5.symbol_info_tick(symbol)
    return (t.bid, t.ask) if t and t.bid and t.ask else None


def server_time(symbol: str) -> int | None:
    """Zeit des letzten Kurses in Serverzeit, so wie MT5 sie in Kerzen und Charts verwendet."""
    t = mt5.symbol_info_tick(symbol)
    return t.time if t else None


def account() -> dict:
    a = mt5.account_info()
    return {"login": a.login, "guthaben": a.balance, "equity": a.equity, "waehrung": a.currency} if a else {}


def common_files() -> str:
    return mt5.terminal_info().commondata_path + "/Files"


def closed_markets(symbols) -> set[str]:
    """Symbole, deren letzter Kurs über 30 Minuten hinter dem neuesten liegt (Wochenende, Feiertag)."""
    times = {}
    for s in symbols:
        mt5.symbol_select(s, True)
        t = mt5.symbol_info_tick(s)
        times[s] = t.time if t else 0
    newest = max(times.values(), default=0)
    return {s for s, t in times.items() if newest - t > 1800}


def atr(symbol: str, period: int, timeframe: str) -> float | None:
    rates = mt5.copy_rates_from_pos(symbol, TIMEFRAMES[timeframe], 0, period + 1)
    if rates is None or len(rates) < period + 1:
        return None
    trs = []
    for i in range(1, len(rates)):
        h, l, pc = rates[i]["high"], rates[i]["low"], rates[i - 1]["close"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs) / len(trs)


def candles(symbol: str, timeframe: str, count: int):
    """(Hoch, Tief) der letzten Kerzen, die neueste zuletzt. None, wenn MT5 nicht genug hat."""
    r = mt5.copy_rates_from_pos(symbol, TIMEFRAMES[timeframe], 0, count) if timeframe in TIMEFRAMES else None
    return None if r is None or len(r) < count else [(float(x["high"]), float(x["low"])) for x in r]


def positions() -> list:
    return list(mt5.positions_get() or [])


def foreign_use(own) -> bool:
    """Benutzt ein anderer EA in den letzten 30 Tagen unsere Magic Number? own(magic) -> bool"""
    now = time.time()
    deals = mt5.history_deals_get(int(now) - 30 * 86400, int(now) + 86400) or []
    return any(own(d.magic) and d.entry == mt5.DEAL_ENTRY_IN and not d.comment.startswith("SignalBot") for d in deals)


def _lot(info, lot: float) -> float:
    vol = math.floor(lot / info.volume_step + 1e-9) * info.volume_step
    return round(min(vol, info.volume_max), 8) if vol >= info.volume_min else 0.0


def size(symbol: str, sl_distance: float, risk_frac: float, lot: float | None) -> dict:
    """Lotgröße und Verlust beim SL. lot = feste Größe, sonst nach Risiko. volume 0 = zu klein für das Mindestlot."""
    info, equity = mt5.symbol_info(symbol), mt5.account_info().equity
    volume = _lot(info, lot) if lot else _volume_for_risk(info, sl_distance, equity * risk_frac)
    per_lot = sl_distance / info.trade_tick_size * info.trade_tick_value
    return {"wert": volume * info.trade_contract_size * info.bid, "volume": volume, "verlust": per_lot * volume, "min_lot": info.volume_min,
            "verlust_min_lot": per_lot * info.volume_min, "equity": equity}


def split(symbol: str, volume: float, shares: list[float]) -> list[float]:
    """Lot auf mehrere Take-Profits verteilen. Was nicht aufgeht, kommt zu TP1. Zu kleine Teile fallen weg."""
    info = mt5.symbol_info(symbol)
    parts = [_lot(info, volume * x) for x in shares]
    parts[0] = _lot(info, volume - sum(parts[1:]))
    return parts


def _volume_for_risk(info, sl_distance: float, risk_money: float) -> float:
    loss_per_lot = sl_distance / info.trade_tick_size * info.trade_tick_value
    if loss_per_lot <= 0:
        return 0.0
    raw = risk_money / loss_per_lot
    vol = math.floor(raw / info.volume_step) * info.volume_step
    return round(min(vol, info.volume_max), 8) if vol >= info.volume_min else 0.0


def _filling(info) -> int:
    if info.filling_mode & 1:
        return mt5.ORDER_FILLING_FOK
    if info.filling_mode & 2:
        return mt5.ORDER_FILLING_IOC
    return mt5.ORDER_FILLING_RETURN


def spread_points(symbol: str) -> int:
    """Spread in Punkten, so wie ihn MetaTrader anzeigt."""
    info, q = mt5.symbol_info(symbol), bid_ask(symbol)
    return round((q[1] - q[0]) / info.point) if info and q else 0


def touched(symbol: str, seconds: float, direction: str, sl: float, tp: float) -> str:
    """Hat der Kurs in den letzten Sekunden schon SL oder TP erreicht? "SL", "TP" oder leer."""
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1, 0, min(int(seconds // 60) + 2, 1500))
    if rates is None or not len(rates):
        return ""
    low, high = float(rates["low"].min()), float(rates["high"].max())
    if (low <= sl) if direction == "long" else (high >= sl):
        return "SL"
    return "TP" if ((high >= tp) if direction == "long" else (low <= tp)) else ""


def place_limit(symbol: str, direction: str, price: float, sl: float, tp: float, risk_frac: float, magic: int,
                comment: str, lot: float | None, minutes: int, stop: bool = False) -> dict:
    """Limit- oder Stop-Order mit Ablaufzeit. {"order": Nummer, "volume": v, "price": p, "risk_money": x} oder {"error": ...}."""
    ensure_demo()
    info, tick = mt5.symbol_info(symbol), mt5.symbol_info_tick(symbol)
    if info is None or tick is None:
        return {"error": f"Symbol {symbol} nicht verfügbar"}
    price, s = round(price, info.digits), size(symbol, abs(price - sl), risk_frac, lot)
    long_, name = direction == "long", "Stop-Order" if stop else "Limit-Order"
    kind = ((mt5.ORDER_TYPE_BUY_STOP if long_ else mt5.ORDER_TYPE_SELL_STOP) if stop else
            (mt5.ORDER_TYPE_BUY_LIMIT if long_ else mt5.ORDER_TYPE_SELL_LIMIT))
    near = info.trade_stops_level * info.point  # so weit muss die Order beim Broker mindestens vom Kurs weg sein
    if abs(price - (tick.ask if long_ else tick.bid)) < near:
        return {"error": f"{name}: zu nah am Kurs, der Broker verlangt {near:g} Abstand"}
    if s["volume"] <= 0:
        return {"error": f"Risiko zu klein für {s['min_lot']} Lot (wären {s['verlust_min_lot']:.2f})"}
    res = mt5.order_send({
        "action": mt5.TRADE_ACTION_PENDING, "symbol": symbol, "volume": s["volume"],
        "type": kind,
        "price": price, "sl": round(sl, info.digits), "tp": round(tp, info.digits), "magic": magic, "comment": comment[:31],
        "type_time": mt5.ORDER_TIME_SPECIFIED, "expiration": int(tick.time + minutes * 60),
        "type_filling": mt5.ORDER_FILLING_RETURN})
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        return {"error": f"{name}: {getattr(res, 'retcode', None)} {getattr(res, 'comment', mt5.last_error())}"}
    return {"order": res.order, "volume": s["volume"], "price": price, "risk_money": s["verlust"]}


def order_state(ticket: int) -> tuple[str, int, float]:
    """(wartet | offen | weg | unklar, Positionsnummer, Einstiegskurs) einer wartenden Order."""
    if mt5.orders_get(ticket=ticket):
        return "wartet", 0, 0.0
    done = mt5.history_orders_get(ticket=ticket)
    if not done:
        return "unklar", 0, 0.0  # Verlauf noch nicht geladen oder Verbindung weg: später noch einmal fragen
    if done[0].state != mt5.ORDER_STATE_FILLED:
        return "weg", 0, 0.0
    deals = mt5.history_deals_get(position=done[0].position_id) or []
    entry = next((d.price for d in deals if d.entry == mt5.DEAL_ENTRY_IN), done[0].price_open)
    return "offen", done[0].position_id, entry


def cancel_order(ticket: int) -> None:
    mt5.order_send({"action": mt5.TRADE_ACTION_REMOVE, "order": ticket})


def place_market(symbol: str, direction: str, sl: float, tp: float, risk_frac: float,
                 magic: int, deviation: int, comment: str, lot: float | None = None) -> dict:
    """Gibt {"position": id, "risk_money": x, "volume": v, "price": p} zurück oder {"error": ...}."""
    ensure_demo()
    info = mt5.symbol_info(symbol)
    tick = mt5.symbol_info_tick(symbol)
    if info is None or tick is None:
        return {"error": f"Symbol {symbol} nicht verfügbar"}
    price = tick.ask if direction == "long" else tick.bid
    s = size(symbol, abs(price - sl), risk_frac, lot)
    volume = s["volume"]
    if volume <= 0:
        return {"error": f"Konto zu klein: schon {s['min_lot']} Lot riskiert {s['verlust_min_lot']:.2f}, "
                         f"erlaubt sind {s['equity'] * risk_frac:.2f}"}
    req = {
        "action": mt5.TRADE_ACTION_DEAL, "symbol": symbol, "volume": volume,
        "type": mt5.ORDER_TYPE_BUY if direction == "long" else mt5.ORDER_TYPE_SELL,
        "price": price, "sl": round(sl, info.digits), "tp": round(tp, info.digits),
        "deviation": deviation, "magic": magic, "comment": comment[:31],
        "type_time": mt5.ORDER_TIME_GTC, "type_filling": _filling(info),
    }
    res = mt5.order_send(req)
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        return {"error": f"order_send: {getattr(res, 'retcode', None)} {getattr(res, 'comment', mt5.last_error())}"}
    actual_risk = abs(res.price - sl) / info.trade_tick_size * info.trade_tick_value * volume
    return {"position": res.order, "risk_money": actual_risk, "volume": volume, "price": res.price}


def closed_result(position_id: int) -> dict | None:
    """Netto-Ergebnis einer geschlossenen Position, sonst None (noch offen)."""
    if mt5.positions_get(ticket=position_id):
        return None
    deals = mt5.history_deals_get(position=position_id)
    out = [d for d in deals or [] if d.entry == mt5.DEAL_ENTRY_OUT]
    if not out:
        return None
    last = out[-1]
    tick = mt5.symbol_info_tick(last.symbol)
    offset = round((tick.time - time.time()) / 3600) * 3600 if tick else 0  # Serverzeit -> PC-Zeit
    reason = {mt5.DEAL_REASON_SL: "SL", mt5.DEAL_REASON_TP: "TP"}.get(last.reason, "geschlossen")
    return {"pnl": sum(d.profit + d.commission + d.swap for d in deals), "preis": last.price,
            "ts": last.time - offset, "grund": reason}

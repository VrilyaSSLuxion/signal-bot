"""Erklärungen zu allen Funktionen. Rundgang und Hilfe benutzen dieselben Texte, damit sie sich nie widersprechen."""
from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from typing import Callable

from .stil import AMBER, BG, CARD, DIM, FONT, GOLD, GREEN, LINE, RED, TEXT


@dataclass(frozen=True)
class Topic:
    key: str
    group: str
    title: str
    text: str
    tab: str = ""                                   # Reiter, der dafür vorn sein muss
    find: Callable | None = None                    # Panel -> Widgets, auf die der Rundgang zeigt
    now: Callable | None = None                     # Panel -> was gerade eingestellt ist
    art: Callable | None = None                     # (Canvas, Panel) -> kleine Zeichnung
    short: bool = False                             # gehört auch zum kurzen Rundgang


# ---------- Felder im Bedienfenster finden ----------
def page(p, title: str):
    """Die Seite zu einem Reiter, bei den Einstellungen oder unten bei den Trades."""
    for book in (p.tabs, p.trade_tabs):
        for name in book.tabs():
            if book.tab(name, "text") == title:
                return book, p.root.nametowidget(name)
    raise KeyError(title)


def row(tab: str, *texts: str) -> Callable:
    """Alle Felder der Zeilen, deren Beschriftung mit einem der Texte beginnt."""
    def search(w, text):
        for c in w.winfo_children():
            if isinstance(c, (tk.Label, tk.Checkbutton)) and str(c["text"]).strip().startswith(text):
                return c
            if (hit := search(c, text)) is not None:
                return hit
        return None

    def find(p) -> list:
        out = []
        for text in texts:
            w = search(page(p, tab)[1], text)
            if w is None:
                continue
            wide = w.winfo_manager() == "grid" and getattr(w.master, "wide", False)
            out += w.master.grid_slaves(row=w.grid_info()["row"]) if wide else [w]
        return out
    return find


def whole(tab: str) -> Callable:
    return lambda p: [page(p, tab)[1]]


def part(key: str) -> Callable:
    """Ein ganzer Bereich mit Kopfzeile."""
    return lambda p: [p.sections[key]["inhalt"].master]


def yes(var) -> str:
    return "AN" if var.get() else "AUS"


# ---------- Zeichnungen, alle 440 x 118 ----------
def _level(c, y: int, text: str, color: str, x1: int = 8, x2: int = 300, dash=()) -> None:
    c.create_line(x1, y, x2, y, fill=color, width=2, dash=dash)
    c.create_text(x2 + 6, y, anchor="w", text=text, fill=color, font=(FONT, 9, "bold"))


def draw_late(c, mode: str, share: float = 30) -> None:
    """Der Kurs ist schon über den Einstieg hinaus: was macht der Bot?"""
    _level(c, 14, "Take-Profit 1", GREEN)
    _level(c, 78, "Einstieg im Stream", GOLD)
    c.create_line(8, 92, 40, 84, 70, 78, 100, 62, 130, 50, fill=TEXT, width=2, smooth=True)
    c.create_oval(125, 45, 135, 55, fill=AMBER, outline="")
    c.create_text(130, 34, text="Kurs jetzt", fill=AMBER, font=(FONT, 9, "bold"))
    if mode == "nah":
        edge = round(78 - 64 * share / 100)
        c.create_rectangle(8, edge, 300, 77, fill="#1d3a2c", outline="")
        _level(c, 78, "Einstieg im Stream", GOLD)
        c.create_line(8, 92, 40, 84, 70, 78, 100, 62, 130, 50, fill=TEXT, width=2, smooth=True)
        c.create_oval(125, 45, 135, 55, fill=AMBER, outline="")
        c.create_line(8, edge, 300, edge, fill=GREEN, dash=(3, 3))
        c.create_text(306, edge, anchor="w", text=f"Grenze {share:g} % des Weges", fill=GREEN, font=(FONT, 9))
        c.create_text(8, 106, anchor="w", text="Im grünen Feld sofort kaufen, darüber als Limit-Order warten.", fill=TEXT, font=(FONT, 9))
    elif mode == "markt":
        c.create_line(130, 50, 170, 44, 215, 30, 260, 16, fill=GREEN, width=2, smooth=True, arrow="last")
        c.create_text(8, 106, anchor="w", text="Kauft sofort beim Punkt. Immer dabei, aber teurer als im Stream.", fill=TEXT, font=(FONT, 9))
    else:
        c.create_line(130, 50, 165, 60, 190, 78, fill=DIM, width=2, smooth=True, dash=(4, 3))
        c.create_oval(185, 73, 195, 83, fill=GREEN, outline="")
        c.create_line(190, 78, 225, 56, 265, 18, fill=GREEN, width=2, smooth=True, arrow="last")
        c.create_text(8, 106, anchor="w", text="Wartet, bis der Kurs zurückkommt. Kommt er nicht, gibt es keinen Trade.", fill=TEXT, font=(FONT, 9))


def draw_goals(c, parts: tuple = (1 / 3, 1 / 3, 1 / 3)) -> None:
    shares = [*parts, 0, 0][:3]
    for y, n, x in zip((46, 29, 12), (1, 2, 3), shares):
        _level(c, y, f"Take-Profit {n}: {100 * x:.0f} %" if x else f"Take-Profit {n}: nichts", GREEN if x else DIM, dash=() if x else (2, 4))
    _level(c, 72, "Einstieg", GOLD)
    _level(c, 98, "Stop-Loss: alles zu", RED)
    c.create_line(8, 80, 60, 72, 105, 50, 140, 58, 190, 31, 225, 40, 280, 13, fill=TEXT, width=2, smooth=True)


def draw_ladder(c, factor: float = 1.5, steps: int = 3, on: bool = True) -> None:
    """Verlust, Verlust, Verlust, Gewinn: so wachsen die Größen und springen zurück."""
    sizes = [factor ** min(i, steps) if on else 1 for i in range(4)] + [1]
    top = max(sizes)
    for i, s in enumerate(sizes):
        x, h = 14 + i * 84, 8 + 54 * s / top
        color = (RED, RED, RED, GREEN, LINE)[i]
        c.create_rectangle(x, 80 - h, x + 46, 80, fill=color, outline="")
        c.create_text(x + 23, 72 - h, text=f"x {s:.2f}".rstrip("0").rstrip(".").replace(".", ","), fill=TEXT, font=(FONT, 9, "bold"))
        c.create_text(x + 23, 92, text=("Verlust", "Verlust", "Verlust", "Gewinn", "nächster")[i], fill=DIM, font=(FONT, 9))
    c.create_text(8, 110, anchor="w", text="Nach dem Gewinn geht es wieder klein los." if on else "Jeder Trade ist gleich groß.", fill=TEXT, font=(FONT, 9))


def canvas(parent, back: str = CARD) -> tk.Canvas:
    return tk.Canvas(parent, width=440, height=118, bg=back, highlightthickness=0)


def _ladder_now(c, p) -> None:
    def number(key, default):
        try:
            return float(p.entries[key].get().replace(",", "."))
        except ValueError:
            return default
    draw_ladder(c, number("martingale.faktor", 1.5), int(number("martingale.stufen", 3)))


def _late_now(c, p) -> None:
    from .panel import LATE
    try:
        share = float(p.entries["markt_bis"].get().replace(",", "."))
    except ValueError:
        share = 30
    draw_late(c, LATE[p.limit.get()], share)


def _goals_now(c, p) -> None:
    from .levels import TP_SPLITS
    from .panel import TP_PARTS
    draw_goals(c, TP_SPLITS[TP_PARTS[p.parts.get()]])


S, M, Z, E, V, R = "Einstellungen", "Märkte und Lot", "Zeiten und Internet", "Streams bearbeiten", "Vorschau", "Auswertung"
T, O, H, B = "Trades und Signale", "Einzelne Streams", "Historie", "Beste Handelszeiten"

TOPICS = (
    # ---------- oben ----------
    Topic("status", "Kopfzeile", "Läuft der Bot?",
          "Der Punkt pulsiert grün, solange der Bot läuft. Daneben steht, ob er selbst handelt oder ob du die Signale selbst überträgst.",
          find=lambda p: [p.dot, p.state], short=True),
    Topic("runde", "Kopfzeile", "Statuszeile: Was liest er gerade?",
          "Der Bot liest die Streams reihum. Hier siehst du, welcher gerade dran ist, der wievielte Durchlauf es heute ist und wie lange er etwa noch dauert.\n\n"
          "Ein Klick darauf zeigt alle Streams mit ihrem Stand und die letzten Durchläufe.",
          find=lambda p: [p.progress], short=True),
    Topic("demo", "Kopfzeile", "Demo-Trades: automatisch oder auf Knopfdruck",
          "AUTOMATISCH: Der Bot handelt jedes neue Signal selbst.\nAUF KNOPFDRUCK: Er meldet die Signale nur, du überträgst sie selbst.\n\n"
          "Er handelt nur auf einem Demo-Konto. Ein echtes Konto verweigert er. Ein Klick auf den Knopf schaltet wirklich um.",
          find=lambda p: [p.trade_btn], now=lambda p: "automatisch" if p.on else "auf Knopfdruck", short=True),
    Topic("meldungen", "Kopfzeile", "Meldungen",
          "Alle Meldungen zum Nachlesen, die neuesten zuerst. Die Zahl sagt, wie viele du noch nicht gesehen hast. Ein Signal anklicken öffnet sein Bild.",
          find=lambda p: [p.bell]),
    Topic("knoepfe", "Kopfzeile", "Starten, Beenden, Backtest",
          "Starten öffnet die Streams und beginnt zu lesen. Beenden schließt sie. Offene Trades behalten ihren Stop-Loss und Take-Profit beim Broker.\n\n"
          "Backtest rechnet die bisher gesammelten Signale mit echten Minutenkursen nach.",
          find=lambda p: [p.start_btn, p.stop_btn, p.backtest_btn]),
    Topic("kacheln", "Kopfzeile", "Die Kacheln",
          "Kontostand, Gewinn heute, offene Trades und mehr auf einen Blick. Floating ist der Gewinn oder Verlust der Trades, die noch laufen.\n\n"
          "Anklicken geht bei „Speicher“ (welches Programm braucht wie viel) und bei „Letztes Signal“.",
          find=lambda p: [p.tiles["konto"].master.master.master], short=True),
    # ---------- Tabellen ----------
    Topic("maerkte", "Bereiche", "Märkte",
          "Je Markt eine Zeile: Wie viele Streams sagen Long, wie viele Short, und was hat der Bot dort heute und insgesamt verdient.\n\n"
          "Ein Klick auf einen Markt zeigt überall nur noch diesen Markt. Ein Klick auf „Krypto“ oder „Forex“ (Gold und Silber) zeigt die ganze Gruppe, „Gesamt“ wieder alles.",
          tab="maerkte", find=part("maerkte")),
    Topic("streams", "Bereiche", "Livestreams",
          "Alle Streams mit ihrem letzten Signal. „Live“ sagt, ob das Bild wirklich live ist. „Ansehen“ zeigt den Stream, „laden“ öffnet ihn neu. "
          "Ein Rechtsklick öffnet ein Menü, dort geht auch YouTube. In der Gruppe „Live-Trading“ handeln Menschen, keine Programme. Die Knöpfe oben filtern: alle, nur Krypto, nur Forex (Gold und Silber) oder ein einzelner Markt.\n\nDie alten Signale im Chart zählen nicht, gehandelt werden nur neue.",
          tab="streams", find=part("streams"), short=True),
    Topic("bereiche", "Bereiche", "Auf, zu und groß",
          "Jeder Bereich klappt mit einem Klick auf seinen Namen auf und zu. „groß“ rechts zeigt ihn allein über das ganze Fenster, „zurück“ stellt alles wieder her.",
          tab="streams", find=lambda p: [p.sections["streams"]["name"], p.sections["streams"]["gross"]]),
    # ---------- Einstellungen: Signale ----------
    Topic("markt_wahl", "Signale", "Welche Märkte?",
          "Nur angekreuzte Märkte werden gelesen und gehandelt. Gold (XAU) und Silber (XAG) sind am Wochenende geschlossen.",
          tab=S, find=row(S, "Märkte"), now=lambda p: ", ".join(x.removesuffix("USD") for x, v in p.markets.items() if v.get()) or "keiner"),
    Topic("ausloesen", "Signale", "Signal auslösen",
          "„Jeder Stream einzeln“: Jedes neue Signal wird sofort ein Trade.\n\n"
          "„Mindestens 2 (bis 6) Streams einig“: Erst wenn so viele verschiedene Betreiber kurz nacheinander dieselbe Richtung melden. Das gibt weniger Trades.",
          tab=S, find=row(S, "Signal auslösen"), now=lambda p: p.trigger.get(), short=True),
    Topic("weiter", "Signale", "Kurs schon weiter: Limit oder Markt?",
          "Bis der Bot ein Signal liest, ist der Kurs oft schon am Einstieg des Streams vorbei. Dann gibt es drei Wege:\n\n"
          "•  Limit-Order am Einstieg: Er wartet, bis der Kurs zurückkommt. Du bekommst den Preis aus dem Stream, verpasst aber Trades, wenn der Kurs nicht zurückkommt.\n"
          "•  Sofort zum Marktpreis: Er steigt gleich ein. Du bist immer dabei, aber zum schlechteren Preis.\n"
          "•  Nah dran: Ist erst ein kleiner Teil des Weges bis Take-Profit 1 geschafft, kauft er sofort, sonst wartet er mit Limit. Die Prozentzahl daneben ist die Grenze.\n\n"
          "Ist Take-Profit 1 schon erreicht, nimmt er immer die Limit-Order. Die Zeichnung zeigt einen Kauf (Long), bei Short ist alles gespiegelt.",
          tab=S, find=row(S, "Kurs schon weiter"), now=lambda p: p.limit.get() + (f", Grenze {p.entries['markt_bis'].get()} %" if p.limit.get().startswith("nah") else ""),
          art=_late_now, short=True),
    Topic("davor", "Signale", "Kurs noch davor: Stop-Order oder Markt?",
          "Manchmal ist der Kurs noch gar nicht am Einstieg des Streams. Bei einem Kauf steht er dann tiefer.\n\n"
          "•  Sofort zum Marktpreis: Er steigt gleich ein, günstiger als im Stream.\n"
          "•  Stop-Order am Einstieg: Er wartet, bis der Kurs den Einstieg wirklich erreicht. Läuft der Kurs vorher zum Stop-Loss, wird die Order gelöscht.",
          tab=S, find=row(S, "Kurs noch davor"), now=lambda p: p.before_entry.get()),
    Topic("wartet", "Signale", "Was heißt „Limit-Order wartet“?",
          "Die Order (Limit oder Stop) liegt schon beim Broker, aber es ist noch kein Trade. Erst wenn der Kurs den Einstieg erreicht, wird sie ausgeführt.\n\n"
          "Der Bot löscht sie, wenn die Zeit um ist, der Stream die Richtung wechselt oder der Kurs das letzte Ziel ohne dich erreicht hat. "
          "Wie lange sie liegen bleibt, stellst du hier ein.",
          tab=Z, find=row(Z, "Limit-Order"), now=lambda p: f"{p.entries['limit_min'].get()} Minuten", short=True),
    Topic("mehrfach", "Signale", "Mehrere Trades je Stream",
          "AN: Ein neues Signal wird auch gehandelt, wenn vom selben Stream schon ein Trade offen ist. Beide laufen dann nebeneinander.\n"
          "AUS: Solange einer offen ist, werden weitere Signale ausgelassen.",
          tab=S, find=row(S, "Mehrere Trades je Stream"), now=lambda p: yes(p.multi)),
    Topic("ea", "Signale", "Trading-Bots von anderen",
          "Manche Streams zeigen die Trades eines fremden Trading-Bots. AN: Die werden auch gehandelt. AUS: Sie werden nur auf Papier mitgerechnet.",
          tab=S, find=row(S, "Trading-Bots von anderen"), now=lambda p: yes(p.ea_trade)),
    Topic("stumm", "Signale", "Schwache Streams stummschalten",
          "AN: Streams mit weniger als 35 % Treffern laufen nur noch auf Papier, bis sie wieder besser sind. Der Bot misst sie weiter.",
          tab=S, find=row(S, "Schwache Streams"), now=lambda p: yes(p.mute)),
    Topic("melden", "Signale", "Kleines Fenster bei jedem Signal",
          "AN: Rechts unten kommt bei jedem neuen Signal eine Meldung, mit Knöpfen für das Bild und für YouTube. Mit dem ✕ klickst du sie weg.",
          tab=S, find=row(S, "Kleines Fenster"), now=lambda p: yes(p.alert)),
    Topic("schutz", "Signale", "Fensterschutz und echte Fenster",
          "Die Streams laufen unsichtbar außerhalb des Bildschirms. Der Fensterschutz holt ein Fenster zurück, das geschlossen oder verkleinert wurde.\n\n"
          "„Echte Stream-Fenster zeigen“ brauchst du nur, wenn du in einem Stream etwas anklicken musst.",
          tab=S, find=row(S, "Fensterschutz", "Echte Stream-Fenster"), now=lambda p: f"Fensterschutz {yes(p.guard)}"),
    # ---------- SL und TP ----------
    Topic("sltp", "Stop-Loss und Take-Profit", "Woher kommen Stop-Loss und Take-Profit?",
          "•  Genau vom Stream, sonst Bot: die Zahlen aus dem Stream. Nennt er keine, rechnet der Bot selbst.\n"
          "•  Bot lernt selbst: Abstand nach der üblichen Kerzengröße (ATR). Der Bot probiert 16 Kombinationen auf Papier und nimmt immer öfter die beste.\n"
          "•  Meine ATR-Werte oder Meine Prozent-Werte: deine eigenen Abstände aus den Feldern darunter.\n"
          "•  Streams Mitte, eng, weit: aus den Werten aller Streams, die zustimmen.",
          tab=S, find=row(S, "SL und TP"), now=lambda p: p.mode.get(), short=True),
    Topic("eigene", "Stop-Loss und Take-Profit", "ATR-Werte und Prozent-Werte",
          "ATR ist die durchschnittliche Größe einer Kerze. SL 1,5 x heißt: Der Stop-Loss liegt anderthalb Kerzen vom Einstieg weg.\n\n"
          "Die Felder gelten nur, wenn oben „Meine ATR-Werte“ oder „Meine Prozent-Werte“ gewählt ist.",
          tab=S, find=row(S, "ATR-Werte", "Prozent-Werte")),
    Topic("regel", "Stop-Loss und Take-Profit", "Take-Profit-Regel und Chance-Risiko",
          "Chance-Risiko 1 : 1,5 heißt: Das Ziel ist anderthalbmal so weit weg wie der Stop-Loss.\n\n"
          "„fest“ setzt den Take-Profit immer genau so. „mindestens“ schiebt ihn nur dann weiter weg, wenn er zu nah ist. „so wie oben gewählt“ ändert nichts.",
          tab=S, find=row(S, "Take-Profit-Regel", "Chance-Risiko"), now=lambda p: p.tp_rule.get().replace("x", p.entries["crv"].get())),
    Topic("teile", "Stop-Loss und Take-Profit", "Mehrere Ziele: TP1, TP2, TP3",
          "Nennt ein Stream mehrere Ziele, teilt der Bot den Trade auf. An jedem Ziel wird ein Teil mit Gewinn geschlossen, der Rest läuft weiter. "
          "Alle Teile zusammen riskieren nur den eingestellten Betrag.",
          tab=S, find=row(S, "Bei TP1, TP2, TP3"), now=lambda p: p.parts.get(), art=_goals_now, short=True),
    Topic("ausgleich", "Stop-Loss und Take-Profit", "Kursunterschied ausgleichen",
          "Streams zeigen oft Kurse einer anderen Börse, zum Beispiel Binance. AN: Der Bot misst den Unterschied zu deinem Broker am Kurs im Bild, und wenn dort keiner steht, an den Kerzen. Einstieg, SL und TP verschiebt er darum. "
          "AUS: genau die Zahlen aus dem Stream.",
          tab=S, find=row(S, "Kursunterschied"), now=lambda p: yes(p.adjust)),
    # ---------- Größe ----------
    Topic("groesse", "Tradegröße und Martingale", "Wie groß ist ein Trade?",
          "•  Festes Risiko in USD: So viel kostet ein Trade, wenn er den Stop-Loss trifft. Die Lot rechnet der Bot selbst aus.\n"
          "•  Risiko in % vom Konto: dasselbe, aber als Anteil vom Kontostand.\n"
          "•  Feste Lotgröße: deine Werte aus dem Reiter „Märkte und Lot“. Der Verlust ist dann jedes Mal verschieden.\n\nBei schnellen Sprüngen kann der Verlust größer werden.",
          tab=S, find=row(S, "Tradegröße"), now=lambda p: p.size.get() + {"Festes Risiko in USD": f", {p.entries['risiko_usd'].get()} USD",
                                                                      "Risiko in % vom Konto": f", {p.entries['risiko'].get()} %"}.get(p.size.get(), ""), short=True),
    Topic("grenzen", "Tradegröße und Martingale", "Grenzen",
          "„Trades zugleich“: So viele dürfen höchstens offen sein, wartende Orders zählen mit.\n\n"
          "„Spread bis“: Der Spread ist der Unterschied zwischen Kauf- und Verkaufspreis. Ist er im Vergleich zum Stop-Loss zu groß, lässt der Bot den Trade aus.",
          tab=S, find=row(S, "Grenzen"), now=lambda p: f"{p.entries['max_trades'].get()} Trades, Spread bis {p.entries['max_spread'].get()} % vom SL"),
    Topic("magic", "Tradegröße und Martingale", "Magic Number",
          "Daran erkennt der Bot in MetaTrader seine eigenen Trades. Mit angehängter Stream-Nummer siehst du sofort, von welchem Stream ein Trade kommt: "
          "25112608 ist Hauptnummer 251126 und Stream 8. Trades mit anderen Nummern fasst er nicht an.",
          tab=S, find=row(S, "Magic Number"), now=lambda p: p.entries["magic"].get() + (" + Stream-Nr." if p.magic_stream.get() else "")),
    Topic("martingale", "Tradegröße und Martingale", "Martingale",
          "Nach einem Verlust wird der nächste Trade dieses Streams in diesem Markt größer, nach einem Gewinn geht es wieder klein los. "
          "„Faktor“ sagt, wie viel größer, „höchstens“, wie oft. „Verlust-Grenze“ kürzt Trades, die sonst zu viel vom Konto riskieren.\n\n"
          "Vorsicht: Das bringt viele kleine Gewinne, aber eine Pechsträhne wird sehr teuer. Unter den Feldern steht, was sie kosten würde.",
          tab=S, find=row(S, "Martingale:", "Faktor", "Verlust-Grenze"),
          now=lambda p: f"{yes(p.mart)}, x {p.entries['martingale.faktor'].get()}, höchstens {p.entries['martingale.stufen'].get()} Erhöhungen", art=_ladder_now, short=True),
    # ---------- weitere Reiter ----------
    Topic("lot", "Weitere Reiter", "Märkte und Lot",
          "1 Lot ist bei jedem Coin verschieden groß, deshalb hat jeder Markt seine eigene Lotgröße. Daneben steht, was ein Stop-Loss kosten würde.\n\n"
          "Rechts der Spreadfilter: „Normal“ misst der Bot selbst. Ab „Zu hoch ab“ handelt er nicht.",
          tab=M, find=whole(M)),
    Topic("zeiten", "Weitere Reiter", "Handelszeiten und Neustart",
          "Mit Haken macht der Bot nur zwischen „von“ und „bis“ neue Trades. Offene laufen weiter, wartende Limit-Orders werden gelöscht.\n\n"
          "Der frische Neustart gibt Speicher frei und lädt alle Streams neu.",
          tab=Z, find=row(Z, "Nur zu bestimmten Zeiten", "Neue Trades", "Frischer Neustart"), now=lambda p: f"Handelszeiten {yes(p.hours_on)}, Neustart alle {p.entries['neustart'].get()} Stunden"),
    Topic("durchschalten", "Weitere Reiter", "Durchschalten: wenige Streams zugleich",
          "AN: Nur wenige Streams sind offen. Der Bot öffnet einen, liest ihn, schließt ihn und nimmt den nächsten. Das spart viel Speicher und Internet.\n\n"
          "Die schnellsten Streams bleiben immer offen. Mehr offene Streams heißt: Signale werden früher entdeckt, der PC hat mehr zu tun.",
          tab=Z, find=row(Z, "Höchstens offen", "Durchschalten", "Jeden Stream"), now=lambda p: f"{yes(p.rotate)}, höchstens {p.entries['max_offen'].get()} offen", short=True),
    Topic("alt", "Weitere Reiter", "Wie lange gilt ein Signal?",
          "Beim Durchschalten entdeckt der Bot ein Signal manchmal erst später. „Signal gilt noch“ sagt, wie alt es sein darf, wenn der Stream keinen Einstieg nennt.\n\n"
          "War der Stop-Loss oder das letzte Ziel schon erreicht, lässt er es immer aus.",
          tab=Z, find=row(Z, "Signal gilt noch"), now=lambda p: f"{p.entries['nachholen'].get()} Minuten"),
    Topic("kerzen", "Weitere Reiter", "Ist der Stream wirklich live?",
          "AN: Der Bot vergleicht das Kerzenmuster im Bild mit den echten Kerzen. So erkennt er alte Aufzeichnungen, egal welche Zeitzone oder Börse im Bild steht. "
          "Geht das bei einem Stream nicht, zählen weiter die Uhr und der Kurs im Bild.\n\nAUS: Es zählen nur Uhr und Kurs.\n\n"
          "Woran ein Signal erkannt wurde, steht bei „Trades und Signale“ in der Spalte „Erkannt an“.",
          tab=Z, find=row(Z, "Kerzen vergleichen"), now=lambda p: yes(p.candles)),
    Topic("internet", "Weitere Reiter", "Internet: Welches Netz ist verbunden?",
          "Oben in der Kachel „Internet“ steht der Name des Netzes, zum Beispiel dein Hausnetz oder dein Handy. Hier steht auch, wie schnell es in den letzten 24 Stunden war, "
          "je Netz für sich, und für wie viele Streams das ungefähr reicht.",
          tab=Z, find=lambda p: [p.net_note], now=lambda p: p.net_name or "unbekannt"),
    Topic("bearbeiten", "Weitere Reiter", "Streams bearbeiten",
          "Hier fügst du neue Streams hinzu: „+ Neuer Stream“, Link einfügen, Markt wählen, „Speichern“. Der Haken in der Spalte „An“ schaltet einen Stream aus und wieder ein.",
          tab=E, find=whole(E), short=True),
    Topic("vorschau", "Weitere Reiter", "Vorschau",
          "Ein kleines Bild von jedem offenen Stream. Ein Klick zeigt ihn groß, nur zum Ansehen.",
          tab=V, find=whole(V)),
    Topic("auswertung", "Weitere Reiter", "Auswertung je Stream",
          "Welcher Stream bringt etwas? Quote, die letzten 5 Tage und das Ergebnis insgesamt.\n\n"
          "„Handeln“ AUS = nur auf Papier: Der Bot liest den Stream weiter und rechnet mit, was passiert wäre, macht aber keinen Trade. „Beobachten“ AUS: Der Bot öffnet ihn gar nicht mehr. Ein Klick schaltet um.",
          tab=R, find=whole(R), short=True),
    # ---------- Trades ----------
    Topic("trades", "Trades und Ergebnisse", "Trades und Signale",
          "Jedes Signal mit Einstieg, Stop-Loss, Take-Profit und Ergebnis. Goldene Zeile: echter Demo-Trade. „nur Papier“: Der Bot hat nur mitgerechnet, es war kein Geld im Spiel.\n\n"
          "„Lot“ ist die Größe des Trades. „0.88 von 1.33“ heißt: Mit 1.33 Lot gestartet, ein Teil ist beim Ziel schon verkauft, 0.88 laufen noch.\n\n"
          "„zeigen“ öffnet das Bild vom Signal. Mit „übertragen“ schickst du es selbst nach MetaTrader, zum Marktpreis oder als Limit-Order. Die Werte kannst du vorher ändern. Rechts daneben siehst du den Kurs von jetzt und einen kleinen Live-Chart.",
          tab=T, find=whole(T), short=True),
    Topic("einzel", "Trades und Ergebnisse", "Einzelne Streams",
          "Jedes Signal jedes Streams, nur auf Papier und immer mit demselben Maß gerechnet. So lassen sich die Streams fair vergleichen.\n\n"
          "1 R ist der Betrag, den ein Stop-Loss kostet. +2 R heißt: doppelt so viel gewonnen, wie riskiert wurde.",
          tab=O, find=whole(O)),
    Topic("historie", "Trades und Ergebnisse", "Historie",
          "Ergebnisse nach Tagen, Wochen, Monaten oder gesamt. Klick links auf einen Zeitraum, dann zeigt die rechte Seite nur ihn.\n\n"
          "Profit-Faktor über 1 heißt: mehr gewonnen als verloren.",
          tab=H, find=whole(H), short=True),
    Topic("uhrzeit", "Trades und Ergebnisse", "Beste Handelszeiten",
          "Ergebnis je Uhrzeit oder Wochentag des Einstiegs. Unter etwa 30 Trades je Zeile ist es noch Zufall.",
          tab=B, find=whole(B)),
    Topic("hilfe", "Kopfzeile", "Hilfe",
          "Über dieses Fragezeichen kommst du jederzeit zurück: Rundgang, Einrichtung und alle Erklärungen zum Nachschlagen.",
          find=lambda p: [p.help_btn], short=True),
)
BY_KEY = {t.key: t for t in TOPICS}

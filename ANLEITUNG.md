# Signal-Bot: Bedienung

Der Bot öffnet mehrere YouTube-Signal-Streams, liest die Signale aus den Charts, stimmt sie ab und
verfolgt sie auf Papier. Orders gibt er nur, wenn du es einschaltest, und nur auf einem Demo-Konto.
Keine Anlageberatung. Die alte Fassung mit Konzept liegt in `alt/`.

## Starten und beenden
- **Starten:** Doppelklick auf `BOT_STARTEN.bat`. Das Bedienfenster geht auf, der Bot startet und öffnet die Streams.
- **Beenden:** im Bedienfenster auf „Beenden“. Beim Schließen fragt es, ob der Bot im Hintergrund weiterlaufen soll.
- **Schalter „Demo-Trades“:** aus = nur messen, an = der Bot handelt selbst auf dem Demo-Konto. Wirkt sofort.
- **Märkte:** Bitcoin, Ethereum, XRP, Solana, ADA, Dogecoin und Gold einzeln ankreuzen. Mehr Coins gibt es bei
  RoboForex (MT5) nicht. Gold ist am Wochenende zu. Je mehr Märkte, desto mehr Fenster und Arbeitsspeicher.

## Stream-Fenster
- Die Streams laufen **unsichtbar**: Die Fenster liegen außerhalb des Bildschirms und stehen nicht in der Taskleiste.
  Du kannst den PC normal benutzen. Zum Nachsehen reicht der Reiter „Vorschau“. Musst du etwas anklicken: „Echte Stream-Fenster zeigen“.
- Geschlossene Fenster öffnet der Bot neu, minimierte holt der **Fensterschutz** zurück.
- Lädt eine Seite länger als 75 Sekunden nicht (z. B. abgestürzt), öffnet der Bot sie neu. Hängen viele, startet er alle neu.
- Unter 3 GB freiem Speicher öffnet er keine weiteren Streams und warnt. Dann Browser-Tabs oder Programme schließen.
- Den YouTube-Hinweis „Wir haben einige deiner Einstellungen geändert“ schließt er mit „OK“. Bei anderen Hinweisen setzt
  er den Stream aus und sagt dir, welchen du wegklicken musst.
- Der Bot nutzt ein eigenes Edge-Profil (`state/edge-profil`), dein normaler Browser bleibt unberührt.

## Reiter „Streams“ und „Vorschau“
- **Streams:** Stream anklicken, Link, Name, Markt oder Zeitebene ändern, **Speichern**. Oder **+ Neuer Stream**.
  Zeigt ein Stream zwei Charts nebeneinander, den rechten als 2. Markt eintragen. Der Bot übernimmt es von selbst.
- **Neu laden / Alle neu laden:** öffnet die Seiten neu.
- **Vorschau:** Miniaturbild von jedem Stream. Klick darauf zeigt ihn groß, nur zum Ansehen.
- **Trading-Bots von anderen (EA)** stehen in einer eigenen Gruppe. Sie werden nur auf Papier gemessen, bis in den
  Einstellungen „Trades mithandeln“ an ist.
- **Neue Versuche von selbst:** Lädt eine Seite nicht, nach etwa 2 Minuten. Eingefroren (3 Minuten kein neues Bild): alle
  3 Minuten, nach 4 vergeblichen Versuchen kommt ein wartender Stream dran und der eingefrorene nach 15 Minuten wieder.
  Ist das Internet zu langsam, probiert der Bot alle paar Minuten zwei Streams mehr.
- **Internet:** Der Bot beginnt mit 10 Streams und öffnet mehr, solange die Bilder scharf bleiben. Die übrigen „warten“.
  Auch bei vollem Speicher oder voller Festplatte öffnet er keine weiteren.
- Neue Streams liest der Bot mit den allgemeinen Regeln. Ungewöhnliche Charts müssen eventuell angepasst werden.

## Wie viele Streams müssen zustimmen? („Signal auslösen“)
- **Mindestens 2 (bis 6) Streams einig:** So viele verschiedene Betreiber müssen kurz nacheinander **neu** dieselbe
  Richtung melden. Sind 30 % oder mehr der neuen Signale dagegen, passiert nichts. Danach 15 Minuten Pause je Markt.
- **Jeder Stream einzeln:** Jedes neue Signal löst sofort aus. Jeder Stream darf je Markt einen eigenen Trade haben,
  erkennbar an der Magic Number. Dann können auch Long und Short gleichzeitig offen sein.
- **Neues Signal auch handeln, wenn schon ein Trade offen ist:** aus = ein Trade je Stream und Markt (bei „mindestens 2“
  einer je Markt), weitere Signale werden ausgelassen. An = der neue Trade kommt dazu, der alte läuft weiter.
- **Grenzen:** höchste Zahl offener Trades, und wie groß der Spread im Vergleich zum Stop-Loss sein darf. Ausgelassene
  Signale stehen mit Grund im Verlauf.

## Wie ein Signal zustande kommt
1. Der Bot liest reihum jeden Stream.
2. Erscheint dort ein **neues** Signal und wird es zweimal gleich gelesen, ist es eine Stimme.
3. Haben genug verschiedene Betreiber dieselbe Richtung und kaum einer die Gegenrichtung, ist es eine Abstimmung.
4. Der Bot berechnet SL, TP und Lotgröße und verfolgt alle SL/TP-Varianten auf Papier.
5. Ist „Demo-Trades“ an, kauft oder verkauft er in MetaTrader. SL und TP liegen beim Broker.

## Trades auseinanderhalten (Magic Number)
- Die Hauptnummer stellst du im Bedienfenster ein, Standard ist **251126**.
- Mit „Stream-Nr. anhängen“ kommen zwei Stellen dazu. **25112608** heißt: Hauptnummer 251126, führend war Stream 8.
  Führend ist der Stream, von dem SL und TP stammen, sonst der bisher beste der zustimmenden.
- Im Kommentar stehen alle beteiligten Streams, zum Beispiel **SignalBot S3+S5+S8**.
- Jeder Stream behält seine Nummer, auch wenn du andere löschst.
- Der Bot fasst nur Trades mit seiner Nummer an und warnt, wenn ein anderer EA sie benutzt.

## Anzeigen im Bedienfenster
- **Tabelle je Markt:** Long/Short, offene Trades, Lot, Floating, Gewinn heute und insgesamt, letzter Trade. Klick auf einen
  Markt (oder die Knöpfe Alle, BTC, ETH ...) zeigt überall nur noch diesen Markt. Der Balken zeigt auch ältere Signale,
  gehandelt wird nur bei neuen. „Gewinn“ zählt nur Trades des Bots.
- **Sortieren:** Überschrift anklicken, zweiter Klick umgekehrt, dritter Klick wieder normal.
- **Streams-Tabelle:** „ansehen“ öffnet den Stream klein, „laden“ lädt ihn neu. Rechtsklick: Menü. Lädt man einen Stream
  neu, der „wartet“, holt der Bot ihn nach vorn und schließt dafür den unwichtigsten.
- **Meldung:** Bei jedem neuen Signal kommt unten rechts ein kleines Fenster mit Knopf „Ansehen“. Abschaltbar in den Einstellungen.
- **Gewinn pro Tag:** eine Zeile je Tag und eine je Stream.
- **Bereiche** (Märkte, Livestreams, Einstellungen, Trades) klappen mit Klick auf ihren Namen auf und zu. Sind die
  Einstellungen offen, klappt „Märkte“ solange zu.
- **Art „Papier: Spread 70 % vom SL“:** kein echter Trade, weil der Spread zu teuer war. Der Bot verfolgt das Signal nur
  zum Lernen weiter. Ergebnis dann in R: +3,2 R = 3,2-mal so viel gewonnen, wie man riskiert hätte.
- **Trades und Signale:** Auf, Einstieg, SL, TP, beteiligte Streams, Ergebnis und Zu.
- **Einzelne Streams:** jedes neue Signal eines Streams, auf Papier mit 1,5 x ATR verfolgt, damit man die Streams
  fair vergleichen kann. R = Vielfaches des Risikos.

## Martingale (Einstellungen, anfangs aus)
- Verliert ein Trade, wird der nächste **dieses Streams in diesem Markt** größer (Faktor, z. B. 1,5). Nach einem Gewinn
  oder nach der letzten Stufe geht es wieder mit der normalen Größe los. Es zählt erst ab dem Einschalten.
- Solange ein Trade des Streams in dem Markt läuft, macht er dort keinen zweiten, auch wenn „Neues Signal auch handeln“ an ist.
- „Verlust-Grenze“ kürzt die Vergrößerung, wenn ein Trade sonst zu viel vom Konto riskiert.
- Vorsicht: viele kleine Gewinne, dafür selten ein sehr großer Verlust. Unter den Feldern steht, was eine Pechsträhne kostet.

## Backtest
Knopf „Backtest“: rechnet die selbst aufgezeichneten Signale mit echten Minutenkursen nach, mit Spread, für jeden
Stream, jede SL/TP-Variante und 2, 3 oder 4 einige Betreiber. Braucht erst gesammelte Signale. Ergebnis: `state/backtest.txt`.

## Signale im MetaTrader-Chart
Indikator `SignalBot_Anzeige` (Navigator, Indikatoren) auf den BTCUSD-Chart ziehen. Kleine Pfeile = einzelner Stream,
große Pfeile mit Linien = Abstimmung mit Einstieg, SL und TP. Er zeigt nur an und handelt nicht.

## Einstellen
**`config.yaml`** (Demo-Trades und Markt stellst du im Bedienfenster ein, das gilt vor der Datei)

| Eintrag | Bedeutung |
|---|---|
| `consensus: veto_share` | ab diesem Anteil Gegensignale wird nicht gehandelt |

**`streams.yaml`**: beliebig viele Streams eintragen, die Felder sind oben in der Datei erklärt.

## Regeln
- **Nur neue Signale:** Was beim Öffnen schon im Chart steht, zählt nicht. Ein Wechsel muss zweimal gleich gelesen werden.
- **Zeitebenen:** Abgestimmt wird nur innerhalb einer Zeitebene und ihrer Nachbarin (M1+M5, M5+M15, M15+M30, ...).
- **Betreiber:** Mehrere Streams vom selben Betreiber zählen einmal.
- **Gültigkeit:** Ein Signal gilt 3 Kerzen seiner Zeitebene (M5 = 15 Minuten).
- **Online:** alle 10 Minuten wird die ganze Liste geprüft.
- **Eingefroren:** 5 Minuten ohne Bewegung im Bild. Der Stream bleibt in der Liste, zählt nicht mit, wird alle
  30 Minuten neu geladen und macht von selbst wieder mit, sobald er läuft.

## SL und TP (im Bedienfenster)
- **Genau vom Stream, sonst Bot** (Standard): SL und TP1 vom besten zustimmenden Stream, der beides nennt. Nennt keiner
  beides, oder passen die Werte nicht mehr zum Kurs, gilt „Bot lernt selbst“.
- **Bot lernt selbst:** Abstand nach der Schwankung (ATR der Signal-Zeitebene), er lernt die beste von 16 Kombinationen.
- **Meine ATR-Werte:** Zeitebene, Periode und Faktoren. Beispiel M15, 14, SL 1,5x, TP 2x.
- **Meine Prozent-Werte:** fester Abstand in Prozent vom Kurs. Beispiel SL 1 %, TP 1,5 %.
- **Streams Mitte / eng / weit:** aus den Werten der zustimmenden Streams (Median / nächste / fernste).
- **Take-Profit-Regel (Chance-Risiko):** „fest 1 : x“ setzt den TP genau x-mal so weit weg wie den SL. „mindestens 1 : x“ lässt
  den TP, wenn er weit genug weg ist, sonst wird er weiter weg gesetzt. Hat ein Stream nur einen SL, reicht das dann.
- Auf Papier laufen bei jeder Abstimmung **alle** Varianten mit, auch deine. So sieht man, welche besser ist.

## Tradegröße (im Bedienfenster)
- **Risiko in % vom Konto:** Der Bot berechnet die Lotgröße so, dass beim SL höchstens dieser Anteil verloren geht.
- **Feste Lotgröße:** je Markt im Reiter „Märkte und Lot“. 1 Lot ist je Coin verschieden groß, deshalb eigene Werte.
  Dort stehen auch Wert der Position, Verlust beim SL und wie viel davon der Spread ausmacht.

## Welcher Markt, welche Zeitebene?
- Der Bot vergleicht die Zahlen im Chart mit dem echten MT5-Kurs. So erkennt er, welcher Markt zu sehen ist.
- Die Zeitebene liest er bei jedem Durchgang aus der Kopfzeile. Wechselt ein Stream sie selbst (Zeichen ↻), wird jede
  Zeitebene einzeln verfolgt. Ist sie nicht lesbar, zählt das Signal nicht. Tag und Woche zählen nie.

## Was wohin gehört
- **MetaTrader 5:** Kurse und Demo-Orders, direkt aus Python. Ein eigener EA ist nicht nötig.
- **MCP (`mcp_server.py`):** Claude liest damit Status und Statistik und kann pausieren. Handeln kann Claude nicht.
- **TradingView:** nicht beteiligt. Ein Indikator dort kann keine Daten aus YouTube empfangen.

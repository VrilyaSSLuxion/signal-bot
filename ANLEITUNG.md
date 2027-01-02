# Signal-Bot V5.2: Bedienung

Der Bot öffnet mehrere YouTube-Signal-Streams, liest die Signale aus den Charts, stimmt sie ab und
verfolgt sie auf Papier. Orders gibt er nur, wenn du es einschaltest, und nur auf einem Demo-Konto.
Keine Anlageberatung. Die alte Fassung mit Konzept liegt in `alt/`.

## Einführung, Rundgang und Hilfe
- Oben auf **„?“** klicken. Dort steht „Was macht was?“ mit Suche. „Zeig mir, wo das ist“ führt direkt zum Feld.
- **Rundgang:** zeigt auf jedes Feld und erklärt es. Im hellen Feld kannst du wirklich klicken und einstellen. Weiter mit Eingabe oder Pfeil rechts, zurück mit
  Pfeil links, Ende mit Esc. Danach sieht das Fenster aus wie vorher.
- **Einrichtung mit Bildern:** Fragezeichen oben, dann „Einrichtung“. 14 Fragen, zu jeder Auswahl ein Vorschaubild: Wo steigt der Bot ein, wo liegen Stop-Loss und Ziel, wie groß ist ein Trade? Am Ende siehst du, was sich ändert. Erst „Übernehmen“ speichert.

## Starten und beenden
- **Starten:** Doppelklick auf `BOT_STARTEN.bat`. Das Bedienfenster geht auf, der Bot startet und öffnet die Streams.
- **Beenden:** im Bedienfenster auf „Beenden“. Beim Schließen fragt es, ob der Bot im Hintergrund weiterlaufen soll.
- **Schalter „Demo-Trades“:** aus = nur messen, an = der Bot handelt selbst auf dem Demo-Konto. Wirkt sofort.
- **Märkte:** Bitcoin, Ethereum, XRP, Solana, ADA, Dogecoin und Gold einzeln ankreuzen. Mehr Coins gibt es bei
  RoboForex (MT5) nicht. Gold ist am Wochenende zu. Je mehr Märkte, desto mehr Fenster und Arbeitsspeicher.

## Neu in V4
- **Signal übertragen:** In der Spalte „In MT5“ auf „übertragen“ klicken. Das Fenster zeigt den Screenshot und die Werte. Du kannst sie ändern und dann „Zum Marktpreis“ oder „Als Limit-Order“ klicken. Das geht nur, wenn der Bot läuft, und nur auf dem Demo-Konto.
- **Automatisch oder auf Knopfdruck:** Knopf „Demo-Trades“ oben. AUTOMATISCH = der Bot handelt jedes Signal selbst. AUF KNOPFDRUCK = er meldet nur, du überträgst selbst.
- **Kurs schon weiter als der Einstieg:** Einstellungen, links, „Kurs schon weiter“. Zur Wahl stehen Limit-Order am Einstieg, sofort zum Marktpreis, oder „nah dran: Markt, sonst Limit“. Ist TP1 schon erreicht, wird immer nur ein Limit gesetzt.
- **Kurs noch vor dem Einstieg:** Einstellungen, links, „Kurs noch davor“. Entweder sofort zum Marktpreis oder als Stop-Order, die erst beim Einstieg kauft.
- **Zwei Orders bei einem Signal:** Nennt ein Stream mehrere Ziele, wird der Trade aufgeteilt. Jeder Teil hat sein eigenes Ziel, zusammen ist es ein Trade.
- **Andere Kurse als im Stream:** Streams zeigen meist Binance, gehandelt wird bei RoboForex. Der Kursausgleich verschiebt Einstieg, SL und TP um genau diesen Unterschied. Im Reiter „Auswertung“ steht, ob das auf Papier besser war.
- **Martingale-Leitern:** Läuft schon ein Trade, beginnt das nächste Signal auf einer neuen Leiter mit Stufe 1 (normale Größe). Jede Leiter merkt sich ihre Stufe.
- **Durchschalten:** Zeiten und Internet. Nur wenige Streams sind offen, die anderen werden zum Beispiel alle 5 Minuten geprüft.
- **Meldungen:** Knopf oben, neueste zuerst. Ein Signal anklicken öffnet den Screenshot.
- **Bilder:** Plus, Minus, Mausrad oder „Einpassen“, mit der Maus verschieben. „In 1080p neu aufnehmen“ holt ein schärferes Bild, aber vom jetzigen Stand des Streams.
- **Spalten:** Strich zwischen zwei Spaltentiteln ziehen. Doppelklick passt die Breite an den Text an, Rechtsklick auf den Kopf setzt alles zurück.
- **Signal-Fenster:** Jedes Signal bekommt einen Tab. Schließen mit ✕, mittlerer Maustaste oder Esc, wechseln mit Strg+Tab.
- **Limit oder Stop:** Ist der Kurs schon über den Einstieg hinaus, wartet eine Limit-Order, bis er zurückkommt. War er noch nicht dort, wartet eine Stop-Order, bis er hinläuft. Nur der passende Knopf ist frei.
- **Ergebnis:** Goldene Zeile = echter Demo-Trade. „nur Papier“ = es gab keinen Trade, der Bot hat nur mitgerechnet. 1 R = der Betrag, der am Stop-Loss riskiert wird.
- **Speicher:** Kachel oben. Anklicken zeigt, welches Programm wie viel Speicher braucht. Gelb = wird knapp, rot = fast voll.
- **Dashboard in MT5:** Im Navigator unter Indikatoren „SignalBot_Dashboard“ auf einen Chart ziehen. Es zeigt die letzten Signale mit den Knöpfen „Markt“ und „Limit“. Den Auftrag führt der Bot aus, er muss also laufen.

## Versionen
- Im Ordner `versionen` liegt jede Version vollständig: `V1`, `V2` und so weiter. Was neu ist, steht in `VERSIONEN.md`.
- **Zurück zu einer alten Version:** Bot beenden, Fenster schließen, den Inhalt von zum Beispiel `versionen/V1` in den Hauptordner
  kopieren und alles ersetzen. Einstellungen, Trades und Historie im Ordner `state` bleiben dabei erhalten.

## Stream-Fenster
- Die Streams laufen **unsichtbar**: Die Fenster liegen außerhalb des Bildschirms und stehen nicht in der Taskleiste.
  Du kannst den PC normal benutzen. Zum Nachsehen reicht der Reiter „Vorschau“. Musst du etwas anklicken: „Echte Stream-Fenster zeigen“.
- Geschlossene Fenster öffnet der Bot neu, minimierte holt der **Fensterschutz** zurück.
- Lädt eine Seite länger als 75 Sekunden nicht (z. B. abgestürzt), öffnet der Bot sie neu. Hängen viele, startet er alle neu.
- Unter 3 GB freiem Speicher öffnet er keine weiteren Streams und warnt. Dann Browser-Tabs oder Programme schließen.
- Den YouTube-Hinweis „Wir haben einige deiner Einstellungen geändert“ schließt er mit „OK“. Bei anderen Hinweisen setzt
  er den Stream aus und sagt dir, welchen du wegklicken musst.
- Der Bot nutzt ein eigenes Edge-Profil (`state/edge-profil`), dein normaler Browser bleibt unberührt.

## Reiter „Streams bearbeiten“ und „Vorschau“
- **An und aus:** in der Liste auf den Haken in der Spalte „An“ klicken. Ausgeschaltete Streams öffnet der Bot nicht mehr.
- **Heatmap / Orderbuch:** eigene Gruppe nur zum Ansehen. Der Bot prüft, ob sie online sind, öffnet sie aber nicht und handelt sie nicht,
  weil sie keine Kauf- oder Verkaufssignale zeigen. „YouTube“ öffnet sie im normalen Browser.
- **Kurs von jetzt:** Im Fenster mit dem Screenshot stehen rechts der aktuelle Kurs, der Abstand zu Einstieg, Stop-Loss und Take-Profit und ein kleiner Chart, der jede Sekunde nachzieht (M1, M5, M15, H1).
- **Gruppe „Live-Trading“:** Streams, in denen ein Mensch handelt. Neue Streams dieser Art stehen erst auf „nur Papier“, einschalten unter „Einzelne Streams“.
- **Silber (XAG):** in den Einstellungen bei „Märkte“ ankreuzen, dann wird es gelesen und gehandelt.
- **Welches Netz?** Die Kachel „Internet“ nennt das verbundene Netz, zum Beispiel Hausnetz oder Handy. Unter „Zeiten und Internet“ steht, wie schnell jedes Netz zuletzt war.
- **Spalte „Lot“:** Größe des Trades. „0.88 von 1.33“ heißt: mit 1.33 Lot gestartet, ein Teil ist beim Ziel schon zu, 0.88 laufen noch.
- **Krypto und Forex:** Die Knöpfe bei „Livestreams“ zeigen alle Märkte, nur Krypto, nur Forex (Gold und Silber) oder einen einzelnen Markt. Der Filter gilt auch für Trades, Historie und die Kacheln.
- **Nur Papier oder aus?** Reiter „Auswertung“. „Handeln“ AUS: Der Bot liest den Stream weiter und rechnet mit, macht aber keinen Trade. „Beobachten“ AUS: Er öffnet ihn gar nicht mehr, das ist dasselbe wie der Haken „An“ bei „Streams bearbeiten“.
- **Spalte „Erkannt an“:** Sie sagt bei jedem Signal, woran der Stream als live erkannt wurde: Kerzen, Uhr, Kurs oder YouTube. Im Fenster mit dem Screenshot steht auch, was nicht ging.
- **Kerzenvergleich abschalten:** „Zeiten und Internet“, Haken bei „Kerzen vergleichen“ wegnehmen. Dann zählen wie früher nur Uhr und Kurs.
- **Spalte „Live“:** ✔ Kerzen = die echten Kerzen liegen genau auf denen im Bild, auch die neuesten. Die Uhrzeit im Stream ist dann egal. ✔ Uhr = die Uhr im Bild stimmt. ✔ Kurs = der Kurs im Bild passt zum echten. ? = nichts davon lesbar.
  ✖ alt = die neuesten Kerzen fehlen, oder Uhr und Kurs passen nicht, wahrscheinlich eine Aufzeichnung. Der Stream zählt dann nicht mit. Andere Zeitzonen sind erlaubt.
- **Reihenfolge und Nummern:** Die Listen sind nach dem Alphabet geordnet. Jeder Stream behält seine feste Nummer, weil sie in der
  Magic Number der Trades steckt. Zeigt ein Stream zwei Märkte, hat er zwei Zeilen: 1a und 1b.
- **Sortieren:** Klick auf einen Spaltentitel (Nr., An, Name, Markt, Zeit, Link), noch ein Klick dreht um, der dritte stellt das Alphabet wieder her.
- **Gesamtübersicht:** „Trades und Signale“, Reiter „Historie“, Knopf „Gesamt“. Profit-Faktor über 1 heißt: mehr gewonnen als verloren.
- **Statuszeile oben:** Sie zeigt, welcher Stream gerade gelesen wird, den wievielten Durchlauf der Bot heute macht, wie viele Streams schon dran waren und wie lange es etwa noch dauert. Anklicken öffnet eine Übersicht mit allen Streams und den letzten Durchläufen. Streams mit schnellen Signalen bleiben immer offen und zählen nicht mit.
- **Bild zu einem Signal:** Oben gibt es jetzt auch „In YouTube öffnen“.
- **Meldungen rechts unten:** Das ✕ oben rechts schließt die Meldung sofort, die anderen rücken nach. Sonst verschwindet sie nach 20 bis 30 Sekunden.
- **Spalte „Martingale“:** „3 von 9“ = dritte Größe der Reihe, neun sind erlaubt (die normale und acht Erhöhungen). Trades vor V4.5 zeigen nur die Stufe.
- **Nur echte Livestreams:** Der Bot fragt YouTube alle 10 Minuten, ob ein Stream wirklich live ist, und noch einmal direkt vor jedem neuen Signal.
  Aufzeichnungen handelt er nicht.
- **Neuer Link:** Hat ein Kanal den Livestream gewechselt, sucht der Bot den neuen selbst und trägt ihn ein, aber nur, wenn genau einer
  eindeutig passt (gleicher Markt, gleiche Zeitebene, ähnlicher Titel). Sonst kommt nach etwa 20 Minuten eine Meldung mit der Bitte nachzusehen.
- **Nur manchmal live:** Haken setzen bei Kanälen, die nicht dauernd senden. Dann gibt es keine Meldung, wenn sie fehlen. Wie oft der Bot
  nachsieht, steht unter „Zeiten und Internet“ bei „Nicht live“ (sonst 15 Minuten).
- **Meldung bei Problemen:** auch, wenn ein Stream 3 Stunden lang nicht lesbar ist oder vielleicht eine Aufzeichnung zeigt.
- **Streams:** Stream anklicken, Link, Name, Markt oder Zeitebene ändern, **Speichern**. Oder **+ Neuer Stream**.
  Zeigt ein Stream zwei Charts nebeneinander, den rechten als 2. Markt eintragen. Der Bot übernimmt es von selbst.
- **Neu laden / Alle neu laden:** öffnet die Seiten neu.
- **Vorschau:** Miniaturbild von jedem Stream. Klick darauf zeigt ihn groß, nur zum Ansehen.
- **Trading-Bots von anderen (EA)** stehen in einer eigenen Gruppe. Sie werden nur auf Papier gemessen, bis in den
  Einstellungen „Trades mithandeln“ an ist.
- **Neue Versuche von selbst:** Lädt eine Seite nicht, nach etwa 2 Minuten. Steht das Bild still (Einstellung, sonst 120
  Sekunden), lädt der Bot neu. Nach 4 vergeblichen Versuchen kommt ein wartender Stream dran, der eingefrorene nach 15 Minuten
  wieder. Ist 10 Minuten lang kein Signal lesbar, lädt er ebenfalls neu, danach immer seltener.
- **Bildqualität:** 720p. Liest der Bot das verkleinerte Bild (480p) sechsmal genauso richtig, stellt er den Stream auf 480p.
  Mehr als 720p bringt nichts, weil die Fenster nicht größer sind.
- **Unscharfes Bild:** Der Bot wählt 720p und lädt notfalls neu. Erst wenn das nicht hilft, schließt er Streams.
- **Internet:** Der Bot beginnt mit 10 Streams und öffnet alle 3 Minuten zwei mehr, solange die Bilder scharf bleiben. Auch bei
  vollem Speicher oder voller Festplatte öffnet er keine weiteren.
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
- **Historie:** links Tage, Wochen oder Monate, rechts die Streams oder einzelnen Trades. Klick auf einen Zeitraum zeigt rechts nur
  ihn, noch ein Klick wieder alles. Ein Trade zählt zu dem Tag, an dem er geschlossen wurde.
- **Beste Handelszeiten:** Ergebnis je Uhrzeit oder Wochentag des Einstiegs.
- **Auswertung** (bei den Einstellungen): ein Stream je Zeile mit den letzten 5 Tagen. Klick auf „Handeln“ = weiter messen, aber nicht
  mehr handeln. Klick auf „Beobachten“ = gar nicht mehr öffnen. Noch ein Klick schaltet wieder ein.
- **Insgesamt** in der Tabelle „Märkte“ zählt alle Tage zusammen, „Heute“ nur heute. Darum kann „Insgesamt“ besser sein als „Heute“.
- **„groß“** rechts in jeder Kopfzeile zeigt diesen Bereich allein über das ganze Fenster.
- **Bereiche** (Märkte, Livestreams, Einstellungen, Trades) klappen mit Klick auf ihren Namen auf und zu. Sind die
  Einstellungen offen, klappt „Märkte“ solange zu.
- **Art „Papier: Spread 70 % vom SL“:** kein echter Trade, weil der Spread zu teuer war. Der Bot verfolgt das Signal nur
  zum Lernen weiter. Ergebnis dann in R: +3,2 R = 3,2-mal so viel gewonnen, wie man riskiert hätte.
- **Screenshot:** Bei jedem neuen Signal speichert der Bot das Bild des Streams (`state/bilder`, 30 Tage). „zeigen“ in der Tabelle, Rechtsklick
  oder der Knopf in der Meldung öffnet es. Trades aus der Zeit vor V3 haben keins.
- **Schwache Streams selbst stummschalten** (anfangs aus): An = Streams unter 35 % Treffer laufen nur auf Papier.
- **Trades und Signale:** Auf, Einstieg, SL, TP, beteiligte Streams, Ergebnis und Zu.
- **Einzelne Streams:** jedes neue Signal eines Streams, auf Papier mit 1,5 x ATR verfolgt, damit man die Streams
  fair vergleichen kann. R = Vielfaches des Risikos.

## Zeiten und Internet (Einstellungen)
- **Nur zu bestimmten Zeiten handeln:** neue Trades nur zwischen „von“ und „bis“, Uhr des PCs. 22:00 bis 06:00 geht auch. Offene
  Trades laufen weiter, wartende Limit-Orders werden gelöscht.
- **Frischer Neustart:** alle 12 Stunden (einstellbar, 0 = nie) startet das Programm samt Streams neu und gibt Speicher frei.
- **Durchschalten:** Reicht das Internet nicht für alle, wechseln 3 Plätze reihum durch die wartenden Streams.
- **Einstieg:** Ein neues Signal gilt, solange weder der SL noch das letzte Ziel erreicht war. Beispiel Long, Einstieg 5.000:
  Kurs 4.990 = sofort kaufen. Kurs 5.010 = Limit-Order bei 5.000 (Haken „Limit-Order“). Die Limit-Order verfällt nach der
  eingestellten Zeit, bei einem neuen Signal des Streams oder wenn das letzte Ziel ohne uns erreicht wurde.
- **Ohne genannten Einstieg** gilt ein später entdecktes Signal nur so viele Minuten wie eingestellt.
- **Internet jetzt:** gemessener Verbrauch. Für einzelne Streams geht nur der Durchschnitt, weil Edge alles zusammen lädt.

## Martingale (Einstellungen, anfangs aus)
- Verliert ein Trade, wird der nächste **dieses Streams in diesem Markt** größer (Faktor, z. B. 1,5). Nach einem Gewinn
  oder nach der letzten Stufe geht es wieder mit der normalen Größe los. Es zählt erst ab dem Einschalten.
- Solange ein Trade des Streams in dem Markt läuft, macht er dort keinen zweiten, auch wenn „Neues Signal auch handeln“ an ist.
- „Verlust-Grenze“ kürzt die Vergrößerung, wenn ein Trade sonst zu viel vom Konto riskiert.
- Bis 20 Stufen möglich. Bei Faktor 1,5 ist der Trade nach 8 Verlusten 26-mal so groß, nach 12 Verlusten 130-mal.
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
- **Eingefroren:** 120 Sekunden ohne Bewegung im Bild (einstellbar). Der Stream zählt dann nicht mit, bis er wieder läuft.

## SL und TP (im Bedienfenster)
- **Genau vom Stream, sonst Bot** (Standard): SL und Ziele vom besten zustimmenden Stream, der beides nennt. Nennt keiner
  beides, oder passen die Werte nicht mehr zum Kurs, gilt „Bot lernt selbst“.
- **Bei TP1, TP2, TP3:** je ein Drittel, 70/15/15 %, 50/30/20 % oder alles bei TP1. Der Bot macht je Ziel eine Order. Alle zusammen
  verlieren beim SL den eingestellten Betrag. Im Verlauf steht es als ein Trade, zum Beispiel „TP1, Rest SL“.
- **Kursunterschied ausgleichen** (anfangs aus): Der Kurs im Stream (z. B. Binance) weicht vom Broker ab. An = der Bot misst den
  Unterschied und verschiebt Einstieg, SL und TP darum. Aus = genau die Zahlen aus dem Stream.
- **Bot lernt selbst (ATR):** ATR ist die durchschnittliche Größe einer Kerze. Der SL liegt 1 bis 2,5 ATR weg, der TP 1- bis 3-mal so weit.
  Alle 16 Kombinationen laufen auf Papier mit, und der Bot nimmt immer öfter die beste. Gerechnet wird in der Zeitebene des Signals.
- **Meine ATR-Werte:** Zeitebene, Periode und Faktoren. Beispiel M15, 14, SL 1,5x, TP 2x.
- **Meine Prozent-Werte:** fester Abstand in Prozent vom Kurs. Beispiel SL 1 %, TP 1,5 %.
- **Streams Mitte / eng / weit:** aus den Werten der zustimmenden Streams (Median / nächste / fernste).
- **Take-Profit-Regel (Chance-Risiko):** „fest 1 : x“ setzt den TP genau x-mal so weit weg wie den SL. „mindestens 1 : x“ lässt
  den TP, wenn er weit genug weg ist, sonst wird er weiter weg gesetzt. Hat ein Stream nur einen SL, reicht das dann.
- Auf Papier laufen bei jeder Abstimmung **alle** Varianten mit, auch deine. So sieht man, welche besser ist.

## Tradegröße (im Bedienfenster)
- **Festes Risiko in USD** (Standard): zum Beispiel 100. Der Bot rechnet die Lot bei jedem Trade so aus, dass beim SL etwa dieser Betrag
  verloren geht, egal welcher Markt und wie weit der SL weg ist. Es wird abgerundet, bei schnellen Sprüngen kann es mehr werden.
- **Spreadfilter je Markt:** Reiter „Märkte und Lot“, in Punkten wie in MetaTrader. Automatisch misst der Bot alle 6 Stunden den normalen
  Spread der letzten 7 Tage und handelt nicht ab „Zu hoch ab“. Ohne Haken gilt „Eigener Wert“, 0 = aus. Dazu gilt „Spread bis x % vom SL“.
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

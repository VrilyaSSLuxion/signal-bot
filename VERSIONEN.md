# Versionen

## V5.2 (02.01.2027)
- Neue Spalte „Lot“ bei Trades und Signalen. Ist ein Teil beim Ziel schon zu, steht da zum Beispiel „0.88 von 1.33“
- Knöpfe bei den Livestreams geordnet: Alle, Krypto mit seinen Coins, Forex mit XAG (Silber) und XAU (Gold). „Krypto“ und „Forex“ filtern die ganze Gruppe
- Tabelle „Märkte“ in derselben Ordnung, mit einer Summe für Krypto und für Forex

## V5.1.1 (02.01.2027)
- Neuer Stream Nr. 77: TradeVector Labs „BTC Whale Watch“ mit Einstieg, Stop-Loss und drei Zielen
- Steht in der Tafel „Closed at stop“, gilt das alte Signal nicht mehr
- Ziele werden auch gelesen, wenn sie als Kacheln unter TP1, TP2, TP3 stehen
- Alle Streams handeln jetzt auf dem Demo-Konto, nur die Heatmap Nr. 72 nicht

## V5.1 (02.01.2027)
- Einrichtung mit Vorschaubildern: 14 Fragen, zu jeder Auswahl eine Karte mit Bild, zum Beispiel wo Einstieg, Stop-Loss und Ziel liegen
- Kachel „Internet“ zeigt, welches Netz verbunden ist (Hausnetz oder Handy), die Geschwindigkeit wird je Netz gemerkt
- Neu einstellbar: Stop-Order, wenn der Kurs noch nicht am Einstieg ist
- Der Kerzenvergleich lässt sich abschalten, dann zählen wieder nur Uhr und Kurs
- Spalte „Erkannt an“ bei Trades und Signalen: über Kerzen, Uhr, Kurs oder YouTube. Im Signalfenster steht auch, was nicht ging
- Der Kursunterschied zum Broker wird jetzt auch an den Kerzen gemessen, wenn im Bild kein Kurs steht

## V5.0 (02.01.2027)
- Fenster mit dem Screenshot: rechts der Kurs von jetzt in groß, der Abstand zu Einstieg, Stop-Loss und Take-Profit und ein kleiner Live-Chart (M1, M5, M15, H1)
- Dort steht auch, ob der Kurs seit dem Signal schon am Stop-Loss oder am Take-Profit 1 war
- Neue Gruppe „Live-Trading“ für Streams, in denen Menschen handeln, mit eigenem Filterknopf
- Silber (XAG) kann gelesen und gehandelt werden, sobald es bei den Märkten angekreuzt ist
- Neuer Leser für Trader, bei denen die Position im MetaTrader-Chart steht
- Neue Streams, zuerst nur auf Papier: Ocs Ai Trader Gold+Silber, Sin City Crypto, God of Finance, Pro Liquidity Fx

## V4.9 (02.01.2027)
- Kerzenvergleich: Der Bot legt die echten Kerzen auf den Chart im Stream. Liegen sie genau übereinander und sind die neuesten schon da, ist der Stream live, egal welche Uhrzeit oder Zeitzone dort steht
- Fehlen die neuesten Kerzen, gilt das Bild als alt und wird nicht gehandelt
- Sind die neuesten Kerzen im Bild, muss YouTube vor einem Signal nicht mehr gefragt werden. Uhr und Kurs zählen nur noch, wenn die Kerzen nicht erkennbar sind
- Spalte „Live“ zeigt „✔ Kerzen“

## V4.8 (02.01.2027)
- Einführung ins Programm: Knopf „?“ oben, beim ersten Start kommt sie von selbst
- Rundgang: zeigt Schritt für Schritt auf jedes Feld und erklärt, was es bewirkt und was gerade eingestellt ist (kurz oder ganz)
- Einrichtung: fragt die wichtigsten Einstellungen mit Auswahlkarten ab, gespeichert wird erst mit „Übernehmen“
- Hilfe „Was macht was?“ mit Suche, zu jedem Thema „Zeig mir, wo das ist“
- Zeichnungen zu Limit oder Markt, mehreren Zielen und Martingale
- Vorschau nutzt die ganze Fensterbreite
- Beschreibung auf GitHub mit Bildern von allen Bereichen
- Behoben: Bremst YouTube die Live-Prüfung („Too Many Requests“), macht der Bot jetzt eine Pause, statt immer weiter zu fragen. Auch nach einem Neustart öffnet er die Streams, die kurz vorher noch live waren

## V4.7 (01.01.2027)
- Statuszeile oben: welcher Stream gerade gelesen wird, der wievielte Durchlauf heute, Fortschrittsbalken und geschätzte Restzeit
- Klick darauf zeigt alle Streams mit Stand und die letzten Durchläufe mit Dauer
- Knopf „In YouTube öffnen“ auch im Bild zu einem Signal oder Trade
- Behoben: Das Bedienfenster konnte beim Schließen hängen bleiben

## V4.6 (01.01.2027)
- Jede Meldung rechts unten hat ein ✕ zum Wegklicken, die übrigen rücken nach

## V4.5 (01.01.2027)
- Historie: neuer Knopf „Gesamt“, alle Streams über die ganze Zeit mit Quote, Ergebnis, Schnitt je Trade und Profit-Faktor
- Neue Spalte „Martingale“ bei den Trades, zum Beispiel „3 von 9“
- Maus auf einer Kachel zeigt den ganzen Text, „Letztes Signal“ passt wieder hinein
- „Streams bearbeiten“ lässt sich per Klick auf den Spaltentitel sortieren
- Doppelklick auf den Strich: Die Spalte wird so breit wie ihr Inhalt, nicht wie der Titel
- Neue Leser für kleine Dreiecke (Market Liberator) und Punkte (AutoFX, mit Stop-Loss)
- Behoben: Kanal-Links wurden nie als live erkannt
- Behoben: Kurse wie „48.961.98“ werden richtig als 48.961,98 gelesen
- Neue Streams 67 bis 72, Market Liberator (67) handelt auf dem Demo-Konto mit

## V4.4 (01.01.2027)
- Nur echte Livestreams: Der Bot fragt YouTube regelmäßig und direkt vor jedem Signal, ob der Stream wirklich live ist. Aufzeichnungen handelt er nicht
- Wechselt ein Kanal den Livestream, findet der Bot den neuen Link selbst, wenn er eindeutig ist. Sonst kommt eine Meldung
- Meldung auch, wenn ein Stream lange nicht lesbar ist
- „Nur manchmal live“ für Kanäle, die nicht dauernd senden. Wie oft nachgesehen wird, ist einstellbar
- Stream-Listen nach dem Alphabet, zwei Märkte in einem Stream heißen jetzt 1a und 1b
- Sechs neue Streams (erst nur auf Papier), neuer Leser für feste Sätze im Bild

## V4.3 (01.01.2027)
- Behoben: Falsch gelesene Ziffern (zum Beispiel 45.803 statt 48.803). Der Bot vergleicht jede Zahl mit der Preisskala im Chart, berichtigt sie oder liest noch einmal
- Dadurch keine doppelten Signale mehr aus demselben Schild

## V4.2 (01.01.2027)
- Spaltenbreite in allen Tabellen mit der Maus ziehen, Doppelklick auf den Strich passt sie an. Die Breiten bleiben gespeichert
- Gekürzter Text erscheint ganz, wenn die Maus darauf bleibt
- Signal-Fenster mit Tabs: ein neues Signal ersetzt das alte nicht mehr
- Risk-Reward groß im Signal-Fenster, unter jedem Ziel und in der Meldung, dazu Risiko und Gewinn in USD
- Stop-Order (Buy-Stop, Sell-Stop) im Signal-Fenster und im MT5-Dashboard
- Ergebnis: echte Trades mit USD und R, sonst der Grund in Klammern. Echte Trades sind golden hervorgehoben
- Behoben: Beim Durchschalten wurden gute Signale mit „SL war schon erreicht“ verworfen, weil der Kurs vor dem Signal mitzählte

## V4.1 (01.01.2027)
- Kachel „Speicher“: wie voll der Arbeitsspeicher ist. Anklicken zeigt, welches Programm wie viel braucht

## V4 (01.01.2027)
- Signale auf Knopfdruck in MT5 übertragen, als Limit-Order oder zum Marktpreis: im Fenster vom Screenshot, in der Spalte „In MT5“ oder mit dem neuen Dashboard direkt in MT5
- „Kurs schon weiter“ einstellbar: Limit-Order am Einstieg, sofort zum Marktpreis, oder nah dran Markt und sonst Limit
- Mehrere Trades je Stream, Martingale mit eigener Leiter für jeden Trade
- Durchschalten: wenige Fenster offen, alle Streams werden reihum gelesen, Abstand einstellbar
- Knopf „Meldungen“ mit allen früheren Meldungen
- Bilder mit Plus, Minus und Einpassen, Streamnummer im Screenshot, neues Bild in 1080p auf Wunsch
- Kursausgleich: Vergleich mit und ohne auf Papier (Reiter „Auswertung“)
- Neuer Stil in Schwarz, Violett und Gold
- Behoben: grüne Felder der ForexLia-Tabelle galten als Kaufsignal, alte Schilder wurden als neu gemeldet, Durchschalten stand bei vollem Speicher still

## V3.1 (28.12.2026)
- „TP1, Rest SL“ wird richtig angezeigt, auch wenn der Rest vor TP1 am SL war
- Ein Ziel, das beim Einstieg schon so gut wie erreicht ist, wird übersprungen, seine Lot geht an die anderen Ziele

## V3 (27.12.2026)
- Mehrere Ziele (TP1, TP2, TP3): Die Position wird aufgeteilt, der Verlust beim SL bleibt zusammen der eingestellte Betrag
- Signale gelten, solange SL und letztes Ziel nicht erreicht sind: besserer Kurs = sofort, schlechterer Kurs = Limit-Order
- Prüfung, ob ein Stream wirklich live ist (Uhr und Kurs im Bild), Spalte „Live“
- Screenshot bei jedem neuen Signal
- Spreadfilter automatisch aus den gemessenen Werten der letzten 7 Tage
- Neue Gruppe Heatmap und Orderbuch zum Ansehen
- 480p von selbst, wenn es für die Texterkennung reicht
- Schwache Streams werden nur noch auf Wunsch stummgeschaltet, Martingale bis 20 Stufen
- Pulsierender Punkt, unterstrichene Überschriften, Märkte nach Alphabet, Streams mit einem Klick an und aus

## V2 (27.12.2026)
- Festes Risiko in USD je Trade, die Lot rechnet der Bot aus
- Spreadfilter in Punkten für jeden Markt
- Handelszeiten von/bis
- Historie nach Tagen, Wochen und Monaten, beste Handelszeiten, Auswertung je Stream mit Ein- und Ausschalten
- Anzeige des Internetverbrauchs, unscharfe Streams werden repariert statt geschlossen
- Durchschalten wartender Streams, später entdeckte Signale, Limit-Orders (anfangs aus)
- Neu laden nach 120 Sekunden Stillstand, frischer Neustart alle 12 Stunden
- Streams nach Signal-Streams und EA-Bots filtern, Long grün und Short rot, Bereiche einzeln groß zeigen

## V1 (27.12.2026, nachts)
- Erste gesicherte Version: 35 Streams, 7 Märkte, Bedienfenster, Demo-Trades, Martingale, Lernen von SL und TP

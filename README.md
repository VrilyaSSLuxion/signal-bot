# Signal-Bot

Liest Handelssignale aus YouTube-Livestreams (Texterkennung), stimmt sie ab, verfolgt sie auf Papier und handelt sie auf Wunsch in
MetaTrader 5. Er verweigert jedes Konto, das kein Demo-Konto ist. Nur für Windows, mit Microsoft Edge und Python 3.14.
Keine Anlageberatung, ohne Gewähr. Das Projekt gehört zu keinem der gelisteten Kanäle, die Signale stammen von deren Betreibern.

![Bedienfenster](docs/bedienfenster.png)

Alle Zahlen in den Bildern stammen von einem Demo-Konto. Sie sagen nichts über künftige Ergebnisse.

## Starten

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
BOT_STARTEN.bat
```

Den Pfad zu MetaTrader in `config.yaml` anpassen. Bedienung: [ANLEITUNG.md](ANLEITUNG.md), Neuerungen: [VERSIONEN.md](VERSIONEN.md).
Jede Version hat einen Tag (V1, V2, ...).

## Einführung ins Programm

Beim ersten Start und jederzeit über den Knopf „?“. Der **Rundgang** zeigt auf jedes Feld und erklärt, was es bewirkt und was gerade eingestellt ist.

![Rundgang](docs/bilder/rundgang.png)

Die **Einrichtung** fragt die wichtigsten Einstellungen nacheinander ab. Zu jeder Auswahl zeigt ein Bild, wo der Bot einsteigt und wo Stop-Loss
und Ziel liegen. Gespeichert wird erst am Ende.

![Einrichtung](docs/bilder/einrichtung.png)

In der **Hilfe** lässt sich jede Funktion nachschlagen.

![Hilfe](docs/bilder/hilfe.png)

## Signal mit Bild, Einstieg, Stop-Loss und Take-Profit

Zu jedem neuen Signal speichert der Bot ein Bild des Streams. Darunter stehen die gelesenen Werte, man kann sie ändern und das Signal selbst
nach MetaTrader übertragen: zum Marktpreis, als Limit- oder als Stop-Order. Rechts steht der Kurs von jetzt
mit einem kleinen Live-Chart und dem Abstand zu Einstieg, Stop-Loss und Take-Profit. Das Beispiel zeigt den Livestream von Sniperiq.

![Signal](docs/bilder/signal.png)

Bei jedem Signal kommt rechts unten eine Meldung, mit Knöpfen für das Bild und für YouTube.

![Meldung](docs/bilder/meldung.png)

## Livestreams

Alle Streams mit letztem Signal und Stand, auch nach Art sortiert: Signale, Live-Trading, EA-Bots und Heatmaps. Der Bot prüft, ob sie wirklich live
sind: Er vergleicht die Kerzen im Bild mit den echten Kerzen, dazu Uhr und Kurs. Aufzeichnungen handelt er nicht.

![Livestreams](docs/bilder/livestreams.png)

Nur wenige Streams sind gleichzeitig offen, der Bot liest sie reihum. Ein Klick auf die Statuszeile oben zeigt, wie weit er ist.

![Durchläufe der Streams](docs/bilder/durchlaeufe.png)

Die Vorschau zeigt ein kleines Bild von jedem Stream.

![Vorschau](docs/bilder/vorschau.png)

## Einstellungen

| Einstellung | Was sie bewirkt |
|---|---|
| Signal auslösen | Jeder Stream einzeln, oder erst wenn 2 bis 6 Betreiber dieselbe Richtung melden |
| Kurs schon weiter: Limit-Order | Der Bot wartet, bis der Kurs zum Einstieg des Streams zurückkommt. Kommt er nicht, gibt es keinen Trade |
| Kurs schon weiter: Marktpreis | Er steigt sofort ein, aber zum schlechteren Preis |
| Kurs schon weiter: nah dran | Sofort, solange erst ein kleiner Teil des Weges bis TP1 geschafft ist, sonst Limit-Order |
| Kurs noch davor | Sofort zum Marktpreis, oder als Stop-Order, die erst beim Einstieg des Streams ausgelöst wird |
| SL und TP | Genau vom Stream, vom Bot gelernt (ATR), eigene ATR-Werte oder eigene Prozente |
| Bei TP1, TP2, TP3 | Der Trade wird auf mehrere Ziele verteilt, zusammen riskieren sie nur den eingestellten Betrag |
| Tradegröße | Festes Risiko in USD, Risiko in Prozent vom Konto oder feste Lotgröße |
| Martingale | Nach einem Verlust größer weiter. Vorsicht: Eine Pechsträhne wird sehr teuer |
| Kursunterschied | Gleicht den Unterschied zwischen dem Kurs im Stream und dem Kurs beim Broker aus |
| Kerzen vergleichen | Erkennt alte Aufnahmen am Kerzenmuster. Abgeschaltet zählen nur Uhr und Kurs im Bild |

![Einstellungen](docs/bilder/einstellungen.png)

<details>
<summary>Weitere Reiter: Märkte und Lot, Zeiten und Internet, Streams bearbeiten, Auswertung</summary>

![Märkte und Lot](docs/bilder/maerkte_lot.png)
![Zeiten und Internet](docs/bilder/zeiten_internet.png)
![Streams bearbeiten](docs/bilder/streams_bearbeiten.png)
![Auswertung](docs/bilder/auswertung.png)

</details>

## Trades, Historie und Handelszeiten

Goldene Zeilen sind echte Trades auf dem Demo-Konto. „Limit-Order wartet“ heißt: Die Order liegt beim Broker, ist aber noch nicht ausgeführt.
„Erkannt an“ sagt, woran der Bot den Stream als live erkannt hat.

![Trades und Signale](docs/bilder/trades.png)

Die Historie zeigt Ergebnisse je Tag, Woche, Monat oder über die ganze Zeit.

![Historie](docs/bilder/historie.png)

<details>
<summary>Gesamtübersicht, einzelne Streams, beste Handelszeiten, Meldungen</summary>

![Gesamtübersicht](docs/bilder/historie_gesamt.png)
![Einzelne Streams](docs/bilder/einzelne_streams.png)
![Beste Handelszeiten](docs/bilder/handelszeiten.png)
![Meldungen](docs/bilder/meldungen.png)

</details>

# Signal-Bot

Liest Handelssignale aus YouTube-Livestreams (Texterkennung), stimmt sie ab, verfolgt sie auf Papier und handelt sie auf Wunsch in
MetaTrader 5. Er verweigert jedes Konto, das kein Demo-Konto ist. Nur für Windows, mit Microsoft Edge und Python 3.14.
Keine Anlageberatung, ohne Gewähr. Das Projekt gehört zu keinem der gelisteten Kanäle, die Signale stammen von deren Betreibern.

![Bedienfenster](docs/bedienfenster.png)

**V3:** mehrere Ziele (TP1 bis TP3) mit festem Verlust beim SL, Limit-Order am Einstieg des Streams, Prüfung ob ein Stream wirklich live
ist, automatischer Spreadfilter, Screenshot bei jedem Signal, Historie und Auswertung je Stream.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
BOT_STARTEN.bat
```

Bedienung: [ANLEITUNG.md](ANLEITUNG.md), Neuerungen: [VERSIONEN.md](VERSIONEN.md). Den Pfad zu MetaTrader in `config.yaml` anpassen.
Jede Version hat einen Tag (V1, V2, ...).

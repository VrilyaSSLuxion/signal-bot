"""Farben und Schrift des Bedienfensters, im Stil von ARGOS-Tracker und ABEM Vault: schwarz, violett, gold."""
FONT = "Segoe UI"
BG, CARD, HEAD = "#0b0b0f", "#15121b", "#211530"     # Fenster, Flächen, Kopfzeilen
LINE, GRID, EDGE = "#33243f", "#35263f", "#84329b"     # Eingabefelder, Tabellenlinien, Rahmen
REAL = "#2b2413"                                       # Zeile eines Trades, der wirklich in MT5 war
SELECT, BAD = "#4a2560", "#7a2327"                      # gewählte Zeile, ungültige Eingabe
TEXT, DIM = "#f2f2f2", "#a99bb5"
GOLD, BORDER, DARK = "#f6c453", "#d4a017", "#1d1526"   # Überschriften und Links, Knopfrahmen, Knöpfe
BLUE = GOLD                                             # Hervorhebung, hieß früher so
PAPER_GOOD, PAPER_BAD = "#7f9f8c", "#a9797d"              # Ergebnisse nur auf Papier, blasser als echtes Geld
GREEN, RED, AMBER = "#22b573", "#e5484d", "#f0a020"


def paint(button, color: str) -> None:
    """Knopf einfärben: dunkel mit goldener Schrift, gewählt gold mit dunkler Schrift, sonst farbig mit weißer."""
    quiet = color in (LINE, HEAD, DARK)
    back, front = (DARK, GOLD) if quiet else (GOLD, BG) if color == GOLD else (color, "white")
    ring = BORDER if quiet else back  # Windows zeichnet den Rahmen nur bei default="active"
    button.config(bg=back, fg=front, activebackground=back, activeforeground=front, highlightbackground=ring, highlightcolor=ring, default="active")

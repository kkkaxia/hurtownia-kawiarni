"""Kolory i czcionki animacji, takie same jak na banerze w README.

Wykresy w dokumentacji i w Power BI mają osobny styl w module styl_wykresow.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
from matplotlib import font_manager

ATRAMENT, PAPIER, ZOLTY = "#1e2648", "#f6f1e6", "#ffa21f"
TEKST2, SIATKA, NEUTRALNY = "#656b85", "#ddd6c7", "#b9bccb"
NIEBIESKI, POMARANCZOWY = "#3d52a8", "#d9560b"
MONO = "IBM Plex Mono"


def ustaw_styl() -> None:
    """Wczytuje czcionki z pakietu i ustawia wygląd rysunku."""
    for plik in (Path(__file__).parent / "fonts").glob("*.ttf"):
        font_manager.fontManager.addfont(str(plik))
    mpl.rcParams.update({
        "font.family": "Archivo", "font.size": 11, "text.color": ATRAMENT,
        "figure.facecolor": PAPIER, "axes.facecolor": PAPIER, "axes.axisbelow": True,
        "xtick.color": TEKST2, "ytick.color": TEKST2, "xtick.major.size": 0, "ytick.major.size": 0,
        "lines.solid_capstyle": "round",
    })

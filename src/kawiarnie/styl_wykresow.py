"""Wspólny styl wykresów matplotlib: ta sama paleta co w dokumentacji i w Power BI.

Użycie:
    from kawiarnie.styl_wykresow import ustaw_styl, KOLORY, TYP_LOKALU, format_liczby
    ustaw_styl()
"""
from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter

NIEBIESKI, BURSZTYN, MORSKI, FIOLET = "#2F6DB5", "#E0982A", "#2A9D8F", "#8A5FBF"
KOLORY = [NIEBIESKI, BURSZTYN, MORSKI, FIOLET]
TYP_LOKALU = {"centrum": NIEBIESKI, "kampus": BURSZTYN, "galeria": MORSKI, "dworzec": FIOLET}
STRATA, NEUTRALNY = "#B3392F", "#9AA5B1"
GRANAT, TEKST, TEKST2, LINIA = "#1F3A5F", "#1F2933", "#5B6776", "#D5DBE3"
SKALA = LinearSegmentedColormap.from_list(
    "kawiarnie", ["#EAF1F9", "#C9DCF0", "#A3C3E4", "#79A6D5", "#5188C4", "#2F6DB5", "#245591", "#1F3A5F"]
)


def ustaw_styl(folder_czcionek: str | Path | None = None) -> None:
    """Ustawia czcionkę, kolory i siatkę dla wszystkich wykresów w sesji."""
    rodzina = "DejaVu Sans"
    if folder_czcionek:
        for plik in Path(folder_czcionek).glob("IBMPlexSans-*.ttf"):
            font_manager.fontManager.addfont(str(plik))
            rodzina = "IBM Plex Sans"
    mpl.rcParams.update({
        "font.family": rodzina, "font.size": 9.5, "text.color": TEKST,
        "figure.figsize": (7.2, 3.6), "figure.dpi": 130, "savefig.dpi": 300, "savefig.bbox": "tight",
        "figure.facecolor": "white", "axes.facecolor": "white",
        "axes.prop_cycle": mpl.cycler(color=KOLORY),
        "axes.edgecolor": LINIA, "axes.linewidth": 0.8, "axes.labelcolor": TEKST2, "axes.labelsize": 9,
        "axes.titlesize": 11, "axes.titleweight": "semibold", "axes.titlecolor": GRANAT,
        "axes.titlelocation": "left", "axes.titlepad": 10,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True,
        "grid.color": LINIA, "grid.linewidth": 0.6,
        "xtick.color": TEKST2, "ytick.color": TEKST2, "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
        "xtick.major.size": 0, "ytick.major.size": 0,
        "lines.linewidth": 2.0, "lines.solid_capstyle": "round", "patch.linewidth": 0,
        "legend.frameon": False, "legend.fontsize": 8.5, "pdf.fonttype": 42, "svg.fonttype": "none",
    })


def format_liczby(po_przecinku: int = 0, sufiks: str = "") -> FuncFormatter:
    """Polski zapis liczb na osi: spacja co trzy cyfry i przecinek dziesiętny."""
    def _f(x: float, _pos: int) -> str:
        tekst = f"{x:,.{po_przecinku}f}".replace(",", "\u00a0").replace(".", ",")
        return tekst + sufiks
    return FuncFormatter(_f)


def opisz_slupki(ax: plt.Axes, po_przecinku: int = 0, sufiks: str = "") -> None:
    """Podpisuje słupki wartościami, gdy słupków jest niewiele."""
    f = format_liczby(po_przecinku, sufiks)
    for kontener in ax.containers:
        ax.bar_label(kontener, labels=[f(v, 0) for v in kontener.datavalues], padding=3, fontsize=8.5, color=TEKST2)

"""Polski zapis liczb w dokumentach."""

from __future__ import annotations

import re

import pandas as pd


def pl(x: float, digits: int = 0) -> str:
    """Zapis ze spacją co trzy cyfry i przecinkiem dziesiętnym, np. 301 988 albo 34,67."""
    x = round(x, digits) + 0.0  # + 0.0 usuwa zapis -0
    return f"{x:,.{digits}f}".replace(",", " ").replace(".", ",")


def change(x: float, digits: int = 1) -> str:
    """Zmiana procentowa ze znakiem, np. +5,7%."""
    return ("+" if x > 0 else "") + pl(x, digits) + "%"


def tex(text: str) -> str:
    """Tekst bezpieczny dla LaTeX. Spacja w liczbie i przed jednostką staje się niełamliwa."""
    text = re.sub(r"([%&_#])", r"\\\1", text)
    return re.sub(r"(?<=\d) (?=\d{3}\b|zł|mln|tys)", "~", text)


def markdown_table(df: pd.DataFrame, digits: dict[str, int] | None = None) -> str:
    """Tabela Markdown z polskim zapisem liczb. Kolumna ma tyle miejsc po przecinku, ile potrzebuje (najwyżej 4)."""
    digits = {c: max((len(f"{v:.4f}".rstrip("0").partition(".")[2]) for v in df[c].dropna()), default=0)
              for c in df.select_dtypes("float").columns} | (digits or {})

    def cell(col: str, v: object) -> str:
        if v is None or v != v:
            return ""
        if isinstance(v, bool):
            return "tak" if v else "nie"
        if isinstance(v, float):
            return pl(v, digits.get(col, 2))
        return str(v).replace("|", "/")

    align = ["---:" if pd.api.types.is_numeric_dtype(df[c]) and df[c].dtype != bool else "---" for c in df.columns]
    rows = ["| " + " | ".join(cell(c, v) for c, v in zip(df.columns, r, strict=True)) + " |" for r in df.itertuples(index=False)]
    return "\n".join(["| " + " | ".join(df.columns) + " |", "| " + " | ".join(align) + " |", *rows])

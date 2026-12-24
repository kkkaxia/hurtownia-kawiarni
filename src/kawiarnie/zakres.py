"""Zakres produktów objętych promocją lub zmianą ceny."""

from __future__ import annotations

import numpy as np
import pandas as pd


def scope_mask(scope: str, products: pd.DataFrame) -> np.ndarray:
    """Zamienia zapis zakresu, np. „kategoria:Kawa,P012”, na maskę produktów."""
    mask = np.zeros(len(products), dtype=bool)
    for part in str(scope).split(","):
        part = part.strip()
        if part == "wszystkie":
            mask[:] = True
        elif part.startswith("kategoria:"):
            mask |= (products.category_name == part.removeprefix("kategoria:")).to_numpy()
        else:
            mask |= (products.product_id == part).to_numpy()
    return mask

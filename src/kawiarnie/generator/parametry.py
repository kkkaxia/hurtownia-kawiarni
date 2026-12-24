"""Założenia biznesowe generatora. Kalibracja zmienia tylko ten plik."""

from __future__ import annotations

import numpy as np

# --- Popyt -----------------------------------------------------------------
BASE_SCALE = 0.955
YEARLY_TREND = 0.07
DAY_NOISE = 0.07          # dodatkowy szum dnia ponad rozkład Poissona (daje rozkład ujemny dwumianowy)
STORE_TYPES = ["centrum", "kampus", "galeria", "dworzec"]

DAY_OF_WEEK = {
    "centrum": [0.88, 0.90, 0.94, 0.98, 1.18, 1.25, 0.95],
    "kampus": [1.15, 1.20, 1.20, 1.15, 1.00, 0.55, 0.45],
    "galeria": [0.88, 0.86, 0.90, 0.95, 1.08, 1.45, 0.98],
    "dworzec": [1.05, 0.95, 0.95, 1.02, 1.25, 0.90, 0.98],
}
MONTH = {
    "centrum": [0.88, 0.90, 0.96, 1.00, 1.06, 1.08, 1.12, 1.12, 1.02, 0.98, 0.93, 1.02],
    "kampus": [1.0] * 12,
    "galeria": [0.95, 0.93, 0.96, 0.98, 0.98, 0.95, 0.93, 0.95, 0.98, 1.02, 1.10, 1.28],
    "dworzec": [0.93, 0.94, 0.98, 1.00, 1.02, 1.04, 1.06, 1.04, 1.02, 1.00, 0.97, 1.03],
}
CAMPUS_PERIOD = {
    "zajęcia": 1.0, "sesja": 1.12, "przerwa semestralna": 0.60, "ferie świąteczne": 0.40, "wakacje letnie": 0.46,
}
CAMPUS_JULY = 0.50        # w lipcu sesja trwa, ale większość studentów już wyjechała
NON_TRADING_SUNDAY = 0.72
TRADING_SUNDAY = 1.15
HOLIDAY = {"centrum": 0.90, "kampus": 0.35, "galeria": 0.60, "dworzec": 0.80}
DAY_BEFORE_HOLIDAY = {"centrum": 1.05, "kampus": 0.90, "galeria": 1.10, "dworzec": 1.22}
CHRISTMAS_EVE, NEW_YEARS_EVE = 0.45, 0.80
RAIN = {"centrum": -0.14, "kampus": -0.04, "galeria": 0.09, "dworzec": -0.02}
HOT_DAY = {"centrum": -0.06, "kampus": -0.05, "galeria": 0.05, "dworzec": -0.02}
JUWENALIA = 1.35
PROMO_TRAFFIC = 0.05      # promocja przyciąga trochę więcej klientów
PROMO_ELASTICITY = 2.4    # rabat 20% zwiększa wagę produktu o 48%

# Udział godzin w ruchu dnia; godziny poza czasem otwarcia są zerowane.
HOURS = {
    "centrum": {7: 5, 8: 8, 9: 9, 10: 9, 11: 8, 12: 9, 13: 9, 14: 8, 15: 9, 16: 10, 17: 9, 18: 7, 19: 5, 20: 3},
    "kampus": {7: 6, 8: 13, 9: 14, 10: 13, 11: 11, 12: 9, 13: 8, 14: 7, 15: 6, 16: 5, 17: 4, 18: 3, 19: 2},
    "galeria": {9: 4, 10: 7, 11: 9, 12: 10, 13: 10, 14: 10, 15: 11, 16: 12, 17: 12, 18: 10, 19: 7, 20: 4},
    "dworzec": {6: 9, 7: 13, 8: 11, 9: 7, 10: 5, 11: 5, 12: 6, 13: 6, 14: 7, 15: 10, 16: 11, 17: 9, 18: 6, 19: 4, 20: 3, 21: 2},
}
WEEKEND_HOURS = {
    "centrum": {8: 3, 9: 6, 10: 10, 11: 12, 12: 12, 13: 11, 14: 11, 15: 12, 16: 11, 17: 9, 18: 7, 19: 5, 20: 3},
    "kampus": {8: 4, 9: 8, 10: 12, 11: 13, 12: 12, 13: 11, 14: 10, 15: 9, 16: 8, 17: 6, 18: 4, 19: 3},
}

# --- Cele wizyty -----------------------------------------------------------
PURPOSES = ["szybka kawa", "kawa ze słodkim", "śniadanie", "praca z laptopem", "lunch",
            "spotkanie we dwoje", "ochłoda", "deser", "zakupy do domu"]  # fmt: skip
PURPOSE_BY_PART = {  # rano, południe, popołudnie, wieczór
    "szybka kawa": [0.34, 0.20, 0.20, 0.18],
    "kawa ze słodkim": [0.26, 0.12, 0.13, 0.08],
    "śniadanie": [0.24, 0.06, 0.01, 0.01],
    "praca z laptopem": [0.08, 0.12, 0.16, 0.13],
    "lunch": [0.00, 0.28, 0.07, 0.05],
    "spotkanie we dwoje": [0.03, 0.08, 0.16, 0.24],
    "ochłoda": [0.02, 0.06, 0.09, 0.11],
    "deser": [0.02, 0.06, 0.16, 0.18],
    "zakupy do domu": [0.010, 0.015, 0.020, 0.020],
}
PURPOSE_BY_STORE = {
    "centrum": {"spotkanie we dwoje": 1.25, "deser": 1.2},
    "kampus": {"praca z laptopem": 1.8, "lunch": 1.2, "spotkanie we dwoje": 0.8, "deser": 0.8},
    "galeria": {"deser": 1.4, "spotkanie we dwoje": 1.35, "zakupy do domu": 2.0, "śniadanie": 0.7},
    "dworzec": {"szybka kawa": 1.5, "śniadanie": 1.25, "praca z laptopem": 0.45, "spotkanie we dwoje": 0.5},
}
PURPOSE_MEMBER = {"szybka kawa": 0.82, "kawa ze słodkim": 1.15, "śniadanie": 1.12, "deser": 1.15, "praca z laptopem": 1.1}

# Cel wizyty składa się z miejsc w koszyku: (grupa produktów, szansa).
SLOTS = {
    "szybka kawa": [("kawa_szybka", 1.00), ("słodkie_małe", 0.22), ("woda", 0.06)],
    "kawa ze słodkim": [("kawa_mleczna", 1.00), ("słodkie", 1.00), ("woda", 0.08)],
    "śniadanie": [("śniadanie", 1.00), ("kawa_śniadaniowa", 0.72), ("herbata", 0.14), ("sok", 0.26), ("słodkie_małe", 0.16)],
    "praca z laptopem": [("kawa_duża", 1.00), ("herbata", 0.18), ("woda", 0.34), ("ciasto", 0.28), ("kanapka", 0.26)],
    "lunch": [("lunch", 1.00), ("woda", 0.42), ("lemoniada", 0.26), ("kawa_szybka", 0.38), ("ciasto", 0.10)],
    "spotkanie we dwoje": [("kawa_mleczna", 1.00), ("kawa_druga", 0.72), ("herbata", 0.30), ("ciasto", 0.72), ("ciasto_drugie", 0.34)],
    "ochłoda": [("zimne", 1.00), ("zimne_drugie", 0.36), ("kawa_zimna", 0.30), ("słodkie_małe", 0.16)],
    "deser": [("ciasto", 1.00), ("kawa_mleczna", 0.58), ("gorące_słodkie", 0.24), ("herbata", 0.20)],
    "zakupy do domu": [("dom", 1.00), ("kawa_szybka", 0.45)],
}
EXTRA_ITEM = 0.08         # przypadkowy dodatek do paragonu
MEMBER_SLOT_BONUS = 1.40  # członek programu częściej dobiera coś do kawy
SECOND_PIECE = 0.035      # dwie sztuki tego samego produktu

# Wagi produktów w grupach. Powiązania produktów wynikają z tych wag i z celu wizyty.
GROUPS: dict[str, dict[str, float]] = {
    "kawa_szybka": {"P001": 20, "P002": 14, "P003": 22, "P004": 16, "P005": 12, "P006": 7, "P007": 9, "P013": 4, "P014": 2},
    "kawa_mleczna": {"P005": 32, "P006": 26, "P007": 14, "P008": 9, "P009": 8, "P010": 9, "P011": 10, "P019": 4, "P012": 6},
    "kawa_śniadaniowa": {"P005": 26, "P003": 24, "P004": 18, "P006": 16, "P007": 12, "P008": 6},
    "kawa_duża": {"P006": 22, "P007": 22, "P004": 24, "P008": 15, "P003": 12, "P012": 7, "P019": 6, "P013": 5},
    "kawa_druga": {"P005": 24, "P006": 26, "P009": 12, "P003": 10, "P007": 10, "P019": 8, "P010": 8, "P011": 8, "P012": 6},
    "kawa_zimna": {"P012": 40, "P013": 34, "P014": 26},
    "herbata": {"P015": 28, "P016": 22, "P017": 26, "P018": 26},
    "gorące_słodkie": {"P020": 60, "P009": 25, "P018": 20},
    "woda": {"P026": 100},
    "sok": {"P023": 78, "P024": 12, "P025": 10},
    "lemoniada": {"P021": 62, "P022": 45},
    "zimne": {"P021": 30, "P022": 26, "P023": 12, "P024": 16, "P025": 14, "P026": 10},
    "zimne_drugie": {"P021": 22, "P022": 18, "P024": 14, "P025": 14, "P026": 22},
    "słodkie": {"P027": 30, "P028": 17, "P029": 10, "P030": 13, "P031": 11, "P032": 10, "P033": 15},
    "słodkie_małe": {"P027": 34, "P028": 14, "P030": 14, "P031": 10, "P032": 16, "P033": 12},
    "śniadanie": {"P034": 12, "P035": 26, "P036": 14, "P037": 18, "P038": 16, "P039": 16},
    "kanapka": {"P035": 40, "P036": 30, "P037": 30},
    "lunch": {"P040": 32, "P041": 20, "P042": 22, "P043": 28},
    "ciasto": {"P044": 28, "P045": 20, "P046": 22, "P047": 17, "P048": 15},
    "ciasto_drugie": {"P044": 22, "P045": 22, "P046": 22, "P047": 17, "P048": 17},
    "dom": {"P049": 72, "P050": 28},
}

# --- Klienci ---------------------------------------------------------------
N_CUSTOMERS = 2500
MEMBERS_AT_START = 0.52   # część klientów zapisała się przed początkiem 2024 r.
MEMBER_SHARE = {"centrum": 0.385, "kampus": 0.475, "galeria": 0.40, "dworzec": 0.345}
REGULARS_PER_STORE = 1500
ONE_TIME_SHARE = 0.38     # część anonimowych paragonów należy do kart widzianych tylko raz
LEVELS = [("złoty", 12, 0.05), ("srebrny", 6, 0.03), ("brązowy", 0, 0.0)]
LEVEL_WINDOW_DAYS = 90

PAYMENTS = {"Z1": 0.47, "Z2": 0.25, "Z3": 0.13, "Z4": 0.15}
CARD_PAYMENTS = {"Z1", "Z2"}
CHANNELS = {  # K1 na miejscu, K2 na wynos, K3 aplikacja, K4 dostawa
    "szybka kawa": [0.18, 0.66, 0.15, 0.01], "kawa ze słodkim": [0.42, 0.44, 0.12, 0.02],
    "śniadanie": [0.46, 0.36, 0.10, 0.08], "praca z laptopem": [0.94, 0.03, 0.03, 0.00],
    "lunch": [0.56, 0.22, 0.08, 0.14], "spotkanie we dwoje": [0.97, 0.02, 0.01, 0.00],
    "ochłoda": [0.45, 0.44, 0.09, 0.02], "deser": [0.70, 0.18, 0.05, 0.07], "zakupy do domu": [0.10, 0.80, 0.10, 0.00],
}
SUBSTITUTE_SHARE = 0.5    # połowa klientów bierze zamiennik, gdy zabraknie surowca

# --- Błędy w danych źródłowych (udział albo liczba) -------------------------
ERRORS = {
    "R01": 0.0030, "R02": 0.0015, "R03": 0.0005, "R04": 0.0005, "R05": 0.0004, "R06": 0.0003,
    "R07": 0.0015, "R08": 0.0020, "R09": 0.0002, "R10": 0.04, "R11": 25, "R12": 0.03, "R12_year": 8,
    "R13": 40, "R14": 120, "R15": 60,
}  # fmt: skip


def weather_weights(products_temperature: np.ndarray, categories: np.ndarray, t_max: float) -> np.ndarray:
    """Zmienia wagi produktów z temperaturą: upał podnosi napoje zimne, mróz herbatę, czekoladę i wypieki."""
    w = np.ones(len(products_temperature))
    heat, cold = max(t_max - 18.0, 0.0), max(8.0 - t_max, 0.0)
    w[products_temperature == "zimny"] *= (1 + 0.075 * heat) * max(1 - 0.045 * cold, 0.45)
    w[products_temperature == "ciepły"] *= max(1 - 0.018 * heat, 0.6)
    w[categories == "Herbata i czekolada"] *= 1 + 0.045 * cold
    w[categories == "Pieczywo słodkie"] *= 1 + 0.012 * cold
    return w

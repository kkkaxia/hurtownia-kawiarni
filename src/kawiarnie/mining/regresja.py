"""Regresja: prognoza dziennego utargu lokalu na podstawie informacji znanych dzień wcześniej."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
import psycopg
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import ParameterGrid, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from kawiarnie.config import TEST_FROM
from kawiarnie.mining.dane import query, replace_table
from kawiarnie.zakres import scope_mask

log = logging.getLogger(__name__)
SEED = 2025
TARGET = "revenue"
CATEGORICAL = {
    "day_name": "Dzień tygodnia", "academic_period": "Okres akademicki", "store_type": "Typ lokalu",
    "city": "Miasto", "month": "Miesiąc",
}
NUMERIC = {
    "is_holiday": "Święto", "is_day_before_holiday": "Dzień przed świętem", "is_trading_sunday": "Niedziela handlowa",
    "promo_products": "Liczba produktów w promocji", "promo_discount": "Wysokość rabatu w promocji",
    "temperature_max": "Temperatura maksymalna", "precipitation_mm": "Opady", "trend": "Numer dnia (trend)",
    "revenue_last_week": "Utarg w tym samym dniu tydzień wcześniej", "revenue_mean_4": "Średni utarg z 4 takich samych dni tygodnia",
}
FEATURES = [*CATEGORICAL, *NUMERIC]
LABELS = {**CATEGORICAL, **NUMERIC}
BASELINES = {"revenue_last_week": "Ten sam dzień tydzień wcześniej", "revenue_mean_4": "Średnia z 4 tygodni"}
FOREST_GRID = {"min_samples_leaf": [2, 5, 10], "max_features": [0.3, 0.6, 1.0]}
LINEAR, FOREST = "Regresja liniowa", "Las losowy"
N_SPLITS = 5

DAILY_SQL = """
SELECT d.date_key, l.location_key, d.full_date, d.day_name, d.month, d.is_holiday::int, d.is_day_before_holiday::int,
       d.is_trading_sunday::int, d.is_closed, d.academic_period, l.store_id, l.store_name, l.store_type, l.city,
       w.temperature_max, w.precipitation_mm, coalesce(s.revenue, 0) AS revenue
FROM dw.dim_date d
CROSS JOIN dw.dim_location l
JOIN dw.dim_weather w ON w.city = l.city AND w.full_date = d.full_date
LEFT JOIN (SELECT date_key, location_key, sum(net_amount) AS revenue FROM dw.fact_sales GROUP BY 1, 2) s
       ON s.date_key = d.date_key AND s.location_key = l.location_key
WHERE d.date_key > 0 AND l.location_key > 0
ORDER BY d.date_key, l.location_key
"""
PROMO_SQL = """
SELECT promotion_id, valid_from, valid_to, discount, scope_products, scope_stores
FROM dw.dim_promotion WHERE promotion_type = 'rabat na kategorię' ORDER BY promotion_id
"""


def add_promotions(daily: pd.DataFrame, promotions: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """Dodaje liczbę produktów w promocji i wysokość rabatu według kalendarza akcji."""
    out = daily.assign(promo_products=0, promo_discount=0.0)
    for p in promotions.itertuples():
        mask = (out.full_date >= p.valid_from) & (out.full_date <= p.valid_to)
        if p.scope_stores != "wszystkie":
            mask &= out.store_type == p.scope_stores.split(":")[1]
        out.loc[mask, "promo_products"] = int(scope_mask(p.scope_products, products).sum())
        out.loc[mask, "promo_discount"] = p.discount
    return out


def build_dataset(conn: psycopg.Connection) -> pd.DataFrame:
    """Buduje zbiór dzień x lokal. Dni zamknięte są pominięte, bo utarg wynosi wtedy zero z powodu decyzji, a nie popytu."""
    daily = query(conn, DAILY_SQL)
    products = query(conn, "SELECT product_id, category_name FROM dw.dim_product WHERE is_current AND product_key > 0 ORDER BY product_id")
    daily = add_promotions(daily, query(conn, PROMO_SQL), products)
    daily = daily[daily.revenue > 0].reset_index(drop=True)
    daily["trend"] = (pd.to_datetime(daily.full_date) - pd.Timestamp("2024-01-01")).dt.days
    # Poprzednie takie same dni tygodnia, w których lokal był otwarty. Zawsze co najmniej 7 dni wstecz.
    g = daily.groupby(["location_key", "day_name"]).revenue
    daily["revenue_last_week"] = g.shift(1)
    daily["revenue_mean_4"] = g.transform(lambda s: s.shift(1).rolling(4).mean())
    return daily.dropna(subset=["revenue_mean_4"]).reset_index(drop=True)


def split(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Dzieli dane w czasie: uczenie do 30.09.2025, test od 1.10.2025."""
    test = data.full_date >= TEST_FROM
    return data[~test].reset_index(drop=True), data[test].reset_index(drop=True)


def make_model(name: str, **params) -> Pipeline:
    """Tworzy model razem z przygotowaniem cech, które uczy się tylko na danych uczących."""
    encode = ColumnTransformer([
        ("kategorie", OneHotEncoder(handle_unknown="ignore", sparse_output=False), list(CATEGORICAL)),
        ("liczby", StandardScaler(), list(NUMERIC)),
    ])
    if name == LINEAR:
        return Pipeline([("cechy", encode), ("model", LinearRegression())])
    forest = RandomForestRegressor(n_estimators=300, random_state=SEED, n_jobs=-1, **params)
    return Pipeline([("cechy", encode), ("model", forest)])


def scores(actual: pd.Series, predicted: np.ndarray) -> dict[str, float]:
    """MAE, RMSE, R2 i średni błąd procentowy."""
    return {
        "mae": mean_absolute_error(actual, predicted), "rmse": mean_squared_error(actual, predicted) ** 0.5,
        "r2": r2_score(actual, predicted), "mape": float(np.mean(np.abs(actual - predicted) / actual)),
    }


def time_folds(train: pd.DataFrame, n_splits: int = N_SPLITS):
    """Podziały TimeSeriesSplit na datach, żeby wszystkie lokale z jednego dnia trafiały do tej samej części."""
    dates = np.sort(train.full_date.unique())
    for fit, valid in TimeSeriesSplit(n_splits=n_splits, test_size=60).split(dates):
        yield train.full_date.isin(dates[fit]).to_numpy(), train.full_date.isin(dates[valid]).to_numpy()


def cross_validate(train: pd.DataFrame) -> pd.DataFrame:
    """Porównuje warianty modeli i punkty odniesienia wyłącznie na części uczącej."""
    folds = list(time_folds(train))
    candidates = [(LINEAR, {})] + [(FOREST, p) for p in ParameterGrid(FOREST_GRID)]
    rows = []
    for name, params in candidates:
        s = []
        for fit, valid in folds:
            m = make_model(name, **params).fit(train.loc[fit, FEATURES], train.loc[fit, TARGET])
            s.append(scores(train.loc[valid, TARGET], m.predict(train.loc[valid, FEATURES])))
        rows.append({"model_name": name, "params": params, **pd.DataFrame(s).mean()})
    for col, name in BASELINES.items():
        s = [scores(train.loc[v, TARGET], train.loc[v, col]) for _, v in folds]
        rows.append({"model_name": name, "params": {}, **pd.DataFrame(s).mean()})
    return pd.DataFrame(rows).sort_values("mae", ignore_index=True)


def metrics_by_type(test: pd.DataFrame, predicted: np.ndarray, name: str, selected: bool) -> list[dict]:
    """Miary na teście: razem i osobno dla typów lokali."""
    rows = [{"model_name": name, "dataset": "test", "store_type": "wszystkie", **scores(test[TARGET], predicted), "is_selected": selected}]
    for t in sorted(test.store_type.unique()):
        m = (test.store_type == t).to_numpy()
        rows.append({"model_name": name, "dataset": "test", "store_type": t, **scores(test[TARGET][m], predicted[m]), "is_selected": selected})
    return rows


def temperature_sensitivity(model: Pipeline, test: pd.DataFrame, sd: float = 2.0, repeats: int = 20) -> dict[str, float]:
    """Sprawdza, jak rośnie błąd, gdy zamiast prawdziwej pogody model dostaje prognozę z błędem 2 stopni."""
    rng = np.random.default_rng(SEED)
    base = mean_absolute_error(test[TARGET], model.predict(test[FEATURES]))
    noisy = []
    for _ in range(repeats):
        # Błąd prognozy pogody jest wspólny dla wszystkich lokali w mieście danego dnia.
        keys = test.city + test.full_date.astype(str)
        error = pd.Series(rng.normal(0, sd, keys.nunique()), index=keys.unique())
        x = test[FEATURES].assign(temperature_max=test.temperature_max + keys.map(error))
        noisy.append(mean_absolute_error(test[TARGET], model.predict(x)))
    return {"mae": base, "mae_z_bledem_pogody": float(np.mean(noisy))}


def run(conn: psycopg.Connection) -> dict:
    """Uczy modele, wybiera najlepszy na walidacji, raz ocenia na teście i zapisuje wyniki."""
    data = build_dataset(conn)
    train, test = split(data)
    cv = cross_validate(train)
    models = cv[cv.model_name.isin([LINEAR, FOREST])]
    best = models.iloc[0]
    log.info("Regresja: wybrano %s %s, MAE na walidacji %.0f zł", best.model_name, best.params, best.mae)

    rows, fitted = [], {}
    for name in (LINEAR, FOREST):
        top = models[models.model_name == name].iloc[0]
        rows.append({"model_name": name, "dataset": "walidacja", "store_type": "wszystkie",
                     **top[["mae", "rmse", "r2", "mape"]].to_dict(), "is_selected": name == best.model_name})
        fitted[name] = make_model(name, **top.params).fit(train[FEATURES], train[TARGET])
        rows += metrics_by_type(test, fitted[name].predict(test[FEATURES]), name, name == best.model_name)
    for col, name in BASELINES.items():
        top = cv[cv.model_name == name].iloc[0]
        rows.append({"model_name": name, "dataset": "walidacja", "store_type": "wszystkie",
                     **top[["mae", "rmse", "r2", "mape"]].to_dict(), "is_selected": False})
        rows += metrics_by_type(test, test[col].to_numpy(), name, False)
    metrics = pd.DataFrame(rows)

    model = fitted[best.model_name]
    imp = permutation_importance(model, test[FEATURES], test[TARGET], scoring="neg_mean_absolute_error", n_repeats=10, random_state=SEED)
    importance = pd.DataFrame({"feature": FEATURES, "feature_label": [LABELS[f] for f in FEATURES],
                               "importance": imp.importances_mean, "importance_std": imp.importances_std})
    forecast = test[["date_key", "location_key"]].assign(
        actual_revenue=test[TARGET], forecast_revenue=model.predict(test[FEATURES]), baseline_revenue=test.revenue_mean_4)
    replace_table(conn, "dm_model_metrics", metrics)
    replace_table(conn, "dm_feature_importance", importance.sort_values("importance", ascending=False))
    replace_table(conn, "dm_revenue_forecast", forecast.round(2))
    return {"data": data, "train": train, "test": test, "cv": cv, "metrics": metrics, "model": model, "best_name": best.model_name,
            "importance": importance, "forecast": forecast, "weather": temperature_sensitivity(model, test)}


WORST_SQL = """
SELECT d.full_date, l.store_name, d.day_name, r.actual_revenue, r.forecast_revenue, abs(r.actual_revenue - r.forecast_revenue) AS error,
       d.holiday_name, d.is_day_before_holiday, w.temperature_max, w.precipitation_mm,
       (SELECT string_agg(DISTINCT p.promotion_name, ', ') FROM dw.fact_sales f JOIN dw.dim_promotion p USING (promotion_key)
        WHERE f.date_key = r.date_key AND f.location_key = r.location_key AND p.promotion_type = 'rabat na kategorię') AS promotion,
       (SELECT max(quantity) FROM dw.fact_sales f WHERE f.date_key = r.date_key AND f.location_key = r.location_key) AS largest_line
FROM dw.dm_revenue_forecast r JOIN dw.dim_date d USING (date_key) JOIN dw.dim_location l USING (location_key)
JOIN dw.dim_weather w ON w.city = l.city AND w.full_date = d.full_date
ORDER BY error DESC, d.full_date LIMIT 10
"""


def worst_days(conn: psycopg.Connection) -> pd.DataFrame:
    """Dziesięć dni testu z największym błędem razem z okolicznościami, które mogą go tłumaczyć."""
    return query(conn, WORST_SQL)

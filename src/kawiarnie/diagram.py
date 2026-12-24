"""Diagram modelu wymiarowego w języku Graphviz. Pozycje tabel są stałe, żeby rysunek zawsze wyglądał tak samo."""

from __future__ import annotations

NAVY, BLUE, AMBER, GREY, LINE, TEXT = "#1F3A5F", "#2F6DB5", "#E0982A", "#5B6776", "#D5DBE3", "#1F2933"

# nazwa: (kolumna, wiersz, rodzaj, opis, pola)
TABLES: dict[str, tuple[float, float, str, str, list[str]]] = {
    "dim_customer": (0, 3.0, "dim", "SCD typu 2", ["customer_key PK", "customer_id", "loyalty_level", "age_group", "valid_from, valid_to"]),
    "dim_employee": (0, 1.95, "dim", "", ["employee_key PK", "employee_id", "position"]),
    "dim_payment": (0, 1.12, "dim", "", ["payment_key PK", "payment_name"]),
    "dim_channel": (0, 0.38, "dim", "", ["channel_key PK", "channel_name"]),
    "dim_promotion": (0.72, 3.1, "dim", "", ["promotion_key PK", "promotion_name", "promotion_type", "discount", "scope_products"]),
    "fact_sales": (1, 1.62, "fact", "Proces: sprzedaż paragonowa\\nZiarno: pozycja paragonu", [
        "receipt_id, line_no PK", "10 kluczy wymiarów FK", "quantity", "gross_amount", "discount_amount", "net_amount", "cost_amount", "margin_amount"]),
    "dim_product": (1, 0.1, "dim", "SCD typu 2", ["product_key PK", "product_name", "category_name", "unit_price, unit_cost", "valid_from, valid_to"]),
    "dim_time": (1.88, 3.16, "dim", "", ["time_key PK", "hour", "part_of_day"]),
    "dim_date": (2, 2.2, "shared", "wymiar wspólny", ["date_key PK", "day, month, quarter, year", "is_holiday", "academic_period"]),
    "dim_location": (2, 1.1, "shared", "wymiar wspólny", ["location_key PK", "region, city, district", "store_name", "store_type"]),
    "bridge_recipe": (2, 0.1, "bridge", "tabela pomostowa", ["product_key FK", "ingredient_key FK", "quantity"]),
    "dim_weather": (1.33, 3.1, "dim", "Open-Meteo", ["weather_key PK", "city, full_date", "temperature_group", "precipitation_group"]),
    "fact_stock_daily": (3, 1.65, "fact", "Proces: dzienny stan surowców\\nZiarno: dzień, lokal, surowiec", [
        "date_key, location_key,", "ingredient_key PK, FK", "opening_qty, closing_qty", "delivery_qty, usage_qty", "waste_qty", "stockout_flag", "waste_value"]),
    "dim_ingredient": (3, 0.1, "dim", "", ["ingredient_key PK", "ingredient_name", "ingredient_group", "shelf_life_days", "delivery_days"]),
}
SALES_DIMS = ("dim_customer", "dim_employee", "dim_payment", "dim_channel", "dim_promotion", "dim_product", "dim_time", "dim_date", "dim_location", "dim_weather")
STOCK_DIMS = ("dim_date", "dim_location", "dim_ingredient")
STEP_X, STEP_Y = 262, 176


def _node(name: str) -> str:
    col, row, kind, note, fields = TABLES[name]
    head = {"dim": NAVY, "shared": AMBER, "fact": BLUE, "bridge": GREY}[kind]
    head_text = TEXT if kind == "shared" else "white"
    size, title = (15, 19) if kind == "fact" else (14, 16)
    notes = "".join(f'<BR/><FONT POINT-SIZE="{size - 1}">{n}</FONT>' for n in note.split("\\n") if n)
    rows = "".join(f'<TR><TD ALIGN="LEFT" BGCOLOR="white"><FONT COLOR="{TEXT}" POINT-SIZE="{size}">{f}</FONT></TD></TR>' for f in fields)
    border = 2 if kind in ("fact", "shared") else 1
    return (f'  {name} [pos="{col * STEP_X:.0f},{row * STEP_Y:.0f}", label=<<TABLE BORDER="{border}" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3" COLOR="{head}">'
            f'<TR><TD BGCOLOR="{head}" ALIGN="CENTER"><FONT COLOR="{head_text}" POINT-SIZE="{title}"><B>{name}</B>{notes}</FONT></TD></TR>{rows}</TABLE>>];')


def build() -> str:
    """Zwraca opis diagramu: 2 tabele faktów, 11 wymiarów i tabela pomostowa."""
    lines = ["// Plik tworzy polecenie: python -m kawiarnie raporty", "graph model_wymiarowy {",
             '  graph [bgcolor="white", splines=line, pad=0.15, outputorder=edgesfirst];',
             '  node [shape=plain, fontname="IBM Plex Sans"];', f'  edge [color="{GREY}", penwidth=1.3];']
    lines += [_node(n) for n in TABLES]
    lines += [f'  fact_sales -- {d}{" [color=" + chr(34) + AMBER + chr(34) + ", penwidth=2.4]" if TABLES[d][2] == "shared" else ""};' for d in SALES_DIMS]
    lines += [f'  fact_stock_daily -- {d}{" [color=" + chr(34) + AMBER + chr(34) + ", penwidth=2.4]" if TABLES[d][2] == "shared" else ""};' for d in STOCK_DIMS]
    legend = "".join(f'<TR><TD ALIGN="LEFT"><FONT COLOR="{c}" POINT-SIZE="15"><B>{n}</B></FONT></TD><TD ALIGN="LEFT"><FONT COLOR="{TEXT}" POINT-SIZE="13">{t}</FONT></TD></TR>'
                     for n, c, t in ((2, BLUE, "tabele faktów"), (11, NAVY, "wymiarów, w tym"), (2, AMBER, "wymiary wspólne"), (1, GREY, "tabela pomostowa")))
    lines.append(f'  legenda [pos="{3 * STEP_X},{3.05 * STEP_Y:.0f}", label=<<TABLE BORDER="0" CELLSPACING="0" CELLPADDING="3">{legend}</TABLE>>];')
    lines += ["  dim_product -- bridge_recipe [style=dashed];", "  dim_ingredient -- bridge_recipe [style=dashed];", "}"]
    return "\n".join(lines) + "\n"

<p align="right"><a href="README.md">Polski</a> | <b>English</b></p>

<img src="docs/banner.png" alt="Banner with the project title and a table from the Power BI report: revenue by weekday and hour" width="100%">

[![CI](https://img.shields.io/github/actions/workflow/status/kkkaxia/hurtownia-kawiarni/ci.yml?style=for-the-badge&label=CI&color=1e2648)](https://github.com/kkkaxia/hurtownia-kawiarni/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-b5470f?style=for-the-badge)](LICENSE)

# Data warehouse and data mining for a coffee shop chain

A fictional chain of 8 coffee shops in four Polish cities wants to sell promotional bundles: a coffee and a snack at a lower price. This project looks for the right bundles, places and hours, and checks that the shops will not run out of ingredients.

![Power BI report page: when and where the shops earn most](powerbi/podglad/2_kiedy_i_gdzie.png)

![Dimensional model: 2 fact tables and 11 dimensions](docs/model_wymiarowy.png)

What is inside:

- a PostgreSQL warehouse with two fact tables (sales and daily ingredient stock), 11 dimensions and SCD type 2 history,
- an ETL process with 15 data quality rules and a staging area,
- 12 OLAP queries, association rules (Apriori and FP-Growth) and a daily revenue forecast,
- a five-page Power BI report,
- tests and a CI run on 5% of the receipts.

## Main results

1. The most frequent pair is not the best bundle. A cappuccino and cheesecake bundle pays off only if 38.1% of coffee-only customers take it. Black coffee with oatmeal, granola or a hummus sandwich needs 2.9% to 3.4%. The gain in this scenario is small: if 10% of coffee-only customers took a bundle, all recommendations together would add about 135 zł per month.
2. The random forest forecast has a mean error of 338 zł per shop and day. The four-week average has an error of 402 zł. The test period is the last three months of 2025.
3. Stockouts, not waste, are higher during promotions. The share of days with a missing ingredient grows from 2.4% to 5.5%.

The sales data are synthetic, so these results do not describe real coffee shops. The weather data are real and come from [Open-Meteo](https://open-meteo.com) (CC BY 4.0).

The forecast results depend slightly on the computer. On another one, with the same library versions, the mean error was still 338 zł.

## How to run

You need Python 3.11+ and PostgreSQL 18+ (local or in Docker).

```bash
cp .env.example .env          # then set DB_PASSWORD
docker compose up -d          # only if you have no local PostgreSQL
bash uruchom.sh               # macOS and Linux
powershell -ExecutionPolicy Bypass -File uruchom.ps1   # Windows
```

The full documentation is in Polish: [docs/dokumentacja.pdf](docs/dokumentacja.pdf).

## Pair project

Data Mining course project made by a pair of students at Lublin University of Technology, 2026/2027.

An AI assistant was used in the project. The synthetic data generator and the database scripts were made with its help. The team is responsible for the content and the results.

Changes between versions are listed in [CHANGELOG.md](CHANGELOG.md). Code licence: [MIT](LICENSE).

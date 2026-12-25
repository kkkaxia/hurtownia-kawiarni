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
2. The revenue forecast has a mean error of 338 zł per shop and day, the four-week average 402 zł. The test period is the last three months of 2025. The forecast comes from a random forest, chosen on validation data, where its error was 305 zł and that of linear regression 344 zł. On the test period the gap is small: 338 and 357 zł. Its 95% interval (bootstrap on weekly blocks) goes from -5 to 44 zł, so the test alone does not settle which model is better.
3. Stockouts, not waste, are higher during promotions. The share of days with a missing ingredient grows from 2.4% to 5.5%. Ordering by the forecast cuts waste by 9.6%, but with the same safety stock it raises shortages by 5.7%, so the safety stock has to go up too. The shortage figure is imprecise, see [Limitations](#limitations).

<img src="docs/symulacja.gif" alt="Animation of the order simulation from 1 October to 31 December 2025. In the end, ordering by the forecast gives 9.6% less waste and 5.7% more shortages. Until early December there were fewer shortages than with the current way of ordering, from 5 December there are more" width="100%">

The animation adds up the value of wasted (straty) and missing (braki) ingredients day by day, for the current way of ordering (obecnie) and for ordering by the forecast (prognoza). Over the whole quarter waste falls from 12,217 to 11,042 zł and shortages grow from 8,789 to 9,288 zł, but the first two months looked different. By 30 November ordering by the forecast had cut waste by only 141 zł, and shortages were lower too, by 119 zł. In December the model [underestimates revenue on the best days](docs/wykresy/forecast_vs_actual.png), and from 5 December total shortages are higher. Most of the saving on waste, 810 zł, comes from 24 to 31 December. These dates and amounts come from one run and can differ with another random seed.

The weather data are real and come from [Open-Meteo](https://open-meteo.com) (CC BY 4.0).

## Limitations

- The sales and stock data are synthetic, so the analyses find relations written into the generator and do not describe real coffee shops.
- The forecast was tested on one quarter. The model gets the actual weather of the day, while in practice only a weather forecast would be known.
- The change in shortages is imprecise, because it depends on the random seed of the forest. For 11 seeds (2025 and 1 to 10) it was between +3.4% and +6.8%, the change in waste between -8.5% and -10.8%, and the mean forecast error between 335 and 340 zł. In every run waste went down and shortages went up.
- The result also depends on the computer. With the same seed 2025 and the same library versions, another computer gave a change in waste of -9.3% instead of -9.6%, and in shortages of +4.1% instead of +5.7%.
- The forecast and the order simulator have no automated tests.
- The margin leaves out wages, rent and VAT.

## How to run

You need Python 3.11+ and PostgreSQL 18+ (local or in Docker).

```bash
cp .env.example .env          # then set DB_PASSWORD
docker compose up -d          # only if you have no local PostgreSQL
bash uruchom.sh               # macOS and Linux
powershell -ExecutionPolicy Bypass -File uruchom.ps1   # Windows
```

The script creates the `.venv` environment. Turn it on before running single steps, such as `python -m kawiarnie olap`, or the tests:

```bash
source .venv/bin/activate      # macOS and Linux
.venv\Scripts\activate         # Windows
pip install -e ".[dev]"
pytest
```

The tests cover the generator, the quality rules, the warehouse, the bundle calculations (lift, break-even share, choice of hours), stock batches, order size and the numbers in the animation. `python -m kawiarnie.animacja` draws the animation again from saved results, without the database.

The full documentation is in Polish: [docs/dokumentacja.pdf](docs/dokumentacja.pdf).

## Pair project

Data Mining course project made by a pair of students at Lublin University of Technology, 2026/2027.

An AI assistant was used in the project. The synthetic data generator and the database scripts were made with its help. The team is responsible for the content and the results.

Changes between versions are listed in [CHANGELOG.md](CHANGELOG.md). Code licence: [MIT](LICENSE).

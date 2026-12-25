# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow [SemVer](https://semver.org/).

## [1.0.2] - 2026-12-25

Code of the pipeline, data, the Power BI report and all results are the same as in 1.0.1.

### Added

- `docs/symulacja.gif`: waste and shortages day by day for the two ways of ordering, in both README files.
- README says when the differences appear. Ordering by the forecast has fewer shortages in total until early December and more from 5 December. Most of the saving on waste comes from the last eight days of the year.
- `docs/symulacja_dzienna.csv`: daily sums of the order simulation, taken from the data in `powerbi/Kawiarnie.pbix`. Their totals are the same as in `docs/liczby.json`.
- `python -m kawiarnie.animacja` draws the animation from this file. Tests compare the numbers in the GIF, in the file and in both README files.

## [1.0.1] - 2026-12-24

Code, data, the Power BI report and all results are the same as in 1.0.0.

### Added

- README gives the spread of the ordering results for 11 random seeds of the forest and the values from another computer.
- README says that the random forest is only slightly better than linear regression on the test period, that the model gets the actual weather, and which parts have no tests.
- README shows how to turn on the environment before single steps and tests.

### Changed

- README, licence, documentation and slides describe the work as a pair project.
- Documentation and slides were built again from their LaTeX sources. The slides are now `docs/prezentacja/DM_ISI_2.5_prezentacja.pdf` and `.pptx`.
- README in both languages starts with a new banner, which shows the revenue table from the Power BI report.
- The placeholder password is `change_me` in `.env.example` and `postgres` in the CI database, which exists only during the run.

### Removed

- `Zespół.txt`. Its note about the AI assistant is now in the README.
- The previous banner and its LaTeX source.
- Speaker notes from the `.pptx` file. Slide pictures now have the slide title as their description.

## [1.0.0] - 2026-12-24

- Data generator, ETL with 15 quality rules, PostgreSQL warehouse with two fact tables and 11 dimensions.
- 12 OLAP queries, association rules, revenue forecast and stock simulation.
- Power BI report, documentation, slides and tests.

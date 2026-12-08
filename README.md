# Hospital Readmissions Analysis (CMS HRRP)

Which US hospitals readmit more Medicare patients within 30 days than they
should, and what do those hospitals have in common? This project analyses the
CMS **Hospital Readmissions Reduction Program (HRRP)** file joined to the CMS
**Hospital General Information** file, using SQL (DuckDB), statistical tests in
Python (SciPy) and a Streamlit dashboard.

Under HRRP, Medicare cuts payments to hospitals whose readmission rates for six
conditions (heart attack, heart failure, pneumonia, COPD, bypass surgery and
hip/knee replacement) are higher than expected for their patient mix.

## Data

| File | CMS dataset | What it has |
|---|---|---|
| `hrrp.csv` | [Hospital Readmissions Reduction Program](https://catalog.data.gov/dataset/hospital-readmissions-reduction-program) (`9n3s-kdb3`) | One row per hospital × condition: discharges, excess readmission ratio, predicted and expected rates |
| `hospital_info.csv` | Hospital General Information (`xubh-q36u`) | Hospital type, ownership, overall star rating |

```bash
make real      # downloads both files from data.cms.gov, runs everything
make sample    # offline alternative: simulated data in the exact CMS layout
```

`src/download_cms_data.py` asks the CMS catalog API for each dataset's current
CSV link, so it picks up new fiscal years without code changes. The sample
generator reproduces the real files' columns and quirks so the pipeline can be
developed and tested offline.

**Which data is in this repo:** see the banner at the top of
[`reports/REPORT.md`](reports/REPORT.md). It is regenerated from the results on
every run and states whether they came from the real CMS files or the sample.

## Key metric

**Excess readmission ratio (ERR)** = predicted readmission rate ÷ expected
readmission rate. "Predicted" is the hospital's own risk-adjusted rate;
"expected" is what an average hospital would have with the same patients.
ERR > 1 means more readmissions than expected and triggers a payment
reduction. Hospital-level results use a discharge-weighted average of the
hospital's condition ERRs.

## What the analysis covers

| Step | File | Question |
|---|---|---|
| Cleaning | `sql/00_clean.sql` | Parse "N/A" / "Too Few to Measure", keep leading zeros on Facility IDs, map measure codes to conditions, join the two files, build a hospital-level table |
| Data quality | `sql/01_data_quality.sql` | How many rows are suppressed and why; join coverage; Critical Access Hospitals (exempt from HRRP) |
| Conditions | `sql/02_by_condition.sql` | Readmission rates and ERR distribution per condition |
| States | `sql/03_by_state.sql` | States ranked by discharge-weighted ERR, small states flagged |
| Ownership | `sql/04_by_ownership.sql` | Non-profit vs for-profit vs government |
| Volume | `sql/05_by_volume.sql` | ERR level and spread by hospital size quintile |
| Star rating | `sql/06_by_star_rating.sql` | Share above expected at each star level |
| Watchlist | `sql/07_watchlist.sql` | Hospitals above expected on every condition they were scored on |
| Statistics | `src/stats_tests.py` | Kruskal-Wallis, Mann-Whitney U, chi-square, Spearman, Brown-Forsythe |

### Statistical approach

- **Non-parametric tests**, because ERRs are ratios with skewed tails.
- **Effect sizes reported next to every p-value** (epsilon², rank-biserial,
  Cramér's V, Spearman's rho). With ~3,000 hospitals almost any difference is
  "significant", so the size of the difference is what decides whether it
  matters.
- **Volume and spread.** CMS's hierarchical model pulls small hospitals'
  results toward 1.0 because they're noisy. A Brown-Forsythe test checks
  whether large hospitals' ERRs are more spread out, which affects how fair a
  simple ranking is.

## Results

The full write-up with every number is generated into
[`reports/REPORT.md`](reports/REPORT.md); raw tables are in
[`reports/results/`](reports/results/).

## Dashboard

```bash
make dashboard
```

Tabs: conditions, a state map, ownership and star ratings with the test
results, volume vs ERR, and a hospital search.

## How to run

```bash
pip install -r requirements.txt
make real          # or: make sample
make test
make dashboard
```

Tests check the cleaning (non-numeric values become nulls, IDs keep six digits,
every measure maps to a condition, Critical Access Hospitals aren't in HRRP),
the hospital summary (one row per hospital, weighted ERR within the hospital's
own range), and the statistics (they detect a planted difference and find
nothing in pure noise).

CI runs the tests, then runs the analysis on the real CMS files (falling back to
the sample if data.cms.gov can't be reached) and uploads the report.

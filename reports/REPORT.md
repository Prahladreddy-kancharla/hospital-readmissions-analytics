# Hospital Readmissions Report

> **Data: simulated sample** in the CMS file layout, not real hospital results. Run `make real` to rebuild this report from the real CMS files.

Hospitals analysed: **3,023**. Measurement period: see `Start Date` / `End Date` in the source file.

## 1. Data quality

- 12,922 hospital-condition rows; 12,843 have an excess readmission ratio (ERR). The rest are suppressed by CMS, mostly because the hospital had too few cases.
- 1,067 Critical Access Hospitals appear in the general hospital file but are exempt from HRRP, so they correctly have no readmission rows.
- The readmission count is hidden ("Too Few to Measure") on 2,101 rows; the ERR is still usable on those.

## 2. By condition

| Condition | Hospitals | Median ERR | Hospitals above expected | Avg predicted readmission rate |
|---|---|---|---|---|
| Heart failure | 2,726 | 0.9999 | 49.9% | 19.5% |
| COPD | 2,614 | 1.0006 | 50.6% | 17.5% |
| Pneumonia | 2,737 | 1.0006 | 50.3% | 16.5% |
| Heart attack | 1,837 | 1.0012 | 50.7% | 13.5% |
| Bypass surgery | 840 | 1.0004 | 50.4% | 10.5% |
| Hip/knee replacement | 2,089 | 1.0001 | 50.1% | 4.5% |

Patients with Heart failure, COPD, Pneumonia come back most often in absolute terms. Relative to expectations, **Heart attack** has the largest share of hospitals above expected (50.7%).

## 3. By state (states with 10+ hospitals)

Highest discharge-weighted ERR: **NH** (1.0255), **NJ** (1.0241), **FL** (1.0224). Lowest: **UT** (0.9603), **ME** (0.9684), **OR** (0.9722).

## 4. By ownership

| Ownership | Hospitals | Median ERR | Share with ERR > 1 |
|---|---|---|---|
| Government | 439 | 1.0081 | 59.7% |
| For-profit | 688 | 1.0072 | 58.0% |
| Non-profit | 1,896 | 0.9977 | 47.2% |

Kruskal-Wallis: p = 1.9e-11, epsilon² = 0.016. For-profit vs non-profit (Mann-Whitney): p = 1.1e-09, rank-biserial = 0.16. The difference is statistically significant and the effect size is small: ownership explains only a sliver of the variation between hospitals.

## 5. Star ratings

90.3% of 1-star hospitals have an ERR above 1, against 9.0% of 5-star hospitals (Spearman rho = -0.56, p = 3.5e-248). Readmissions are one input to the star rating, so some of this link is built in.

## 6. Hospital volume

Volume and the level of ERR are barely related (Spearman rho = 0.003, p = 0.86). Volume does change the spread: the largest 20% of hospitals have ERRs 1.7× as spread out as the smallest 20% (Brown-Forsythe p = 9.4e-31). CMS's risk model pulls small hospitals toward 1.0 because their results are noisy, so a small hospital rarely looks very good or very bad. Ranking hospitals by ERR alone therefore over-represents large ones at both ends.

| Volume group | Discharges | Median ERR | SD | ERR > 1.05 | ERR < 0.95 |
|---|---|---|---|---|---|
| Q1 | 25–390 | 1.0014 | 0.0288 | 4.0% | 4.0% |
| Q2 | 390–749 | 0.9993 | 0.0388 | 11.2% | 9.3% |
| Q3 | 751–1,147 | 1.0050 | 0.0395 | 12.6% | 8.3% |
| Q4 | 1,149–1,909 | 1.0029 | 0.0443 | 14.1% | 10.6% |
| Q5 | 1,910–25,006 | 0.9994 | 0.0500 | 14.1% | 16.4% |

## 7. Watchlist

383 hospitals (listed in `results/07_watchlist.csv`) are above expected on every condition they were scored on (minimum 4). These face the largest HRRP payment reductions and are where readmission-reduction programs would pay off most.

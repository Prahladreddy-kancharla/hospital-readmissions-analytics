"""Write reports/REPORT.md from the latest results, so the written findings
always match the data that was actually analysed (sample or real CMS).

    python src/write_report.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "reports" / "results"


def load(name: str) -> pd.DataFrame:
    return pd.read_csv(RES / f"{name}.csv")


def pct(x: float) -> str:
    return f"{x:.1f}%"


def describe_effect(p: float, effect: float, small: float, medium: float, what: str) -> str:
    if p >= 0.05:
        return f"There is no statistically significant difference by {what}."
    size = "small" if effect < medium else "medium or larger"
    if effect < small:
        size = "negligible"
    return (
        f"The difference is statistically significant and the effect size is {size}"
        + (f": {what} explains only a sliver of the variation between hospitals." if size != "medium or larger" else ".")
    )


def main() -> None:
    source = (RES / "DATA_SOURCE").read_text().strip() if (RES / "DATA_SOURCE").exists() else "unknown"
    dq, cond, state = load("01_data_quality"), load("02_by_condition"), load("03_by_state")
    own, vol, stars = load("04_by_ownership"), load("05_by_volume"), load("06_by_star_rating")
    watch, tests = load("07_watchlist"), load("08_stat_tests").set_index("test")

    banner = (
        "> **Data: real CMS files** downloaded from the Provider Data Catalog.\n"
        if source == "cms"
        else "> **Data: simulated sample** in the CMS file layout, not real hospital results. "
        "Run `make real` to rebuild this report from the real CMS files.\n"
    )

    big_states = state[~state.small_sample]
    worst3 = big_states.head(3)
    best3 = big_states.tail(3).iloc[::-1]
    worst_cond = cond.sort_values("pct_above_expected", ascending=False).iloc[0]
    rated = stars[stars.star_rating != "Not rated"].copy()
    rated["star_rating"] = rated.star_rating.astype(int)
    one, five = rated[rated.star_rating == 1].iloc[0], rated[rated.star_rating == 5].iloc[0]
    sp = tests.loc["Spearman correlation"]
    star_test = sp.iloc[0] if isinstance(sp, pd.DataFrame) else sp
    vol_test = sp.iloc[1] if isinstance(sp, pd.DataFrame) else None
    kw = tests.loc["Kruskal-Wallis"]
    mw = tests.loc["Mann-Whitney U"] if "Mann-Whitney U" in tests.index else None
    bf = tests.filter(like="Brown-Forsythe", axis=0).iloc[0]
    total_hosp = int(own.hospitals.sum())

    lines = [
        "# Hospital Readmissions Report",
        "",
        banner,
        f"Hospitals analysed: **{total_hosp:,}**. "
        f"Measurement period: see `Start Date` / `End Date` in the source file.",
        "",
        "## 1. Data quality",
        "",
        f"- {int(dq.rows_in_file.sum()):,} hospital-condition rows; "
        f"{int(dq.rows_scored.sum()):,} have an excess readmission ratio (ERR). "
        "The rest are suppressed by CMS, mostly because the hospital had too few cases.",
        f"- {int(dq.critical_access_hospitals_not_in_hrrp.iloc[0]):,} Critical Access Hospitals appear in "
        "the general hospital file but are exempt from HRRP, so they correctly have no readmission rows.",
        f"- The readmission count is hidden (\"Too Few to Measure\") on "
        f"{int(dq.readmission_count_suppressed.sum()):,} rows; the ERR is still usable on those.",
        "",
        "## 2. By condition",
        "",
        "| Condition | Hospitals | Median ERR | Hospitals above expected | Avg predicted readmission rate |",
        "|---|---|---|---|---|",
        *[
            f"| {r.condition} | {r.hospitals:,} | {r.median_err:.4f} | {pct(r.pct_above_expected)} | {r.avg_predicted_rate_pct:.1f}% |"
            for r in cond.itertuples()
        ],
        "",
        f"Patients with {', '.join(cond.sort_values('avg_predicted_rate_pct', ascending=False).condition.head(3))} "
        "come back most often in absolute terms. "
        f"Relative to expectations, **{worst_cond.condition}** has the largest share of hospitals "
        f"above expected ({pct(worst_cond.pct_above_expected)}).",
        "",
        "## 3. By state (states with 10+ hospitals)",
        "",
        "Highest discharge-weighted ERR: "
        + ", ".join(f"**{r.state}** ({r.weighted_err:.4f})" for r in worst3.itertuples())
        + ". Lowest: "
        + ", ".join(f"**{r.state}** ({r.weighted_err:.4f})" for r in best3.itertuples())
        + ".",
        "",
        "## 4. By ownership",
        "",
        "| Ownership | Hospitals | Median ERR | Share with ERR > 1 |",
        "|---|---|---|---|",
        *[
            f"| {r.ownership_group} | {r.hospitals:,} | {r.median_hospital_err:.4f} | {pct(r.pct_hospitals_above_1)} |"
            for r in own.itertuples()
        ],
        "",
        f"Kruskal-Wallis: p = {kw.p_value:.2g}, epsilon² = {kw.effect_size:.3f}. "
        + (
            f"For-profit vs non-profit (Mann-Whitney): p = {mw.p_value:.2g}, "
            f"rank-biserial = {mw.effect_size:.2f}. "
            if mw is not None
            else ""
        )
        + describe_effect(kw.p_value, kw.effect_size, small=0.01, medium=0.08, what="ownership"),
        "",
        "## 5. Star ratings",
        "",
        f"{pct(one.pct_hospitals_above_1)} of 1-star hospitals have an ERR above 1, against "
        f"{pct(five.pct_hospitals_above_1)} of 5-star hospitals "
        f"(Spearman rho = {star_test.effect_size:.2f}, p = {star_test.p_value:.2g}). "
        "Readmissions are one input to the star rating, so some of this link is built in.",
        "",
        "## 6. Hospital volume",
        "",
        (
            f"Volume and the level of ERR are {'barely' if abs(vol_test.effect_size) < 0.1 else 'clearly'} "
            f"related (Spearman rho = {vol_test.effect_size:.3f}, p = {vol_test.p_value:.2g}). "
            if vol_test is not None
            else ""
        )
        + (
            f"Volume does change the spread: the largest 20% of hospitals have ERRs "
            f"{bf.effect_size:.1f}× as spread out as the smallest 20% (Brown-Forsythe p = {bf.p_value:.2g}). "
            "CMS's risk model pulls small hospitals toward 1.0 because their results are noisy, so a "
            "small hospital rarely looks very good or very bad. Ranking hospitals by ERR alone therefore "
            "over-represents large ones at both ends."
            if bf.p_value < 0.05 and bf.effect_size > 1
            else f"The spread of ERRs is similar for small and large hospitals (Brown-Forsythe p = {bf.p_value:.2g})."
        ),
        "",
        f"| Volume group | Discharges | Median ERR | SD | ERR > 1.05 | ERR < 0.95 |",
        "|---|---|---|---|---|---|",
        *[
            f"| Q{r.volume_quintile} | {int(r.min_discharges):,}–{int(r.max_discharges):,} | "
            f"{r.median_err:.4f} | {r.sd_err:.4f} | {pct(r.pct_err_above_1_05)} | {pct(r.pct_err_below_0_95)} |"
            for r in vol.itertuples()
        ],
        "",
        "## 7. Watchlist",
        "",
        f"{len(watch)} hospitals (listed in `results/07_watchlist.csv`) are above expected on "
        "every condition they were scored on (minimum 4). These face the largest HRRP payment "
        "reductions and are where readmission-reduction programs would pay off most.",
        "",
    ]
    (ROOT / "reports" / "REPORT.md").write_text("\n".join(lines))
    print(f"wrote reports/REPORT.md (data source: {source})")


if __name__ == "__main__":
    main()

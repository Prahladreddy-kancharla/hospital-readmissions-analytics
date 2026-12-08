"""Statistical tests on the hospital-level results.

Each test answers one question, reports an effect size alongside the p-value
(with ~3,000 hospitals almost anything is "significant", so the size of the
difference is what matters), and uses non-parametric tests because ERRs are
ratios with skewed tails.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def _eps_squared(h: float, n: int) -> float:
    """Effect size for Kruskal-Wallis (0 = none, ~0.01 small, ~0.08 medium)."""
    return (h - 1) / (n - 1) if n > 1 else float("nan")


def _cramers_v(table: pd.DataFrame) -> float:
    chi2 = stats.chi2_contingency(table)[0]
    n = table.to_numpy().sum()
    k = min(table.shape) - 1
    return float(np.sqrt(chi2 / (n * k)))


def run_tests(hospitals: pd.DataFrame) -> pd.DataFrame:
    h = hospitals.dropna(subset=["weighted_err"])
    rows = []

    # 1. Do ERRs differ across ownership groups?
    groups = {g: d.weighted_err.to_numpy() for g, d in h.groupby("ownership_group") if len(d) >= 20}
    kw = stats.kruskal(*groups.values())
    n = sum(len(v) for v in groups.values())
    rows.append({
        "question": "Do readmission ratios differ by ownership group?",
        "test": "Kruskal-Wallis",
        "statistic": kw.statistic,
        "p_value": kw.pvalue,
        "effect_size": _eps_squared(kw.statistic, n),
        "effect_measure": "epsilon squared",
        "detail": "; ".join(f"{g}: median {np.median(v):.4f} (n={len(v)})" for g, v in groups.items()),
    })

    # 2. For-profit vs non-profit, head to head
    fp, npf = groups.get("For-profit"), groups.get("Non-profit")
    if fp is not None and npf is not None:
        mw = stats.mannwhitneyu(fp, npf, alternative="two-sided")
        # rank-biserial correlation: -1..1, share of pairs where for-profit is higher minus lower
        rbc = 1 - 2 * mw.statistic / (len(fp) * len(npf))
        rows.append({
            "question": "Are for-profit hospitals' ratios higher than non-profits'?",
            "test": "Mann-Whitney U",
            "statistic": mw.statistic,
            "p_value": mw.pvalue,
            "effect_size": -rbc,
            "effect_measure": "rank-biserial (positive = for-profit higher)",
            "detail": f"median for-profit {np.median(fp):.4f} vs non-profit {np.median(npf):.4f}",
        })

    # 3. Is being above expected on average associated with ownership?
    table = pd.crosstab(h.ownership_group, h.weighted_err > 1)
    table = table[table.sum(axis=1) >= 20]
    chi2, p, dof, _ = stats.chi2_contingency(table)
    rows.append({
        "question": "Is having excess readmissions (ERR > 1) associated with ownership?",
        "test": f"Chi-square (dof={dof})",
        "statistic": chi2,
        "p_value": p,
        "effect_size": _cramers_v(table),
        "effect_measure": "Cramér's V",
        "detail": "; ".join(
            f"{g}: {100 * r[True] / r.sum():.1f}% above 1" for g, r in table.iterrows()
        ),
    })

    # 4. Star rating vs ERR
    rated = h.dropna(subset=["star_rating"])
    rho, p = stats.spearmanr(rated.star_rating, rated.weighted_err)
    rows.append({
        "question": "Do higher-rated hospitals have lower readmission ratios?",
        "test": "Spearman correlation",
        "statistic": rho,
        "p_value": p,
        "effect_size": rho,
        "effect_measure": "Spearman rho",
        "detail": f"n={len(rated)} rated hospitals",
    })

    # 5. Volume vs ERR (level) and vs spread
    rho, p = stats.spearmanr(h.discharges, h.weighted_err)
    rows.append({
        "question": "Is hospital volume related to the readmission ratio?",
        "test": "Spearman correlation",
        "statistic": rho,
        "p_value": p,
        "effect_size": rho,
        "effect_measure": "Spearman rho",
        "detail": f"n={len(h)} hospitals",
    })
    small = h[h.discharges <= h.discharges.quantile(0.2)].weighted_err
    large = h[h.discharges >= h.discharges.quantile(0.8)].weighted_err
    lev = stats.levene(small, large, center="median")
    rows.append({
        "question": "Do large hospitals' ratios vary more than small hospitals'?",
        "test": "Brown-Forsythe (Levene, median-centred)",
        "statistic": lev.statistic,
        "p_value": lev.pvalue,
        "effect_size": large.std() / small.std(),
        "effect_measure": "SD ratio (largest 20% / smallest 20%)",
        "detail": f"SD smallest 20%: {small.std():.4f}; SD largest 20%: {large.std():.4f}",
    })

    out = pd.DataFrame(rows)
    out["significant_at_0_05"] = out.p_value < 0.05
    return out

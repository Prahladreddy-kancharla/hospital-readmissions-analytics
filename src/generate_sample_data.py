"""Generate sample data in the exact layout of the two CMS files.

Use this when you can't reach data.cms.gov (offline, CI, a quick demo). The
analysis code reads these files exactly as it reads the real ones, including
CMS quirks: "N/A" and "Too Few to Measure" in numeric columns, footnote codes,
small hospitals with suppressed values, and Critical Access Hospitals in the
general file that aren't part of HRRP.

The numbers are simulated. Run src/download_cms_data.py for the real files.

    python src/generate_sample_data.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# Expected 30-day readmission rate by condition (roughly national levels)
MEASURES = {
    "READM-30-AMI-HRRP": (0.135, 0.65),     # (expected rate, share of hospitals reporting)
    "READM-30-CABG-HRRP": (0.105, 0.30),
    "READM-30-COPD-HRRP": (0.175, 0.92),
    "READM-30-HF-HRRP": (0.195, 0.95),
    "READM-30-HIP-KNEE-HRRP": (0.045, 0.75),
    "READM-30-PN-HRRP": (0.165, 0.97),
}
OWNERSHIP = {  # share, effect on log excess-readmission ratio
    "Voluntary non-profit - Private": (0.46, 0.000),
    "Voluntary non-profit - Other": (0.11, 0.000),
    "Voluntary non-profit - Church": (0.07, -0.005),
    "Proprietary": (0.20, 0.022),
    "Government - Hospital District or Authority": (0.07, 0.010),
    "Government - Local": (0.05, 0.015),
    "Government - State": (0.02, 0.010),
    "Physician": (0.02, -0.020),
}
STATE_WEIGHTS = {
    "CA": 9, "TX": 9, "FL": 6, "NY": 5, "PA": 5, "OH": 5, "IL": 5, "GA": 4, "MI": 4,
    "NC": 3, "TN": 3, "IN": 3, "LA": 3, "MO": 3, "VA": 3, "AL": 3, "KY": 2, "NJ": 2,
    "WA": 2, "AZ": 2, "MA": 2, "OK": 2, "MS": 2, "SC": 2, "WI": 2, "MD": 1, "AR": 1,
    "CO": 1, "MN": 1, "OR": 1, "KS": 1, "IA": 1, "WV": 1, "NV": 1, "UT": 1, "CT": 1,
    "NM": 1, "NE": 1, "ID": 0.6, "ME": 0.6, "NH": 0.5, "HI": 0.4, "RI": 0.4, "MT": 0.4,
    "DE": 0.3, "SD": 0.4, "ND": 0.3, "DC": 0.3, "VT": 0.2, "WY": 0.2, "AK": 0.3,
}
STATE_EFFECT = {"NJ": 0.025, "MA": 0.02, "NY": 0.02, "IL": 0.015, "FL": 0.015,
                "KY": 0.012, "MI": 0.01, "UT": -0.03, "ID": -0.03, "CO": -0.02,
                "MN": -0.015, "OR": -0.02, "WA": -0.015, "MT": -0.025}


def fmt(x, decimals=4):
    return "N/A" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{decimals}f}"


def generate(n_hospitals: int, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    states = list(STATE_WEIGHTS)
    w = np.array(list(STATE_WEIGHTS.values()), dtype=float)
    n_cah = int(n_hospitals * 0.35)  # critical access hospitals: in general file only
    total = n_hospitals + n_cah

    ids = rng.choice(np.arange(10_000, 999_999), size=total, replace=False)
    own_keys = list(OWNERSHIP)
    own_p = np.array([OWNERSHIP[k][0] for k in own_keys])

    info = pd.DataFrame({
        "Facility ID": [f"{i:06d}" for i in ids],
        "Facility Name": [f"Sample Hospital {i:04d}" for i in range(total)],
        "State": rng.choice(states, size=total, p=w / w.sum()),
        "Hospital Type": ["Acute Care Hospitals"] * n_hospitals
        + ["Critical Access Hospitals"] * n_cah,
        "Hospital Ownership": rng.choice(own_keys, size=total, p=own_p / own_p.sum()),
        "Emergency Services": rng.choice(["Yes", "No"], size=total, p=[0.93, 0.07]),
    })

    # Hospital size drives discharge volume (log-normal: many small, few large)
    size = rng.lognormal(mean=0.0, sigma=0.9, size=total)
    size[n_hospitals:] *= 0.15

    # A hospital's underlying quality affects every condition (correlated ERRs)
    quality = rng.normal(0, 0.045, size=total)
    own_eff = info["Hospital Ownership"].map(lambda k: OWNERSHIP[k][1]).to_numpy()
    st_eff = info["State"].map(lambda s: STATE_EFFECT.get(s, 0.0)).to_numpy()
    latent = quality + own_eff + st_eff
    latent -= latent[:n_hospitals].mean()  # national average ERR is ~1.0 by construction

    # Star rating is partly driven by readmissions, so it should correlate
    score = -latent + rng.normal(0, 0.05, size=total)
    stars = pd.qcut(score, [0, 0.08, 0.30, 0.65, 0.90, 1.0], labels=[1, 2, 3, 4, 5]).astype(int)
    rating = np.where(size < 0.12, "Not Available", stars.astype(str))
    info["Hospital overall rating"] = rating

    rows = []
    for h in range(n_hospitals):
        for measure, (expected_base, share) in MEASURES.items():
            p_report = share * min(1.0, 0.4 + size[h])
            if rng.random() > p_report:
                continue
            base_vol = {"READM-30-CABG-HRRP": 140, "READM-30-HIP-KNEE-HRRP": 160}.get(measure, 220)
            discharges = int(rng.poisson(max(base_vol * size[h], 3)))
            expected = expected_base * rng.normal(1.0, 0.07)
            # CMS risk models shrink small hospitals toward 1.0, so their ERRs vary less
            shrink = discharges / (discharges + 60)
            noise = rng.normal(0, 0.05)
            err = float(np.exp((latent[h] + noise) * shrink))
            predicted = expected * err

            if discharges < 25:
                err_s = pred_s = exp_s = "N/A"
                readm = "N/A"
                footnote = "1"
                disch = "N/A"
            else:
                err_s, pred_s, exp_s = fmt(err), fmt(predicted * 100), fmt(expected * 100)
                n_readm = int(round(predicted * discharges))
                readm = "Too Few to Measure" if n_readm < 11 else str(n_readm)
                footnote = ""
                disch = str(discharges)
            rows.append({
                "Facility Name": info.at[h, "Facility Name"],
                "Facility ID": info.at[h, "Facility ID"],
                "State": info.at[h, "State"],
                "Measure Name": measure,
                "Number of Discharges": disch,
                "Footnote": footnote,
                "Excess Readmission Ratio": err_s,
                "Predicted Readmission Rate": pred_s,
                "Expected Readmission Rate": exp_s,
                "Number of Readmissions": readm,
                "Start Date": "07/01/2021",
                "End Date": "06/30/2024",
            })

    return pd.DataFrame(rows), info


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hospitals", type=int, default=3050)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--out", default="data/raw")
    args = ap.parse_args()

    hrrp, info = generate(args.hospitals, args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    hrrp.to_csv(out / "hrrp.csv", index=False)
    info.to_csv(out / "hospital_info.csv", index=False)
    (out / "SOURCE").write_text("sample\n")
    print(f"hrrp rows={len(hrrp):,} hospitals in general file={len(info):,}")


if __name__ == "__main__":
    main()

"""Checks on the cleaning step and the statistics."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from generate_sample_data import generate  # noqa: E402
from run_analysis import SQL_DIR, build, connect, run_query  # noqa: E402
from stats_tests import run_tests  # noqa: E402


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    root = tmp_path_factory.mktemp("cms")
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    hrrp, info = generate(400, seed=3)
    # Add the messy values CMS files contain
    hrrp.loc[0, "Excess Readmission Ratio"] = "Too Few to Measure"
    hrrp.loc[1, "Facility ID"] = hrrp.loc[1, "Facility ID"].lstrip("0") or "1"
    hrrp.to_csv(raw / "hrrp.csv", index=False)
    info.to_csv(raw / "hospital_info.csv", index=False)
    c = connect(root)
    build(c)
    yield c
    c.close()


def scalar(con, sql):
    return con.execute(sql).fetchone()[0]


def test_non_numeric_values_become_null_not_errors(con):
    assert scalar(con, "select count(*) from readmissions where excess_ratio is null") >= 1


def test_facility_ids_keep_six_digits(con):
    assert scalar(con, "select count(*) from readmissions where length(facility_id) <> 6") == 0


def test_every_measure_maps_to_a_condition(con):
    assert scalar(con, "select count(*) from readmissions where condition is null") == 0


def test_scored_rows_have_valid_ratios(con):
    assert scalar(con, "select count(*) from scored where excess_ratio <= 0 or excess_ratio > 3") == 0


def test_critical_access_hospitals_are_not_in_hrrp(con):
    n = scalar(con, """
        select count(*) from readmissions r join hospitals h using (facility_id)
        where h.hospital_type ilike 'Critical Access%'
    """)
    assert n == 0


def test_hospital_summary_is_one_row_per_hospital(con):
    assert scalar(con, "select count(*) - count(distinct facility_id) from hospital_summary") == 0


def test_weighted_err_lies_within_hospital_range(con):
    bad = scalar(con, """
        select count(*) from hospital_summary h
        join (select facility_id, min(excess_ratio) lo, max(excess_ratio) hi from scored group by 1) r
          using (facility_id)
        where h.weighted_err < r.lo - 1e-9 or h.weighted_err > r.hi + 1e-9
    """)
    assert bad == 0


def test_all_queries_run(con):
    for path in sorted(SQL_DIR.glob("0[1-9]_*.sql")):
        assert isinstance(run_query(con, path), pd.DataFrame)


def test_stats_detect_a_planted_difference():
    rng = np.random.default_rng(0)
    n = 600
    df = pd.DataFrame({
        "ownership_group": ["For-profit"] * n + ["Non-profit"] * n,
        "weighted_err": np.r_[rng.normal(1.04, 0.04, n), rng.normal(0.98, 0.04, n)],
        "star_rating": rng.integers(1, 6, 2 * n),
        "discharges": rng.integers(50, 5000, 2 * n),
    })
    out = run_tests(df).set_index("test")
    assert out.loc["Mann-Whitney U", "p_value"] < 1e-6
    assert out.loc["Mann-Whitney U", "effect_size"] > 0.5  # for-profit planted higher


def test_stats_find_nothing_in_noise():
    rng = np.random.default_rng(1)
    n = 600
    df = pd.DataFrame({
        "ownership_group": rng.choice(["For-profit", "Non-profit", "Government"], n),
        "weighted_err": rng.normal(1.0, 0.04, n),
        "star_rating": rng.integers(1, 6, n),
        "discharges": rng.integers(50, 5000, n),
    })
    out = run_tests(df).set_index("test")
    assert out.loc["Kruskal-Wallis", "p_value"] > 0.01

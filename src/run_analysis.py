"""Clean the CMS files, run every SQL analysis and the statistical tests.

    python src/run_analysis.py

Reads data/raw/hrrp.csv and data/raw/hospital_info.csv (real CMS files from
download_cms_data.py, or sample files from generate_sample_data.py) and writes
reports/results/*.csv.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats_tests import run_tests  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"


def split_sql(text: str) -> list[str]:
    code = "\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    return [s.strip() for s in code.split(";") if s.strip()]


def connect(project_root: Path = ROOT, db_path: str = ":memory:") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(db_path)
    con.execute(f"set file_search_path = '{project_root}'")
    return con


def build(con: duckdb.DuckDBPyConnection) -> None:
    for statement in split_sql((SQL_DIR / "00_clean.sql").read_text()):
        con.execute(statement)


def run_query(con: duckdb.DuckDBPyConnection, path: Path) -> pd.DataFrame:
    statements = split_sql(path.read_text())
    for s in statements[:-1]:
        con.execute(s)
    return con.execute(statements[-1]).df()


def run(project_root: Path = ROOT) -> dict[str, pd.DataFrame]:
    source_file = project_root / "data" / "raw" / "SOURCE"
    source = source_file.read_text().strip() if source_file.exists() else "unknown"
    out_dir = project_root / "reports" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    con = connect(project_root, str(project_root / "data" / "readmissions.duckdb"))
    build(con)
    print(f"data source: {source}")

    results = {}
    for path in sorted(SQL_DIR.glob("[0-9][0-9]_*.sql")):
        if path.name.startswith("00_"):
            continue
        df = run_query(con, path)
        results[path.stem] = df
        df.to_csv(out_dir / f"{path.stem}.csv", index=False)
        print(f"{path.stem}: {len(df)} rows")

    tests = run_tests(con.execute("select * from hospital_summary").df())
    tests.to_csv(out_dir / "08_stat_tests.csv", index=False)
    results["08_stat_tests"] = tests
    print(f"08_stat_tests: {len(tests)} tests")

    (out_dir / "DATA_SOURCE").write_text(source + "\n")
    con.close()
    return results


if __name__ == "__main__":
    run()

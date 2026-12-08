"""Download the real CMS files this project is built for.

  * Hospital Readmissions Reduction Program (HRRP), dataset 9n3s-kdb3
  * Hospital General Information, dataset xubh-q36u

Both come from the CMS Provider Data Catalog (https://data.cms.gov/provider-data/).
The script asks the catalog's metadata API for each dataset's current CSV link,
so it keeps working when CMS publishes a new fiscal year.

    python src/download_cms_data.py            # -> data/raw/hrrp.csv, data/raw/hospital_info.csv
"""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

METASTORE = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{id}"
DATASETS = {
    "hrrp.csv": "9n3s-kdb3",
    "hospital_info.csv": "xubh-q36u",
}
OUT = Path(__file__).resolve().parent.parent / "data" / "raw"


def csv_url(dataset_id: str) -> str:
    with urllib.request.urlopen(METASTORE.format(id=dataset_id), timeout=60) as r:
        meta = json.load(r)
    for dist in meta.get("distribution", []):
        url = dist.get("downloadURL") or dist.get("data", {}).get("downloadURL")
        if url and url.lower().endswith(".csv"):
            return url
    raise RuntimeError(f"No CSV download link found for dataset {dataset_id}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, dataset_id in DATASETS.items():
        url = csv_url(dataset_id)
        print(f"Downloading {dataset_id} from {url}")
        urllib.request.urlretrieve(url, OUT / filename)
        print(f"  saved {OUT / filename}")
    (OUT / "SOURCE").write_text("cms\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # network blocked, CMS moved the file, etc.
        print(f"Download failed: {exc}", file=sys.stderr)
        print("Fall back to: python src/generate_sample_data.py", file=sys.stderr)
        sys.exit(1)

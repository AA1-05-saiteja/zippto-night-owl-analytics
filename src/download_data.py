"""Download and extract the official Zippto Night Owl v1.1 dataset."""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path
import requests

LOGGER = logging.getLogger(__name__)

DATASET_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
REQUIRED_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv",
]


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def get_raw_dir() -> Path:
    return get_project_root() / "data" / "raw"


def get_processed_dir() -> Path:
    return get_project_root() / "data" / "processed"


def get_reports_dir() -> Path:
    return get_project_root() / "reports"


def ensure_raw_data(raw_dir: Path | None = None, force: bool = False) -> Path:
    """Ensure all required raw dataset files exist locally, downloading if needed."""
    target_dir = raw_dir or get_raw_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    missing = [f for f in REQUIRED_FILES if not (target_dir / f).exists()]
    if not missing and not force:
        LOGGER.info("All raw dataset files present in %s", target_dir)
        return target_dir

    zip_path = target_dir / "zippto_night_owl_v1.1.zip"
    if not zip_path.exists() or force:
        LOGGER.info("Downloading dataset from %s", DATASET_URL)
        resp = requests.get(DATASET_URL, stream=True, timeout=120)
        resp.raise_for_status()
        with open(zip_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)

    LOGGER.info("Extracting %s into %s", zip_path, target_dir)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(target_dir)

    still_missing = [f for f in REQUIRED_FILES if not (target_dir / f).exists()]
    if still_missing:
        raise FileNotFoundError(f"Missing required dataset files after extraction: {still_missing}")
    return target_dir


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    path = ensure_raw_data()
    print(f"Dataset ready at: {path}")

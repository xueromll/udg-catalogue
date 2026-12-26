"""Verify reviewed paper versions and source-page anchors offline."""

import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def verify(folder):
    pages = {}
    hashes = {}
    with (HERE / "distance_review.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        key = row["record_id"]
        path = folder / (key + ".pdf")
        if key not in hashes:
            hashes[key] = hashlib.sha256(path.read_bytes()).hexdigest()
        if hashes[key] != row["pdf_sha256"]:
            raise ValueError(f"PDF version mismatch for {key}")
        page = row["page"]
        if (key, page) not in pages:
            raw = subprocess.check_output(["pdftotext", "-layout", "-f", page, "-l", page, str(path), "-"])
            pages[key, page] = " ".join(raw.decode("utf-8").split())
        if row["anchor"] not in pages[key, page]:
            raise ValueError(f"Cannot locate {key} page {page}")
    print(f"Checked {len(rows)} anchors across {len(hashes)} versioned papers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)

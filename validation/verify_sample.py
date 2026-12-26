"""Recreate the pilot from the frozen sorted CSV using only the standard library."""
import csv
import hashlib
import itertools
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "data/udg_database_sorted.csv"
DIAGNOSTIC = "2111.01140v2"


def draw(items, seed, count):
    pool = sorted(items)
    random.Random(seed).shuffle(pool)
    return pool[:count]


def select():
    digest = hashlib.sha256(DATA.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != "57d3e04800accf974649bef1d49fc9816bd1d242eac48fe5c26f53a8431e1633":
        raise ValueError("Use the frozen e085acc catalogue")
    groups = defaultdict(list)
    pairs = set()
    with DATA.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            papers = sorted(set(row["source_papers"].split("; ")) - {DIAGNOSTIC})
            pairs.update(itertools.combinations(papers, 2))
            for paper in papers:
                groups[paper].append(row)
    single = [p for p, rows in groups.items() if len(rows) == 1 and ";" not in rows[0]["source_papers"]]
    multi = [p for p, rows in groups.items() if len(rows) >= 6]
    complex_cases = [p for p, rows in groups.items() if 2 <= len(rows) <= 5
                     and any(r["dark_matter_fraction"] for r in rows)]
    sample = draw(single, 42, 2) + draw(multi, 43, 2)
    sample.extend(draw(pairs, 44, 1)[0])
    sample.extend(draw(complex_cases, 45, 1))
    sample.append(DIAGNOSTIC)
    return sample


if __name__ == "__main__":
    with (ROOT / "papers.csv").open(encoding="utf-8", newline="") as stream:
        frozen = [row["arxiv_id"] for row in csv.DictReader(stream)]
    if select() != frozen or len(set(frozen)) != 8:
        raise ValueError("Sample differs from the registered paper list")
    print("Verified 8 distinct paper versions.")

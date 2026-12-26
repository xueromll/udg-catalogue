"""Compare per-paper predictions with the frozen numeric intervals, before merging."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "pilot-review"
ALIASES = {
    "P02-1": ["candidate UDG"],
    "P05-1": ["DF2", "RCP 29"],
    "P05-2": ["DF4", "RCP 12"],
    "P06-1": ["DF2", "NGC1052-DF2", "RCP 29"],
    "P06-2": ["DF4", "NGC1052-DF4", "RCP 12"],
    "P07-2": ["Secco-dI-2"],
}


def key(text):
    return re.sub(r"[^a-z0-9]", "", text.casefold())


def index_predictions(reference, run):
    names = {}
    for row in reference:
        for name in [row["galaxy_name"], *ALIASES.get(row["slot"], [])]:
            names[row["arxiv_id"], key(name)] = row["slot"]
    by_slot = defaultdict(list)
    proposed = defaultdict(list)
    audit = []
    for paper, paper_id in sorted({(r["paper"], r["arxiv_id"]) for r in reference}):
        result = json.loads((run / f"{paper_id}.json").read_text())
        if result["record_id"] != paper_id:
            raise ValueError(f"Unexpected version for {paper}")
        for accepted, rows in [(True, result["predictions"]), (False, result["rejections"])]:
            for index, item in enumerate(rows):
                entity = item if accepted else item["entity"]
                name = str(entity.get("galaxy_name", ""))
                slot = names.get((paper_id, key(name)), "")
                reasons = "" if accepted else ", ".join(v["code"] for v in item["violations"])
                audit.append(dict(paper=paper, slot=slot, name=name, accepted=accepted, index=index, reasons=reasons))
                if slot:
                    tag = ("accepted-" if accepted else "rejected-") + str(index)
                    proposed[slot].append((tag, entity))
                    if accepted:
                        by_slot[slot].append((tag, entity))
    return by_slot, proposed, audit


def compare(row, entities):
    field = row["field"]
    values = []
    for index, entity in entities:
        value = entity.get(field)
        if value is None:
            continue
        evidence = entity.get("_provenance", {}).get("fields", {}).get(field)
        if evidence is None:
            supplied = entity.get("evidence")
            details = supplied.get(field) if isinstance(supplied, dict) else None
            evidence = dict(details) if isinstance(details, dict) else {}
            evidence["status"] = "rejected"
        values.append((index, value, evidence))
    tp = fp = fn = 0
    if row["paper"] == "P08":
        status = "diagnostic"
    elif row["eligible"] != "yes" or row["status"] in ("ambiguous", "unresolved", "out_of_scope"):
        status = "excluded"
    elif row["status"] == "reported":
        matches = [
            i
            for i, value, _ in values
            if type(value) in (int, float)
            and Decimal(str(value)).is_finite()
            and Decimal(row["lower"]) <= Decimal(str(value)) <= Decimal(row["upper"])
        ]
        tp = int(bool(matches))
        fp = len(values) - tp
        fn = 1 - tp
        status = "match" if tp else ("different" if values else "missing")
    else:
        fp = len(values)
        status = "extra" if fp else "blank"
    return dict(
        paper=row["paper"],
        slot=row["slot"],
        galaxy=row["galaxy_name"],
        field=field,
        reference_status=row["status"],
        reference=row["normalized"],
        lower=row["lower"],
        upper=row["upper"],
        predictions=json.dumps([v for _, v, _ in values]),
        indices=json.dumps([i for i, _, _ in values]),
        origins=" | ".join(str(e.get("origin") or "unknown") for _, _, e in values),
        methods=" | ".join(str(e.get("method") or "") for _, _, e in values),
        evidence=" | ".join(e["status"] for _, _, e in values),
        status=status,
        tp=tp,
        fp=fp,
        fn=fn,
    )


def metrics(field, rows):
    counts = Counter()
    for row in rows:
        if field in (row["field"], "all"):
            counts.update({key: row[key] for key in ("tp", "fp", "fn")})
    tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
    return dict(
        field=field,
        tp=tp,
        fp=fp,
        fn=fn,
        precision=tp / (tp + fp) if tp + fp else "",
        recall=tp / (tp + fn) if tp + fn else "",
    )


def save(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def score(run):
    path = ROOT / "reference.csv"
    manifest = json.loads((ROOT / "review-manifest.json").read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != manifest["review_copy_sha256"]:
        raise ValueError("Reference changed since review")
    with path.open(encoding="utf-8", newline="") as stream:
        reference = list(csv.DictReader(stream))
    accepted, proposed, audit = index_predictions(reference, run)
    if audit:
        save(run / "object-links.csv", audit)
    for label, records in (("accepted", accepted), ("proposed", proposed)):
        comparisons = [compare(row, records[row["slot"]]) for row in reference]
        summary = [metrics(f, comparisons) for f in [*dict.fromkeys(r["field"] for r in reference), "all"]]
        save(run / f"{label}-fields.csv", comparisons)
        save(run / f"{label}-metrics.csv", summary)
        print(label, summary[-1])
    print("Inspect object links and method compatibility before interpreting numeric scores.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    score(parser.parse_args().run)

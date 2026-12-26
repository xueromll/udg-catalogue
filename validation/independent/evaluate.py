"""Audit an isolated extraction. No model, reference or catalogue writes."""

import argparse
import csv
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from validation.score_pilot import compare, metrics

ROOT = Path(__file__).resolve().parent


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def save(path, rows):
    if not rows:
        return
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def key(name):
    # Keep signed coordinates and decimal points in survey identifiers.
    return re.sub(r"[\s_]+", "", name.casefold().replace("−", "-").replace("–", "-"))


def interval(field, rows):
    """Resample whole papers, preserving dependence between fields and objects."""
    groups = defaultdict(Counter)
    for row in rows:
        if field in ("all", row["field"]):
            groups[row["paper"]].update({k: int(row[k]) for k in ("tp", "fp", "fn")})
    counts = list(groups.values())
    result = metrics(field, rows)
    rng = random.Random(8366997)
    for name, err in [("precision", "fp"), ("recall", "fn")]:
        active = sum(c["tp"] + c[err] > 0 for c in counts)
        result[name + "_papers"] = active
        estimates = []
        if active >= 2:
            for _ in range(5000):
                sample = rng.choices(counts, k=len(counts))
                num = sum(c["tp"] for c in sample)
                den = num + sum(c[err] for c in sample)
                if den:
                    estimates.append(num / den)
        estimates.sort()
        result[name + "_valid_draws"] = len(estimates)
        for label, q in [("low", 0.025), ("high", 0.975)]:
            result[name + "_" + label] = estimates[int(q * (len(estimates) - 1))] if estimates else ""
    return result


def evaluate(run, out):
    for line in (ROOT / "frozen.sha256").read_text().splitlines():
        digest, file = line.split()
        if hashlib.sha256((ROOT / file).read_bytes()).hexdigest() != digest:
            raise ValueError(file)
    reference = read(ROOT / "reference.csv")
    design = {r["paper"]: r["design"] for r in read(ROOT / "screen.csv")}
    rows = []
    audit = []
    papers = []
    linked = defaultdict(list)
    for paper in read(ROOT / "papers.csv"):
        p, i = paper["paper"], paper["arxiv_id"]
        ref = [r for r in reference if r["paper"] == p]
        names = {key(alias): r["slot"] for r in ref for alias in [r["galaxy_name"], r["aliases"]] if alias}
        path = run / (i + ".json")
        result = json.loads(path.read_text())
        if (
            result["record_id"] != i
            or result["model"] != "deepseek-v4-flash"
            or result["prompt_hash"] != "e74d813a500e9bd05776e049daf33b3e259e6a8566810af71a3b760ed7b058e6"
        ):
            raise ValueError(i)
        for state in ("predictions", "rejections"):
            for j, item in enumerate(result[state]):
                entity = item if state == "predictions" else item["entity"]
                name = str(entity.get("galaxy_name", ""))
                slot = names.get(key(name), "")
                if slot and state == "predictions":
                    linked[slot].append((str(j), entity))
                audit.append(
                    dict(
                        paper=p,
                        state=state,
                        index=j,
                        name=name,
                        slot=slot,
                        reasons=" ".join(v["code"] for v in item.get("violations", [])),
                    )
                )
        scored = [compare(r, linked[r["slot"]]) for r in ref]
        rows.extend(scored)
        papers.append(
            dict(
                paper=p,
                stratum=paper["stratum"],
                design=design[p],
                characters=result["parsed_characters"],
                capped=result["parsed_characters"] > result["character_limit"],
                accepted=len(result["predictions"]),
                rejected=len(result["rejections"]),
                scored_slots=len(set(r["slot"] for r in ref)),
                **metrics("all", scored),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            )
        )
    out.mkdir(parents=True, exist_ok=False)
    save(out / "links.csv", audit)
    save(out / "fields.csv", rows)
    save(out / "papers.csv", papers)
    save(out / "metrics.csv", [interval(f, rows) for f in ["all", *dict.fromkeys(r["field"] for r in rows)]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    evaluate(args.run, args.out)

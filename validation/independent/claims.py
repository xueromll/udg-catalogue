"""Summarise evidence from the measurement sidecar without changing merge winners."""

import argparse
import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from validation.independent.evaluate import save

NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
ERROR = r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
FACTORS = {("pc", "kpc"): Decimal(".001"), ("kpc", "Mpc"): Decimal(".001"), ("%", "1"): Decimal(".01")}


def structured(item):
    """Allow only simple, contiguous and numerically verified linear unit conversions."""
    ev = item["evidence"]
    result = dict(raw_error=ev.get("uncertainty", ""), minus="", plus="", error_unit="", check="review")
    if ev["status"] != "located":
        return result
    quote = ev["claim"]["quote"].replace("−", "-")
    original = ev["original"].strip().replace("−", "-")
    unit = ev["unit"]
    factor = Decimal(1) if unit == item["unit"] else FACTORS.get((unit, item["unit"]))
    if (
        not factor
        or not re.fullmatch(NUMBER, original)
        or Decimal(original) * factor != Decimal(str(item["value"]))
    ):
        return result
    expression = (
        rf"(?<![\w.+-]){re.escape(original)}\s*"
        rf"(?:±\s*({ERROR})|\+\s*({ERROR})\s*-\s*({ERROR}))\s*"
        rf"{re.escape(unit)}(?![\w/])"
    )
    hits = list(re.finditer(expression, quote))
    if len(hits) != 1:
        return result
    match = hits[0]
    return dict(
        raw_error=result["raw_error"],
        minus=Decimal(match[1] or match[3]) * factor,
        plus=Decimal(match[1] or match[2]) * factor,
        error_unit=item["unit"],
        check="literal expression",
    )


def summarize(items):
    groups = defaultdict(list)
    for item in items:
        groups[item["catalogue_row"], item["field"]].append(item)
    details = []
    differences = []
    for (row, field), group in groups.items():
        if sum(item["selected"] for item in group) != 1 or len({i["unit"] for i in group}) != 1:
            raise ValueError(f"Inconsistent winners or units in {row}/{field}")
        for item in group:
            ev = item["evidence"]
            details.append(
                dict(
                    row=row,
                    galaxy=item["galaxy_name"],
                    field=field,
                    source=item["record_id"],
                    raw_row=item["raw_row"],
                    value=item["value"],
                    unit=item["unit"],
                    selected=item["selected"],
                    origin=item["origin"],
                    status=ev["status"],
                    location=ev.get("location", ""),
                    original=ev.get("original", ""),
                    original_unit=ev.get("unit", ""),
                    conversion=ev.get("conversion", ""),
                    **{k: ev.get(k, "") for k in ("method", "band", "aperture")},
                    **structured(item),
                )
            )
        values = {i["value"] for i in group}
        sources = {i["record_id"] for i in group if i["record_id"]}
        if len(group) > 1:
            differences.append(
                dict(
                    row=row,
                    galaxy=group[0]["galaxy_name"],
                    field=field,
                    unit=group[0]["unit"],
                    candidates=len(group),
                    known_sources=len(sources),
                    distinct=len(values),
                    minimum=min(values),
                    maximum=max(values),
                    assumed=any(i["origin"] == "assumed" for i in group),
                    review="check identity and context" if len(values) > 1 else "check shared source",
                )
            )
    return details, differences


def audit(source, out):
    with source.open() as stream:
        details, repeats = summarize(json.loads(line) for line in stream)
    out.mkdir(parents=True, exist_ok=False)
    save(out / "measurements.csv", details)
    save(out / "repeated.csv", repeats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    audit(args.source, args.out)

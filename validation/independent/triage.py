"""Route unresolved alternatives to review. Never change the release or select a replacement."""

import argparse
from collections import defaultdict
from pathlib import Path

from validation.independent.evaluate import read, save


def triage(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["row"], r["field"]].append(r)
    for members in groups.values():
        choices = [r for r in members if r["selected"] == "True"]
        if len(choices) != 1:
            raise ValueError("Expected one selected measurement")
        r = choices[0]
        reasons = []
        if len({m["value"] for m in members}) > 1:
            reasons.append("disagreement")
        if r["status"] != "located":
            reasons.append("missing span")
        if r["origin"] in ("assumed", "unknown"):
            reasons.append(r["origin"] + " origin")
        if r["raw_error"] and r["check"] != "literal expression":
            reasons.append("verify error in original units")
        yield dict(
            row=r["row"],
            galaxy=r["galaxy"],
            field=r["field"],
            source=r["source"],
            current=r["value"],
            unit=r["unit"],
            alternatives=len(members) - 1,
            disposition="hold" if reasons else "check lineage",
            reasons=" | ".join(reasons),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("measurements", type=Path)
    parser.add_argument("queue", type=Path)
    args = parser.parse_args()
    save(args.queue, list(triage(read(args.measurements))))

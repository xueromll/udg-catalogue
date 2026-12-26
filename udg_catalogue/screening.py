"""Conservative, measurement-level release checks. Never silently promote a runner-up."""

import csv
import json
import re
from pathlib import Path

from udg_catalogue.conversions import conversion_issue
from udg_catalogue.evidence import fold


def review_reasons(item):
    reasons = []
    evidence = item["evidence"]
    if item["value_disagreement"]:
        reasons.append("conflicting-values")
    if evidence["status"] != "located":
        reasons.append("unverified-evidence")
    elif issue := conversion_issue(item):
        reasons.append(issue)
    if item["origin"] in ("unknown", "assumed"):
        reasons.append(item["origin"] + "-origin")
    if not item.get("record_id"):
        reasons.append("missing-source")
    if evidence.get("uncertainty"):
        # A nearby error from another column is not evidence for this measurement.
        claim = evidence.get("claim") or {}
        original = fold(evidence.get("original", "")).strip()
        error = fold(evidence["uncertainty"]).strip()
        # Match a single signed uncertainty, tolerating only spacing around ±.
        # Keep complex forms for review, including percentages and multiple errors.
        symmetric = re.fullmatch(r"±\s*(\d+(?:\.\d+)?)", error)
        if not symmetric or not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", original):
            reasons.append("unverified-uncertainty")
        else:
            pair = (
                r"(?<![\w.+-])"
                + re.escape(original)
                + r"\s*±\s*"
                + re.escape(symmetric[1])
                + r"(?!\d|\.\d|[eE][+-]?\d|\s*(?:%|±|×))"
            )
            if len(re.findall(pair, fold(claim.get("quote", "")))) != 1:
                reasons.append("unverified-uncertainty")
    if isinstance(item.get("eligibility"), dict) and item["eligibility"].get("table"):
        reasons.append("group-membership")
    return reasons


def write_screened(source: Path, target: Path):
    """Include a decision for every winner and leave held numeric cells blank."""
    columns = [
        "catalogue_row",
        "galaxy_name",
        "field",
        "unit",
        "record_id",
        "raw_row",
        "origin",
        "decision",
        "reasons",
        "value",
    ]
    with source.open(encoding="utf-8") as stream, target.open("w", newline="", encoding="utf-8") as result:
        writer = csv.DictWriter(result, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for line in stream:
            item = json.loads(line)
            if item["selected"]:
                reasons = review_reasons(item)
                writer.writerow(
                    {
                        **item,
                        "decision": "hold" if reasons else "provisional",
                        "reasons": " | ".join(reasons),
                        "value": "" if reasons else item["value"],
                    }
                )

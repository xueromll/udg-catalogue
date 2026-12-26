"""Join measurement evidence by original catalogue row before applying dashboard filters."""

import csv
import hashlib
import io
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd
from udg_catalogue.config import KEY_COLUMN, MEASUREMENT_FIELDS
from udg_catalogue.screening import review_reasons


def source_url(record_id):
    if re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", record_id):
        return "https://arxiv.org/abs/" + record_id
    return None


def sources(row):
    value = row.get("source_papers")
    return [] if pd.isna(value) else [s.strip() for s in value.split(";") if s.strip()]


def read_groups(catalogue, path: Path):
    """Reject stale, truncated or inconsistent evidence instead of guessing by galaxy name."""
    groups = defaultdict(list)
    expected = {
        (idx + 1, field)
        for idx, row in catalogue.iterrows()
        for field in MEASUREMENT_FIELDS
        if pd.notna(row.get(field))
    }
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            item = json.loads(line)
            number = item["catalogue_row"]
            key = number, item["field"]
            if type(number) is not int or key not in expected:
                raise ValueError("Unexpected measurement")
            row = catalogue.loc[number - 1]
            if item["galaxy_name"] != row[KEY_COLUMN] or (
                item["record_id"] and item["record_id"] not in sources(row)
            ):
                raise ValueError("Source or galaxy mismatch")
            if (
                type(item["selected"]) is not bool
                or type(item["value"]) not in (int, float)
                or not math.isfinite(item["value"])
            ):
                raise ValueError("Invalid measurement")
            if item["evidence"]["status"] == "located" and not item["evidence"]["claim"]["quote"].strip():
                raise ValueError("Missing quotation")
            if item["evidence"]["status"] == "located":
                claim = item["evidence"]["claim"]
                canonical = claim["quantity"]["canonical"]
                if (
                    claim["record_id"] != item["record_id"]
                    or claim["predicate"] != item["field"]
                    or canonical["unit"] != item["unit"]
                    or not math.isclose(canonical["value"], item["value"], rel_tol=1e-12)
                ):
                    raise ValueError("Claim mismatch")
            groups[key].append(item)
    if groups.keys() != expected:
        raise ValueError("Incomplete measurement coverage")
    for (number, field), items in groups.items():
        chosen = [item for item in items if item["selected"]]
        if len(chosen) != 1 or not math.isclose(
            chosen[0]["value"], catalogue.loc[number - 1, field], rel_tol=1e-12
        ):
            raise ValueError("Catalogue selection mismatch")
        disagreement = len({i["value"] for i in items}) > 1
        for item in items:
            if item["candidate_count"] != len(items) or item["value_disagreement"] != disagreement:
                raise ValueError("Incomplete alternatives")
            item["reasons"] = review_reasons(item)
    return dict(groups)


def decisions(groups, filtered):
    rows = []
    for (number, field), items in groups.items():
        if number - 1 not in filtered.index:
            continue
        chosen = next(i for i in items if i["selected"])
        rows.append(
            dict(
                catalogue_row=number,
                galaxy_name=chosen["galaxy_name"],
                field=field,
                unit=chosen["unit"],
                record_id=chosen["record_id"],
                origin=chosen["origin"],
                candidates=len(items),
                decision="hold" if chosen["reasons"] else "provisional",
                reasons=" | ".join(chosen["reasons"]),
                value=None if chosen["reasons"] else chosen["value"],
            )
        )
    return pd.DataFrame(rows)


def candidates(items):
    rows = []
    for item in items:
        ev = item["evidence"]
        rows.append(
            dict(
                selection="Catalogue" if item["selected"] else "Alternative",
                value=item["value"],
                unit=item["unit"],
                paper=item["record_id"],
                origin=item["origin"],
                location=ev.get("location"),
                method=ev.get("method"),
                band=ev.get("band"),
                aperture=ev.get("aperture"),
                reported=ev.get("original"),
                original_unit=ev.get("unit"),
                model_error=ev.get("uncertainty"),
                evidence=ev["status"],
            )
        )
    return pd.DataFrame(rows)


def pilot_comparisons(filtered, root=Path(__file__).resolve().parents[2] / "validation" / "pilot-review"):
    """Expose independent paper checks only for unambiguous matching catalogue records."""
    manifest = json.loads((root / "review-manifest.json").read_text())
    ref = (root / "reference.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(ref).hexdigest() != manifest["review_copy_sha256"]:
        raise ValueError("Reference digest mismatch")
    refs = {(r["slot"], r["field"]): r for r in csv.DictReader(io.StringIO(ref.decode("utf-8")))}
    unique = filtered[~filtered[KEY_COLUMN].duplicated(keep=False)].set_index(KEY_COLUMN)
    rows = []
    with (root / "merged-check.csv").open(encoding="utf-8", newline="") as stream:
        for link in csv.DictReader(stream):
            name = link["catalogue_name"]
            field = link["field"]
            if name not in unique.index or field not in unique or link["paper"] == "P08":
                continue
            ref = refs[link["slot"], field]
            row = unique.loc[name]
            if ref["arxiv_id"] not in sources(row) or ref["eligible"] != "yes":
                continue
            value = row[field]
            if pd.isna(value) or not link["merged_value"] or float(link["merged_value"]) != value:
                continue
            if ref["status"] == "reported":
                check = (
                    "Within rounding"
                    if float(ref["lower"]) <= value <= float(ref["upper"])
                    else "Different value"
                )
            elif ref["status"] == "ambiguous":
                check = "Multiple interpretations"
            else:
                continue
            rows.append(
                dict(
                    galaxy=name,
                    field=field,
                    catalogue_value=value,
                    comparison=check,
                    paper_value=ref["original"],
                    unit=ref["original_unit"],
                    context=ref["context"],
                    location=ref["page_table_row"],
                    source=ref["arxiv_id"],
                    article=source_url(ref["arxiv_id"]),
                )
            )
    return sorted(rows, key=lambda r: r["comparison"])


def distance_history(filtered, root=Path(__file__).resolve().parents[2] / "validation"):
    """Require both the reviewed identifier and the cited version to attach a comparison."""
    path = root / "distance_review.csv"
    if not path.is_file():
        return []
    unique = filtered[~filtered[KEY_COLUMN].duplicated(keep=False)].set_index(KEY_COLUMN)
    result = []
    with path.open(newline="", encoding="utf-8") as stream:
        for record in csv.DictReader(stream):
            name = record["galaxy"]
            key = record["record_id"]
            if name in unique.index and key in sources(unique.loc[name]) and source_url(key):
                record["pdf"] = f"https://arxiv.org/pdf/{key}#page={int(record['page'])}"
                result.append(record)
    return result


def analysis_table(filtered, frame):
    """Preserve row identity, suppress held cells and omit derived sky and cluster labels."""
    out = filtered[[KEY_COLUMN]].copy()
    out.insert(0, "catalogue_row", out.index + 1)
    for field in MEASUREMENT_FIELDS:
        out[field] = float("nan")
        out[field + "_status"] = "missing"
        out[field + "_paper"] = ""
    for r in frame.itertuples():
        idx = r.catalogue_row - 1
        if idx not in out.index or r.galaxy_name != out.at[idx, KEY_COLUMN]:
            raise ValueError("Measurement belongs to a different selection")
        out.at[idx, r.field + "_status"] = r.decision
        if r.decision == "provisional":
            out.at[idx, r.field] = r.value
            out.at[idx, r.field + "_paper"] = r.record_id
    out["usable_fields"] = out[list(MEASUREMENT_FIELDS)].notna().sum(axis=1)
    return out

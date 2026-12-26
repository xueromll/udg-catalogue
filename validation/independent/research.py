"""Reproduce descriptive analyses of the archived release and reviewed measurements."""

import argparse
import hashlib
import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import pandas as pd
from validation.independent.evaluate import ROOT, read, save

FIELDS = ["ra", "dec", "distance_mpc", "effective_radius_kpc", "stellar_mass_solar", "dark_matter_fraction"]


def describe(df, label):
    complete = df.dropna(subset=FIELDS[3:5])
    r = complete.effective_radius_kpc.rank()
    m = complete.stellar_mass_solar.rank()
    rho = r.corr(m) if r.nunique() > 1 and m.nunique() > 1 else ""
    return dict(
        group=label,
        n=len(df),
        **{k: int(df[k].count()) for k in FIELDS},
        mass_radius_pairs=len(complete),
        spearman=rho,
    )


def sensitivity(df):
    """Hypothetical uniform distance changes at fixed angle, flux and mass-to-light ratio."""
    matched = df.dropna(subset=FIELDS[2:5])
    results = []
    for factor in (0.9, 1.0, 1.1):
        radius = matched.effective_radius_kpc
        before = radius >= 1.5
        after = radius * factor >= 1.5
        results.append(
            dict(
                factor=factor,
                rows=len(matched),
                at_or_above_1_5=int(after.sum()),
                crosses_up=int((after & ~before).sum()),
                crosses_down=int((before & ~after).sum()),
                median_radius_kpc=(radius * factor).median(),
                median_stellar_mass_solar=(matched.stellar_mass_solar * factor**2).median(),
            )
        )
    return results


def release(path, out):
    manifest = json.loads((path / "run_manifest.json").read_text())
    file = path / "udg_database_sorted.csv"
    raw = file.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    crlf = hashlib.sha256(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
    if manifest["sorted_catalogue"]["sha256"] not in (digest, crlf):
        raise ValueError("Release digest mismatch")
    df = pd.read_csv(file)
    save(out / "sensitivity.csv", sensitivity(df))
    sources = df.source_papers.fillna("").str.split(r";\s*")
    links = sources.explode()
    groups = [describe(df, "all")]
    for label, mask in [
        ("one source", sources.str.len() == 1),
        ("multiple sources", sources.str.len() > 1),
        ("unknown distance", df.distance_mpc.isna()),
        ("under 50 Mpc", df.distance_mpc < 50),
        ("50 to under 100 Mpc", df.distance_mpc.between(50, 100, inclusive="left")),
        ("100 Mpc or more", df.distance_mpc >= 100),
    ]:
        groups.append(describe(df[mask], label))
    repeated = df.distance_mpc.value_counts()
    groups.append(
        describe(
            df[~df.distance_mpc.isin(repeated[repeated >= 10].index) & df.distance_mpc.notna()],
            "known distance occurring under ten times",
        )
    )
    save(out / "coverage.csv", groups)
    omitted = []
    for source, count in links.value_counts().items():
        if source:
            omitted.append(
                dict(omitted_rows=int(count), **describe(df.drop(links[links == source].index), source))
            )
    save(out / "omit-source.csv", omitted)
    save(out / "distances.csv", [dict(distance_mpc=k, count=int(v)) for k, v in repeated.items()])
    return dict(
        checkout_sha256=digest,
        registered=len(manifest["processed_arxiv_ids"]),
        linked=links[links != ""].nunique(),
        complete=int(df[FIELDS].notna().all(axis=1).sum()),
        release_sha256=manifest["sorted_catalogue"]["sha256"],
    )


def errors(raw):
    # Only parse whole, simple expressions. Preserve complex forms verbatim.
    match = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*±\s*(\d+(?:\.\d+)?)", raw.strip())
    return match[2] if match else ""


def review(pilot, holdout, out):
    ledger = []
    groups = defaultdict(list)
    for r in [*read(pilot), *read(holdout)]:
        if r["eligible"] != "yes" or r["status"] not in ("reported", "limit"):
            continue
        error = r.get("error", errors(r["original"]))
        item = dict(
            paper=r["paper"],
            arxiv_id=r["arxiv_id"],
            slot=r["slot"],
            galaxy_name=r["galaxy_name"],
            field=r["field"],
            status=r["status"],
            original=r["original"],
            unit=r.get("unit", r.get("original_unit")),
            symmetric_error=error,
            context=r["context"],
            location=r.get("location", r.get("page_table_row")),
            conversion=r["conversion"],
            normalized=r["normalized"] if r["status"] == "reported" else "",
        )
        ledger.append(item)
        if item["normalized"]:
            groups[item["galaxy_name"], item["field"]].append(item)
    save(out / "reviewed-values.csv", ledger)
    pairs = []
    for (name, field), items in groups.items():
        for j, left in enumerate(items):
            for right in items[j + 1 :]:
                if left["arxiv_id"] == right["arxiv_id"]:
                    continue
                difference = abs(Decimal(left["normalized"]) - Decimal(right["normalized"]))
                pairs.append(
                    dict(
                        galaxy=name,
                        field=field,
                        first=left["slot"],
                        second=right["slot"],
                        value1=left["normalized"],
                        value2=right["normalized"],
                        absolute_difference=difference,
                        action="check identity, methods and shared inputs before combining",
                    )
                )
    save(out / "cross-paper.csv", pairs)
    return dict(reviewed=len(ledger), pairs=len(pairs), limits=sum(r["status"] == "limit" for r in ledger))


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    stats = release(Path("data"), out)
    stats.update(review(ROOT.parent / "pilot-review/frozen.csv", ROOT / "reference.csv", out))
    (out / "summary.json").write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    main(parser.parse_args().out)

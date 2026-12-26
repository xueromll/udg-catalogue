"""Post-hoc direct column checks specific to H05 Table 1 and H06 Table 2."""

import argparse
import hashlib
import json
import subprocess
from decimal import Decimal
from pathlib import Path

from validation.independent.evaluate import ROOT, save


def columns(paper, text):
    if paper == "H05":
        for line in text.splitlines():
            cells = line.split()
            if cells and cells[0].startswith("KiDS_"):
                name = cells[0].rstrip("∗")
                if cells[4] != "±":
                    raise ValueError(name)
                yield (
                    name,
                    dict(
                        ra=cells[1],
                        dec=cells[2],
                        distance_mpc=cells[6],
                        effective_radius_kpc=cells[-6],
                        stellar_mass_solar=cells[-3],
                    ),
                    "",
                )
    else:
        for line in text.split("Table 2:", 1)[1].splitlines():
            cells = line.split()
            if cells[:1] == ["AGC"] and cells[3:4] == ["±"] and cells[6:7] == ["±"]:
                yield " ".join(cells[:2]), dict(distance_mpc=cells[5]), cells[7]


def audit(folder, run, out):
    hashes = json.loads((ROOT / "pdf-hashes.json").read_text())
    rows = []
    for paper, key, page, count in [("H05", "2611.27441v1", 8, 24), ("H06", "2611.14635v2", 5, 12)]:
        pdf = folder / (key + ".pdf")
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != hashes[key]:
            raise ValueError(key)
        text = subprocess.check_output(
            ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(pdf), "-"]
        ).decode()
        accepted = json.loads((run / (key + ".json")).read_text())["predictions"]
        by_name = {r["galaxy_name"]: r for r in accepted}
        refs = list(columns(paper, text))
        if (
            len(refs) != count
            or len({r[0] for r in refs}) != count
            or len(accepted) != len(by_name)
            or set(by_name) != {r[0] for r in refs}
        ):
            raise ValueError("Unmatched or duplicate objects")
        for name, values, error in refs:
            entity = by_name[name]
            for field, raw in values.items():
                center = Decimal(raw)
                half = Decimal(10) ** center.as_tuple().exponent / 2
                lo, hi = center - half, center + half
                if field == "stellar_mass_solar":
                    lo, hi = Decimal(10) ** lo, Decimal(10) ** hi
                number = entity.get(field)
                ev = entity["_provenance"]["fields"].get(field, {})
                rows.append(
                    dict(
                        paper=paper,
                        page=page,
                        name=name,
                        field=field,
                        printed=raw,
                        conversion="10**x" if field == "stellar_mass_solar" else "identity",
                        printed_error=error,
                        prediction=number,
                        match=number is not None and lo <= Decimal(str(number)) <= hi,
                        evidence=ev.get("status", "missing"),
                        proposed_error=ev.get("uncertainty", ""),
                    )
                )
            for field in ("ra", "dec", "effective_radius_kpc", "stellar_mass_solar", "dark_matter_fraction"):
                if field not in values and entity.get(field) is not None:
                    raise ValueError(f"Unreviewed additional prediction {name}/{field}")
    save(out, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ("folder", "run", "out"):
        parser.add_argument(label, type=Path)
    audit(**vars(parser.parse_args()))

"""Recheck H04 Table 1 continuation rows in the original PDF, independent of model quotes."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from validation.independent.evaluate import ROOT, save

PAPER = "2611.35656v1"


def aligned_error(page, name, position):
    lines = page.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip().startswith(name + " ")]
    if len(starts) != 1:
        raise ValueError("Ambiguous or absent source row")
    idx = starts[0]
    central = list(re.finditer(r"\S+", lines[idx]))[position]
    for line in lines[idx + 1 : idx + 3]:
        if re.fullmatch(r"\s*[+−-]\d+(?:\.\d+)?\s*", line):
            continue
        if not line.strip().startswith("(UDG)"):
            break
        hits = [
            m
            for m in re.finditer(r"(?<!\S)±(\d+(?:\.\d+)?)(?!\S)", line)
            if abs(m.start() - central.start()) <= 1
        ]
        if len(hits) == 1:
            return central[0], hits[0][1], central.start(), hits[0].start()
        break
    raise ValueError("No unique error in the same column")


def check(pdf, out):
    if (
        hashlib.sha256(pdf.read_bytes()).hexdigest()
        != json.loads((ROOT / "pdf-hashes.json").read_text())[PAPER]
    ):
        raise ValueError("Wrong PDF")
    page = subprocess.check_output(["pdftotext", "-layout", "-f", "5", "-l", "5", str(pdf), "-"]).decode()
    rows = []
    for name in ["AGC 748816", "AGC 110319"]:
        for position, col, field, unit in [
            (3, 3, "distance_mpc", "Mpc"),
            (6, 6, "stellar_mass_solar", "log10(M_sun)"),
        ]:
            original, error, first, second = aligned_error(page, name, position)
            rows.append(
                dict(
                    arxiv_id=PAPER,
                    page=5,
                    table=1,
                    column=col,
                    galaxy=name,
                    field=field,
                    original=original,
                    error=error,
                    unit=unit,
                    value_offset=first,
                    error_offset=second,
                )
            )
    save(out, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("out", type=Path)
    check(**vars(parser.parse_args()))

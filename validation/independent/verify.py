"""Check accepted source spans and compare accepted with all proposed measurements."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from sci_etl_core.claims import content_hash
from validation.independent.evaluate import ROOT, key, read, save
from validation.independent.extract import prepare
from validation.score_pilot import compare, metrics


def audit(folder, run, out):
    ref = read(ROOT / "reference.csv")
    spans = []
    scored = []
    for record, text in prepare(folder):
        data = json.loads((run / (record.record_id + ".json")).read_text())
        if content_hash(text) != data["parsed_text_hash"]:
            raise ValueError(record.record_id)
        refs = [r for r in ref if r["arxiv_id"] == record.record_id]
        names = {key(name): r["slot"] for r in refs for name in [r["galaxy_name"], r["aliases"]] if name}
        linked = defaultdict(list)
        for state in ("predictions", "rejections"):
            for j, row in enumerate(data[state]):
                entity = row if state == "predictions" else row["entity"]
                name = str(entity.get("galaxy_name", ""))
                slot = names.get(key(name), "")
                if slot:
                    linked[slot].append((state + str(j), entity))
                if state != "predictions":
                    continue
                for field, entry in entity["_provenance"]["fields"].items():
                    claim = entry.get("claim")
                    if claim:
                        start, end = claim["span_start"], claim["span_end"]
                        if (
                            claim["record_id"] != record.record_id
                            or text[start:end] != claim["quote"]
                            or end > data["character_limit"]
                        ):
                            raise ValueError(f"Invalid source span {record.record_id}/{field}")
                    spans.append(
                        dict(
                            arxiv_id=record.record_id,
                            slot=slot,
                            name=name,
                            field=field,
                            value=entity[field],
                            status=entry["status"],
                            verified_span=bool(claim),
                            location=entry.get("location", ""),
                            origin=entry.get("origin", "unknown"),
                            model_error=entry.get("uncertainty", ""),
                            reviewed_error=next(
                                (r["error"] for r in refs if r["slot"] == slot and r["field"] == field), ""
                            ),
                        )
                    )
        scored.extend(compare(r, linked[r["slot"]]) for r in refs)
    out.mkdir(exist_ok=False, parents=True)
    save(out / "spans.csv", spans)
    save(out / "proposals.csv", scored)
    save(
        out / "proposal-metrics.csv",
        [metrics(field, scored) for field in ["all", *dict.fromkeys(r["field"] for r in ref)]],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    audit(args.folder, args.run, args.out)

"""Recheck saved proposals against a revised filter. Never infer model ordering from the rejection store."""

import argparse
import json
from pathlib import Path

from sci_etl_core.claims import ExtractionStamp, content_hash

from udg_catalogue.pipeline import EXTRACTION_MAX_CHARS
from udg_catalogue.provenance import capture
from udg_catalogue.validation import ExtractionValidator
from validation.run_pilot import prepare


def replay(record, text, result):
    if result["record_id"] != record.record_id or content_hash(text) != result["parsed_text_hash"]:
        raise ValueError("Replay requires the same paper version and parsed text")
    if result["character_limit"] != EXTRACTION_MAX_CHARS:
        raise ValueError("Input cap changed")
    prepared = text[:EXTRACTION_MAX_CHARS]
    digest = content_hash(prepared)
    validator = ExtractionValidator()
    validator.set_source(prepared)
    accepted, rejected = [], []
    for row in result["predictions"]:
        entity = {k: v for k, v in row.items() if k != "_provenance"}
        decision = validator.validate(entity)
        if decision.ok:
            stamp = ExtractionStamp.from_dict(row["_provenance"]["stamp"])
            accepted.append(capture(entity, record.record_id, prepared, stamp, digest))
        else:
            rejected.append({"entity": entity, "violations": [{"code": v.code} for v in decision.violations]})
    for entry in result["rejections"]:
        entity = entry["entity"]
        decision = validator.validate(entity)
        if decision.ok:
            stamp = ExtractionStamp.from_dict(entry["stamp"])
            accepted.append(capture(entity, record.record_id, prepared, stamp, digest))
        else:
            rejected.append({**entry, "violations": [{"code": v.code} for v in decision.violations]})
    return {**result, "replay": True, "predictions": accepted, "rejections": rejected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_directory", type=Path)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--legacy", action="store_true", help="Reproduce the original pdfplumber input")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for record, text in prepare(args.pdf_directory, legacy=args.legacy):
        name = f"{record.record_id}.json"
        result = json.loads((args.original / name).read_text(encoding="utf-8"))
        updated = replay(record, text, result)
        (args.output / name).write_text(json.dumps(updated, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()

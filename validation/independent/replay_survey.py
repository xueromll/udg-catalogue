"""Offline experiment with saved entities and a new parser. Original hashes are checked first."""

import argparse
import json
from pathlib import Path

from sci_etl_core.claims import content_hash
from udg_catalogue.layout import SurveyLayoutParser
from validation.independent.extract import prepare
from validation.replay_pilot import replay


def experiment(folder, original, out):
    out.mkdir(exist_ok=False, parents=True)
    for record, old in prepare(folder):
        key = record.record_id
        filename = key + ".json"
        result = json.loads((original / filename).read_text())
        baseline = replay(record, old, result)
        text = SurveyLayoutParser().extract_text((folder / (key + ".pdf")).read_bytes())
        revised = dict(
            result,
            original_text_hash=result["parsed_text_hash"],
            parser="survey-layout-v2-offline",
            parsed_text_hash=content_hash(text),
            parsed_characters=len(text),
        )
        updated = replay(record, text, revised)
        print(
            key,
            len(result["predictions"]),
            len(baseline["predictions"]),
            len(updated["predictions"]),
            flush=True,
        )
        (out / filename).write_text(json.dumps(updated, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ["folder", "original", "out"]:
        parser.add_argument(label, type=Path)
    args = parser.parse_args()
    experiment(args.folder, args.original, args.out)

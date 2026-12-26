"""Verify the registered PDFs offline, or extract into a new isolated directory."""

import argparse
import asyncio
import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from sci_etl_core import RawRecord
from sci_etl_core.claims import InMemoryRejectionStore, content_hash
from sci_etl_core.parsers import PdfPlumberParser

from udg_catalogue.config import PathsConfig, load_catalogue_config
from udg_catalogue.layout import LayoutParser
from udg_catalogue.pipeline import (
    EXTRACTION_MAX_CHARS,
    build_catalogue_exporter,
    build_entity_extractor,
    build_llm_client,
)
from udg_catalogue.postprocess import build_sorted_catalogue
from udg_catalogue.prompts import EXTRACTION_PROMPT

ROOT = Path(__file__).resolve().parent


def prepare(folder: Path, *, legacy=False):
    parser = PdfPlumberParser() if legacy else LayoutParser()
    manifest = json.loads((ROOT / "pilot-review/review-manifest.json").read_text())["papers"]
    with (ROOT / "papers.csv").open(newline="", encoding="utf-8") as stream:
        papers = list(csv.DictReader(stream))
    if len(papers) != 8 or {row["arxiv_id"] for row in papers} != set(manifest):
        raise ValueError("Pilot paper list differs from the review manifest")
    for i, paper in enumerate(papers, 1):
        key = paper["arxiv_id"]
        path = folder / f"{key}.pdf"
        if not path.exists():
            path = folder / f"{i}.pdf"
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != manifest[key]["sha256"]:
            raise ValueError(f"PDF checksum mismatch for {key}")
        text = parser.extract_text(data)
        if not text.strip():
            raise ValueError(f"No text for {key}")
        print(f"{key}: {min(len(text), EXTRACTION_MAX_CHARS)}/{len(text)} characters within cap", flush=True)
        yield RawRecord(record_id=key, title=paper["title"], abstract=""), text


async def run(inputs, destination: Path, config):
    # Absolute paths from the production configuration must never be reused.
    config = config.model_copy(update={"paths": PathsConfig().anchored_at(destination)})
    destination.mkdir(parents=True, exist_ok=False)
    client = build_llm_client(config)
    exporter = build_catalogue_exporter(config)
    try:
        await exporter.open()
        for record, text in inputs:
            rejected = InMemoryRejectionStore()
            extractor = build_entity_extractor(config, client, rejected)
            rows = await extractor.extract_record(record, text)
            await exporter.write(record, rows)
            await exporter.flush()
            result = {
                "record_id": record.record_id,
                "model": config.llm.model,
                "parser": "layout-v1",
                "prompt_hash": content_hash(EXTRACTION_PROMPT),
                "parsed_text_hash": content_hash(text),
                "parsed_characters": len(text),
                "character_limit": EXTRACTION_MAX_CHARS,
                "predictions": rows,
                "rejections": [asdict(r) for r in await rejected.unresolved(limit=max(1, await rejected.count()))],
            }
            (destination / f"{record.record_id}.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    finally:
        try:
            await exporter.aclose()
        finally:
            await client.aclose()
    build_sorted_catalogue(config, print)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_directory", type=Path)
    parser.add_argument("--extract-to", type=Path, help="Make live API calls and save to a new folder")
    args = parser.parse_args()
    config = load_catalogue_config()
    if args.extract_to and not config.llm.api_key.get_secret_value():
        parser.error("The configured model API key is absent")
    inputs = list(prepare(args.pdf_directory))
    if args.extract_to:
        asyncio.run(run(inputs, args.extract_to, config))


if __name__ == "__main__":
    main()

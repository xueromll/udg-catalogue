"""Run from the frozen checkout with PYTHONPATH=. and a new destination."""
import argparse
import asyncio
import csv
import hashlib
import json
from pathlib import Path

from sci_etl_core import RawRecord
from udg_catalogue.config import load_catalogue_config
from udg_catalogue.layout import LayoutParser
from validation.run_pilot import run

HERE = Path(__file__).resolve().parent


def prepare(folder):
    hashes = json.loads((HERE / 'pdf-hashes.json').read_text())
    with (HERE / 'papers.csv').open() as file:
        rows = list(csv.DictReader(file))
    seen = {key.split('v')[0] for key in json.loads(Path('data/run_manifest.json').read_text())['processed_arxiv_ids']}
    ids = {row['arxiv_id'].split('v')[0] for row in rows}
    if len(rows) != 20 or len(ids) != 20 or ids & seen:
        raise ValueError('Invalid cohort or historical overlap')
    for row in rows:
        key = row['arxiv_id']
        data = (folder / (key + '.pdf')).read_bytes()
        if hashlib.sha256(data).hexdigest() != hashes[key]:
            raise ValueError(key)
        text = LayoutParser().extract_text(data)
        if not text.strip():
            raise ValueError(key)
        print(row['paper'], len(text), flush=True)
        yield RawRecord(record_id=key, title=row['title'], abstract=''), text


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('--extract-to', type=Path)
    args = parser.parse_args()
    inputs = list(prepare(args.folder))
    if args.extract_to:
        asyncio.run(run(inputs, args.extract_to, load_catalogue_config()))

import asyncio
import json
from pathlib import Path

import pandas as pd
import pytest
from sci_etl_core import RawRecord
from sci_etl_core.claims import Claim, ExtractionStamp, content_hash

from udg_catalogue.pipeline import build_entity_extractor, build_catalogue_exporter
from udg_catalogue.postprocess import build_catalogue_chain, build_sorted_catalogue, read_catalogue
from udg_catalogue.provenance import capture

STAMP = ExtractionStamp(model="m", prompt_hash="hash", schema_hash="", extractor_version="v")
TEXT = "A is a UDG. A has radius 3100 pc."


def extract(quote=TEXT, original="3100", number=3.1):
    entity = {
        "galaxy_name": "A",
        "effective_radius_kpc": number,
        "dec": None,
        "evidence": {
            "effective_radius_kpc": {"quote": quote, "original": original, "unit": "pc", "conversion": "divide by 1000"}
        },
    }
    return capture(entity, "paper", TEXT, STAMP, content_hash(TEXT))["_provenance"]


def test_evidence():
    entry = extract()["fields"]["effective_radius_kpc"]
    claim = Claim.from_row(entry["claim"])
    assert claim.quantity.verbatim == "3100"
    assert claim.quantity.canonical.value == 3.1
    assert claim.record_id == "paper"
    assert TEXT[claim.span.start : claim.span.end] == claim.span.quote
    assert claim.stamp == STAMP


@pytest.mark.parametrize(
    ("kwargs", "status"),
    [
        ({"quote": "wrong"}, "unlocated"),
        ({"quote": "0"}, "unlocated"),
        ({"quote": "A"}, "ambiguous"),
        ({"original": "4000"}, "incomplete"),
        ({"number": "n/a"}, "incomplete"),
    ],
)
def test_unsupported_evidence(kwargs, status):
    entry = extract(**kwargs)["fields"]["effective_radius_kpc"]
    assert entry["status"] == status
    assert "claim" not in entry


def compare(config, frame):
    frame.to_csv(config.paths.raw_catalogue, index=False)
    raw = read_catalogue(config.paths.raw_catalogue)
    expected = build_catalogue_chain(config).process(raw)
    actual = build_sorted_catalogue(config, lambda _: None)
    pd.testing.assert_frame_equal(actual, expected, check_exact=True)
    assert actual.to_csv(index=False) == expected.to_csv(index=False)
    path = config.paths.sorted_catalogue.with_name("measurement_provenance.jsonl")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    winners = [r for r in rows if r["selected"]]
    assert len(winners) == len({(r["catalogue_row"], r["field"]) for r in winners})
    for item in winners:
        row = actual.iloc[item["catalogue_row"] - 1]
        assert row["galaxy_name"] == item["galaxy_name"]
        assert row[item["field"]] == item["value"]
        assert item["record_id"] in row["source_papers"].split("; ")
    return rows


def test_same_name_then_sky_merge(catalogue_config):
    frame = pd.DataFrame(
        [
            dict(record_id="p1", galaxy_name="A", ra=10, dec=20, distance_mpc=0),
            dict(
                record_id="paper",
                galaxy_name="A",
                effective_radius_kpc=3.1,
                distance_mpc=8,
                extra=json.dumps({"_provenance": extract()}),
            ),
            dict(record_id="p3", galaxy_name="B", ra=10.0001, dec=20, stellar_mass_solar=100),
        ]
    )
    rows = compare(catalogue_config, frame)
    winners = {r["field"]: r for r in rows if r["selected"]}
    assert winners["distance_mpc"]["value"] == 0
    assert winners["effective_radius_kpc"]["evidence"]["status"] == "located"
    assert winners["stellar_mass_solar"]["record_id"] == "p3"
    assert any(not r["selected"] and r["value"] == 8 for r in rows)


def test_archive_equivalence(catalogue_config):
    frame = read_catalogue(Path(__file__).resolve().parents[1] / "archive/udg_database.csv")
    frame["record_id"] = [f"fixture-{i}" for i in frame.index]
    rows = compare(catalogue_config, frame)
    assert len(rows) == frame.drop(columns=["galaxy_name", "record_id"]).count().sum()
    assert all(r["evidence"]["status"] == "legacy" for r in rows)


def test_from_extraction_to_sidecar(catalogue_config):
    class Client:
        async def complete_json(self, system_prompt, user_content, timeout=None):
            if user_content == "empty":
                return {"galaxies": []}
            return {
                "galaxies": [
                    {
                        "galaxy_name": "A",
                        "eligibility": {"status": "udg", "quote": "A is a UDG."},
                        "effective_radius_kpc": 3.1,
                        "evidence": {
                            "effective_radius_kpc": {
                                "original": "3100",
                                "unit": "pc",
                                "conversion": "divide by 1000",
                                "quote": TEXT,
                                "location": "Table 1",
                            }
                        },
                    }
                ]
            }

    async def run():
        record = RawRecord(record_id="p1v2", title="Test", abstract="Test")
        extractor = build_entity_extractor(catalogue_config, Client())
        assert await extractor.extract_record(record, "empty") == []
        entities = await extractor.extract_record(record, TEXT)
        exporter = build_catalogue_exporter(catalogue_config)
        await exporter.open()
        await exporter.write(record, entities)
        await exporter.flush()
        await exporter.aclose()

    asyncio.run(run())
    build_sorted_catalogue(catalogue_config, lambda _: None)
    path = catalogue_config.paths.sorted_catalogue.with_name("measurement_provenance.jsonl")
    item = json.loads(path.read_text())
    assert item["selected"]
    assert item["text_hash"] == content_hash(TEXT)
    assert item["evidence"]["location"] == "Table 1"
    assert Claim.from_row(item["evidence"]["claim"]).record_id == "p1v2"

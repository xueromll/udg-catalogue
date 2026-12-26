import asyncio
import json

import pytest
from sci_etl_core import RawRecord
from sci_etl_core.claims import Claim, InMemoryRejectionStore

from udg_catalogue.pipeline import build_catalogue_exporter, build_entity_extractor
from udg_catalogue.postprocess import build_sorted_catalogue
from udg_catalogue.validation import ExtractionValidator


@pytest.mark.parametrize(
    ("quote", "status", "code"),
    [
        ("DF2 is a UDG.", "udg", None),
        ("DF2 is an ultra-diffuse galaxy candidate.", "candidate", None),
        ("DF2 is a future UDG.", "udg", "eligibility-review"),
        ("DF2 is not a UDG.", "udg", "eligibility-review"),
        ("DF2 is a UDG progenitor.", "candidate", "eligibility-review"),
        ("DF2 is a comparison galaxy near a UDG.", "udg", "eligibility-review"),
        ("DF22 is a UDG.", "udg", "eligibility-review"),
        ("DF2 is diffuse.", "udg", "eligibility-review"),
        ("DF2 is a UDG.", "uncertain", "eligibility-review"),
        ("DF2 is a UDG.", "progenitor", "eligibility-review"),
        ("DF2 is a dwarf. DF4 is a UDG.", "udg", "eligibility-unlocated"),
    ],
)
def test_paper_must_classify_this_galaxy(quote, status, code):
    validator = ExtractionValidator()
    validator.set_source(quote)
    result = validator.validate(
        {"galaxy_name": "DF2", "distance_mpc": 10, "eligibility": {"status": status, "quote": quote}}
    )
    assert [v.code for v in result.violations] == ([] if code is None else [code])


def test_require_evidence_and_finite_numbers():
    validator = ExtractionValidator()
    row = {"galaxy_name": "UDG 77", "distance_mpc": 2}
    assert validator.validate(row).violations[0].code == "eligibility-review"
    validator.set_source("UDG 77 is bright.")
    row["eligibility"] = {"status": "candidate", "quote": "UDG 77 is bright."}
    assert validator.validate(row).violations[0].code == "eligibility-review"
    for value in (True, "10 ± 1", float("nan")):
        assert validator.validate(dict(row, distance_mpc=value)).violations[0].code == "invalid-number"


def test_repeated_measurements_survive_export_and_rejection(catalogue_config):
    quote = "DF2 is a UDG candidate."
    estimates = [
        (18, "observed", "SBF"),
        (18, "observed", "TRGB"),
        (21, "assumed", "group"),
        (17, "fitted", "fit"),
        (19, "derived", "modulus"),
        (22, "other", "unclear"),
    ]
    rows = []
    for value, origin, method in estimates:
        evidence = {
            "quote": f"{method} gives {value} Mpc.",
            "original": str(value),
            "unit": "Mpc",
            "conversion": "identity",
            "origin": origin,
            "method": method,
            "uncertainty": "±1",
        }
        rows.append(
            {
                "galaxy_name": "DF2",
                "distance_mpc": value,
                "eligibility": {"status": "candidate", "quote": quote},
                "evidence": {"distance_mpc": evidence},
            }
        )
    text = quote + " " + " ".join(r["evidence"]["distance_mpc"]["quote"] for r in rows)

    class Client:
        async def complete_json(self, system_prompt, user_content, timeout=None):
            return {"galaxies": rows}

    async def run():
        store = InMemoryRejectionStore()
        extractor = build_entity_extractor(catalogue_config, Client(), store)
        record = RawRecord(record_id="paper", title="", abstract="")
        accepted, missing = await asyncio.gather(extractor.extract_record(record, text), extractor.extract("unrelated"))
        assert not missing
        assert len(accepted) == len(rows)
        assert {v.code for r in await store.unresolved() for v in r.violations} == {"eligibility-unlocated"}
        exporter = build_catalogue_exporter(catalogue_config)
        await exporter.open()
        await exporter.write(record, accepted)
        await exporter.aclose()

    asyncio.run(run())
    catalogue = build_sorted_catalogue(catalogue_config, lambda _: None)
    assert catalogue["distance_mpc"].tolist() == [18]
    path = catalogue_config.paths.sorted_catalogue.with_name("measurement_provenance.jsonl")
    items = [json.loads(line) for line in path.read_text().splitlines()]
    assert [r["value"] for r in items] == [18, 18, 21, 17, 19, 22]
    assert [r["origin"] for r in items] == ["observed", "observed", "assumed", "fitted", "derived", "unknown"]
    assert [r["selected"] for r in items] == [True] + [False] * 5
    assert all(r["value_disagreement"] and r["candidate_count"] == 6 for r in items)
    claims = [Claim.from_row(r["evidence"]["claim"]) for r in items]
    assert [c.context.to_dict()["method"] for c in claims] == [e[2] for e in estimates]
    assert len({c.claim_id for c in claims}) == len(rows)


def test_truncated_quote_does_not_hide_future_status():
    validator = ExtractionValidator()
    validator.set_source("DF2 is a UDG progenitor.")
    result = validator.validate(
        {"galaxy_name": "DF2", "distance_mpc": 20, "eligibility": {"status": "udg", "quote": "DF2 is a UDG"}}
    )
    assert result.violations[0].code == "eligibility-review"


def test_typesetting_whitespace_does_not_change_eligibility():
    validator = ExtractionValidator()
    validator.set_source("ThegalaxiesA-12andB-25areUDGcandidates.")
    row = {
        "galaxy_name": "A-12",
        "distance_mpc": 42,
        "eligibility": {"status": "candidate", "quote": "The galaxies A-12 and B-25 are UDG candidates."},
    }
    assert validator.is_valid(row)
    row["eligibility"]["quote"] = "The galaxies A-12 and C-25 are UDG candidates."
    assert not validator.is_valid(row)


def test_shared_prefix_requires_same_series_and_host():
    validator = ExtractionValidator()
    quote = "NGC 1052-DF2 and DF4 are two ultra-diffuse galaxies."
    validator.set_source(quote)
    row = {"distance_mpc": 20, "eligibility": {"status": "udg", "quote": quote}}
    assert validator.is_valid(dict(row, galaxy_name="NGC 1052-DF4"))
    assert not validator.is_valid(dict(row, galaxy_name="NGC 1053-DF4"))
    assert not validator.is_valid(dict(row, galaxy_name="NGC 1052-AB4"))

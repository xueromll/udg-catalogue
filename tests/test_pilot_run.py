import asyncio
import json

import pytest
from sci_etl_core import RawRecord

from validation import run_pilot


def test_pilot_outputs_are_isolated(catalogue_config, tmp_path, monkeypatch):
    class Client:
        model = "offline"

        async def complete_json(self, system_prompt, user_content, timeout=None):
            return {
                "galaxies": [
                    {
                        "galaxy_name": "DF2",
                        "eligibility": {"status": "candidate", "quote": user_content},
                        "distance_mpc": 18,
                    },
                    {"galaxy_name": "DF3", "distance_mpc": 19},
                ]
            }

        async def aclose(self):
            pass

    monkeypatch.setattr(run_pilot, "build_llm_client", lambda _: Client())
    folder = tmp_path / "run"
    inputs = [(RawRecord(record_id="test", title="", abstract=""), "DF2 is a UDG candidate.")]
    asyncio.run(run_pilot.run(inputs, folder, catalogue_config))
    result = json.loads((folder / "test.json").read_text())
    assert result["predictions"][0]["distance_mpc"] == 18
    assert result["rejections"][0]["violations"][0]["code"] == "eligibility-review"
    assert (folder / "data/measurement_provenance.jsonl").is_file()
    assert not catalogue_config.paths.raw_catalogue.exists()
    with pytest.raises(FileExistsError):
        asyncio.run(run_pilot.run(inputs, folder, catalogue_config))


def test_scoring_separates_extra_estimates_from_missing_and_excluded():
    from validation.score_pilot import compare, metrics

    row = dict(
        paper="P01",
        slot="P01-1",
        galaxy_name="A",
        field="distance_mpc",
        normalized="10",
        lower="9.5",
        upper="10.5",
        status="reported",
        eligible="yes",
    )
    predictions = [(1, {"distance_mpc": 9.5}), (2, {"distance_mpc": 11})]
    matched = compare(row, predictions)
    assert (matched["tp"], matched["fp"], matched["fn"]) == (1, 1, 0)
    wrong = compare(row, predictions[1:])
    assert (wrong["tp"], wrong["fp"], wrong["fn"]) == (0, 1, 1)
    assert compare(row, [])["fn"] == 1
    assert compare(dict(row, status="limit"), predictions)["fp"] == 2
    assert compare(dict(row, status="ambiguous"), predictions)["status"] == "excluded"
    assert compare(dict(row, paper="P08"), predictions)["status"] == "diagnostic"
    assert metrics("all", [matched, wrong])["recall"] == 0.5
    assert metrics("all", [compare(row, [])])["precision"] == ""

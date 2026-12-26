import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from udg_catalogue.ui.review import (
    candidates,
    decisions,
    read_groups,
    source_url,
    sources,
)


def measurement(value=13):
    return dict(
        galaxy_name="DF2",
        catalogue_row=2,
        field="distance_mpc",
        value=value,
        unit="Mpc",
        selected=value == 13,
        record_id="1803.10237v1",
        origin="observed",
        candidate_count=2,
        value_disagreement=True,
        evidence=dict(
            status="located",
            conversion="identity",
            original=str(value),
            unit="Mpc",
            claim=dict(
                quote=f"DF2 at {value} Mpc",
                record_id="1803.10237v1",
                predicate="distance_mpc",
                quantity=dict(canonical=dict(unit="Mpc", value=value)),
            ),
        ),
    )


@pytest.fixture
def frame():
    return pd.DataFrame(
        dict(galaxy_name=["A", "DF2"], source_papers=["", "1803.10237v1"], distance_mpc=[None, 13.0])
    )


def write(tmp_path, items):
    path = tmp_path / "measurement_provenance.jsonl"
    path.write_text("".join(json.dumps(i) + "\n" for i in items))
    return path


def test_review_filters(frame, tmp_path):
    groups = read_groups(frame, write(tmp_path, [measurement(), measurement(21.7)]))
    assert decisions(groups, frame.iloc[:1]).empty
    row = decisions(groups, frame.iloc[1:]).iloc[0]
    assert row.decision == "hold" and pd.isna(row.value)
    assert list(candidates(groups[2, "distance_mpc"]).value) == [13, 21.7]
    assert source_url("1803.10237v1") == "https://arxiv.org/abs/1803.10237v1"
    assert source_url("https://example.org") is None
    assert sources({}) == []


@pytest.mark.parametrize(
    "change",
    [
        dict(catalogue_row=1),
        dict(selected=True),
        dict(value_disagreement=False),
        dict(record_id="bad"),
        dict(value=float("inf")),
        dict(evidence={"status": "located", "claim": {"quote": " "}}),
        dict(value=99),
        dict(candidate_count=3),
    ],
)
def test_reject_mismatch(tmp_path, frame, change):
    with pytest.raises(ValueError):
        read_groups(frame, write(tmp_path, [measurement(), dict(measurement(20), **change)]))


def test_missing_rows(tmp_path, frame):
    with pytest.raises(ValueError):
        read_groups(frame, write(tmp_path, []))
    frame.loc[1, "distance_mpc"] = 19
    with pytest.raises(ValueError):
        read_groups(frame, write(tmp_path, [measurement(), measurement(20)]))


def test_live_review(tmp_path, frame, monkeypatch):
    frame = frame.assign(
        constellation="Cetus",
        cluster_id=-1,
        quality_flag="Needs Review",
        completeness_pct=50.0,
        ra=None,
        dec=None,
        stellar_mass_solar=None,
        effective_radius_kpc=None,
        dark_matter_fraction=None,
    )
    frame.to_csv(tmp_path / "demo.csv", index=False)
    cfg = tmp_path / "config.yaml"
    cfg.write_text("paths:\n  sorted_catalogue: demo.csv\nembeddings:\n  enabled: false\n")
    monkeypatch.setenv("UDG_CATALOGUE_CONFIG", str(cfg))
    path = write(tmp_path, [measurement(), measurement(21.7)])
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60).run()
    assert not app.exception
    assert any("conflicting values" in warning.value for warning in app.warning)
    assert app.dataframe[-1].value.value.tolist() == [13, 21.7]
    assert len(app.code) == 2
    path.write_text("")
    app.run()
    assert not app.exception
    assert any("does not match" in x.value for x in app.error)


def test_pilot_reference_digest(tmp_path):
    from udg_catalogue.ui.review import pilot_comparisons

    (tmp_path / "review-manifest.json").write_text('{"review_copy_sha256":"bad"}')
    (tmp_path / "reference.csv").write_text("invalid")
    with pytest.raises(ValueError, match="digest"):
        pilot_comparisons(pd.DataFrame(), tmp_path)


def test_archive_links_and_context(tmp_path):
    from udg_catalogue.ui.review import distance_history, pilot_comparisons

    root = Path(__file__).resolve().parents[1]
    frame = pd.read_csv(root / "data/udg_database_sorted.csv")
    checks = pilot_comparisons(frame)
    assert len(checks) == 32 and checks[0]["comparison"] == "Different value"
    assert checks[0]["catalogue_value"] == 68
    history = distance_history(frame)
    assert len(history) == 13 and len(set(r["record_id"] for r in history)) == 9
    assert history[-1]["role"] == "Model fit"
    assert history[-1]["pdf"].endswith("2408.05269v1#page=1")
    assert not distance_history(frame, tmp_path)
    changed = frame[frame.galaxy_name == "AGC 114905"].assign(source_papers="1909.01363v2", distance_mpc=79)
    assert len(distance_history(changed)) == 1
    assert not any(x["field"] == "distance_mpc" for x in pilot_comparisons(changed))


def test_screened_galaxy_table_distinguishes_missing_held_and_zero(tmp_path, frame):
    from udg_catalogue.ui.review import analysis_table

    groups = read_groups(frame, write(tmp_path, [measurement(), measurement(21.7)]))
    choices = decisions(groups, frame)
    result = analysis_table(frame, choices)
    assert result.distance_mpc.isna().all()
    assert list(result.distance_mpc_status) == ["missing", "hold"]
    assert list(result.usable_fields) == [0, 0]
    assert "source_papers" not in result and "quality_flag" not in result
    with pytest.raises(ValueError):
        analysis_table(frame.iloc[:1], choices)
    result = analysis_table(frame.iloc[1:], choices.assign(value=0.0, decision="provisional"))
    assert result.at[1, "catalogue_row"] == 2
    assert result.at[1, "usable_fields"] == 1
    assert result.at[1, "distance_mpc"] == 0
    assert result.at[1, "distance_mpc_paper"] == "1803.10237v1"


def test_standalone_report_is_escaped_and_has_traceable_sources():
    from validation.export_review import paper, report

    assert "<script>" not in paper("<script>")
    html = "".join(report([]))
    assert "2408.05269v1#page=1" in html
    assert "76 ± 5" in html and html.count("<details>") == 32

import hashlib
import json
from decimal import Decimal

import pytest
from validation.independent import evaluate, research
from validation.independent.claims import structured, summarize


def item(quote="3100 ± 200 pc"):
    return dict(
        catalogue_row=1,
        field="effective_radius_kpc",
        value=3.1,
        unit="kpc",
        record_id="a",
        selected=True,
        galaxy_name="Galaxy",
        raw_row=1,
        origin="assumed",
        evidence=dict(status="located", claim=dict(quote=quote), unit="pc", original="3100"),
    )


def test_literal_units():
    assert structured(item())["plus"] == Decimal("0.2")
    value = structured(item("3100 +150 −200 pc"))
    assert value["minus"] == Decimal("0.2")
    assert value["plus"] == Decimal("0.15")
    for quote in [
        "−3100 ± 200 pc",
        "3100 ± 20 kpc",
        "3100 ± 2 pc and 3100 ± 3 pc",
        "3100 ± 2 pc/s",
        "13100 ± 200 pc",
    ]:
        assert structured(item(quote))["check"] == "review"
    assert structured(dict(item(), value=3100))["check"] == "review"
    assert structured(dict(item(), evidence={"status": "legacy"}))["minus"] == ""


def test_alternatives():
    a = item()
    b = dict(item(), value=3.3, record_id="b", selected=False)
    values, queue = summarize([a, b])
    assert [r["selected"] for r in values] == [True, False]
    assert queue[0]["known_sources"] == 2 and queue[0]["assumed"]
    with pytest.raises(ValueError):
        summarize([a, a])
    with pytest.raises(ValueError):
        summarize([a, dict(b, unit="pc")])


def test_holdout_integrity():
    root = evaluate.ROOT
    for line in (root / "frozen.sha256").read_text().splitlines():
        digest, file = line.split()
        assert hashlib.sha256((root / file).read_bytes()).hexdigest() == digest
    papers = evaluate.read(root / "papers.csv")
    ids = {r["arxiv_id"] for r in papers}
    assert len(ids) == len(papers) == 20
    assert ids == set(json.loads((root / "pdf-hashes.json").read_text()))
    ref = evaluate.read(root / "reference.csv")
    assert len({(r["slot"], r["field"]) for r in ref}) == len(ref) == 42
    assert sum(r["status"] == "reported" for r in ref) == 27
    assert evaluate.key("KiDS_7.98_-33.27") != evaluate.key("KiDS_7.98_33.27")


def test_clustered_intervals():
    rows = [dict(field="ra", paper="a", tp=1, fp=0, fn=0)] * 5 + [
        dict(field="ra", paper="b", tp=0, fp=0, fn=1)
    ]
    metric = evaluate.interval("all", rows)
    assert metric["recall"] == 5 / 6
    assert metric["precision_low"] == ""
    assert metric["recall_low"] == 0 and metric["recall_high"] == 1
    assert evaluate.interval("dec", rows)["precision"] == ""


def test_review(tmp_path):
    root = evaluate.ROOT
    stats = research.review(root.parent / "pilot-review/frozen.csv", root / "reference.csv", tmp_path)
    assert stats["pairs"] == 1
    assert research.errors("11 ± 3 ± 1") == ""
    assert research.errors("11 ± 0.3") == "0.3"
    ledger = evaluate.read(tmp_path / "reviewed-values.csv")
    assert all(not r["normalized"] for r in ledger if r["status"] == "limit")
    assert evaluate.read(tmp_path / "cross-paper.csv")[0]["absolute_difference"] == "0.3"


def test_distance_sensitivity():
    import pandas as pd

    frame = pd.DataFrame(
        dict(
            distance_mpc=[10, 10, 10, None],
            effective_radius_kpc=[1.4, 1.5, 2.0, 3.0],
            stellar_mass_solar=[10, 20, 30, 40],
        )
    )
    low, base, high = research.sensitivity(frame)
    assert base["rows"] == 3
    assert low["crosses_down"] == 1 and high["crosses_up"] == 1
    assert high["median_stellar_mass_solar"] == pytest.approx(24.2)


def test_triage_does_not_promote_an_alternative():
    from validation.independent.triage import triage

    a = dict(
        row="1",
        field="distance_mpc",
        selected="True",
        value="13",
        galaxy="G",
        origin="unknown",
        source="paper",
        status="located",
        raw_error="",
        unit="Mpc",
    )
    b = dict(a, selected="False", value="20", origin="observed")
    (decision,) = triage([a, b])
    assert decision["current"] == "13" and decision["disposition"] == "hold"
    assert "disagreement" in decision["reasons"]
    with pytest.raises(ValueError):
        list(triage([b]))

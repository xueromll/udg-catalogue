import pytest
from udg_catalogue.screening import review_reasons
from validation.independent.check_continuations import aligned_error


def test_header_and_error_column():
    line = "AGC 1     12.3    14.5"
    page = line + "\n                          +20\n(UDG)     ±1.2    ±3.1"
    assert aligned_error(page, "AGC 1", 2)[:2] == ("12.3", "1.2")
    for bad in (page + "\n" + page, page.replace("±1.2", "    "), page.replace("(UDG)", "AGC 2")):
        with pytest.raises(ValueError):
            aligned_error(bad, "AGC 1", 2)


@pytest.mark.parametrize(
    "quote,accepted",
    [
        ("D = 20 ± 1", True),
        ("20±1", True),
        ("20 ± 10", False),
        ("20 ± 1.25", False),
        ("20 ± 1e5", False),
        ("20 ± 1%", False),
        ("20 ± 1 ± 3", False),
        ("20 ± 1 and 20 ± 1", False),
        ("120 ± 1", False),
        ("−20 ± 1", False),
    ],
)
def test_uncertainty_spacing(quote, accepted):
    item = dict(
        field="distance_mpc",
        value=20,
        value_disagreement=False,
        origin="observed",
        record_id="a",
        evidence=dict(status="located", original="20", unit="Mpc", uncertainty="±1", claim=dict(quote=quote)),
    )
    assert (review_reasons(item) == []) is accepted


@pytest.mark.parametrize("error", ["±1 ±2", "+3 -4", "± 1 dex", "± 1%"])
def test_complex_error_requires_a_review(error):
    item = dict(
        field="distance_mpc",
        value=20,
        value_disagreement=False,
        origin="observed",
        record_id="a",
        evidence=dict(
            status="located", original="20", unit="Mpc", uncertainty=error, claim=dict(quote="20 " + error)
        ),
    )
    assert review_reasons(item) == ["unverified-uncertainty"]

import pytest
from udg_catalogue.conversions import conversion_issue, converted
from udg_catalogue.screening import review_reasons


@pytest.mark.parametrize(
    "field,raw,unit,expected",
    [
        ("ra", "03 20 21.1", "h:m:s", 50.087917),
        ("dec", "−00:52:00.9", "d:m:s", -0.866917),
        ("dec", "+90 00 00", "d:m:s", 90.0),
        ("effective_radius_kpc", "3100", "pc", 3.1),
        ("stellar_mass_solar", "8.02", "log10(M*/Msun)", 104712854.8),
        ("stellar_mass_solar", "2.2", "10^8 M⊙", 2.2e8),
        ("distance_mpc", "76000", "kpc", 76),
        ("dark_matter_fraction", "0", "%", 0),
        ("dark_matter_fraction", "82", "%", 0.82),
    ],
)
def test_supported_and_incorrect(field, raw, unit, expected):
    item = dict(field=field, value=expected, evidence=dict(original=raw, unit=unit))
    assert conversion_issue(item) is None
    assert conversion_issue(dict(item, value=expected + 10)) == "conversion-mismatch"


@pytest.mark.parametrize(
    "field,raw,unit",
    [
        ("ra", "24:00:00", "h:m:s"),
        ("ra", "12:60:00", "h:m:s"),
        ("ra", "00:30", "h:m:s"),
        ("dec", "90:00:01", "d:m:s"),
        ("stellar_mass_solar", "8", "dex"),
        ("stellar_mass_solar", "999", "log10(M_sun)"),
        ("distance_mpc", "76 ± 5", "Mpc"),
        ("effective_radius_kpc", "3", "arcsec"),
        ("distance_mpc", ">20", "Mpc"),
    ],
)
def test_unresolved(field, raw, unit):
    assert converted(field, raw, unit) is None
    assert (
        conversion_issue(dict(field=field, value=2, evidence=dict(original=raw, unit=unit)))
        == "unverified-conversion"
    )


def test_located_wrong_unit_stays_out_of_export():
    row = dict(
        field="effective_radius_kpc",
        record_id="a",
        origin="observed",
        value_disagreement=False,
        value=3.1,
        evidence=dict(status="located", unit="pc", original="31"),
    )
    assert review_reasons(row) == ["conversion-mismatch"]

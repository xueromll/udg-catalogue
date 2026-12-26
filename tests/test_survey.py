import csv
import json

import pytest
from udg_catalogue.layout import table_blocks
from udg_catalogue.screening import review_reasons, write_screened
from udg_catalogue.validation import counted_member

S = "The final sample consists of 2 UDGs."
C = "Table 4: Parameters of the 2 UDG candidates."
R = "CAT_1 12 13\nCAT_2∗ 16 15"
E = dict(table="Table 4", quote=S, status="candidate", member_quote="CAT_2∗ 16 15")


def test_counted():
    assert counted_member([(C, R)], "CAT_2", [S], E)
    assert not counted_member([(C, R)], "CAT_2", [S, S], E)
    assert not counted_member([(C, R)], "CAT_2", [S + " Additional text"], E)
    assert not counted_member([(C, R)], "CAT_2", [S], dict(E, table=""))
    assert not counted_member([(C, R)], "CAT_2", [S], dict(E, member_quote="CAT_2∗ 1"))
    assert not counted_member([(C, R)], "CAT_2", [S], dict(E, status="udg"))
    assert not counted_member([(C, R)], "CAT_2", [S], dict(E, member_quote="CAT_2∗ 16 15 1"))
    assert not counted_member([(C, R)], "CAT", [S], E)
    assert not counted_member([(C, R), (C, R)], "CAT_2", [S], E)
    mixed = S[:-1] + ", including 2 field systems and 1 UDGs associated with galaxy groups or clusters."
    assert not counted_member([(C, R)], "CAT_2", [mixed], dict(E, quote=mixed))


@pytest.mark.parametrize(
    "caption,rows",
    [
        (C, R.replace("CAT_1", "CAT_2")),
        (C, R.splitlines()[1]),
        (C.replace("2", "3"), R),
        (C.replace("Parameters", "Comparison"), R),
        (C.replace("Parameters", "Mixed properties"), R),
    ],
)
def test_reject_partial(caption, rows):
    assert not counted_member([(caption, rows)], "CAT_2", [S], E)


def test_survey():
    quote = "SCOPE comprises H i observations of 2 UDGs."
    assert counted_member(
        [("Table 4: H i properties of our galaxy sample.", R)],
        "CAT_2",
        [quote],
        dict(E, quote=quote, status="udg"),
    )
    page = " " * 50 + "Table 4: Sample\n     Name     Distance\n     CAT_2    16"
    assert "CAT_2 16" in next(table_blocks(page, centered=True))


def test_screened(tmp_path):
    a = dict(
        catalogue_row=1,
        galaxy_name="A",
        field="ra",
        unit="deg",
        record_id="id",
        raw_row=1,
        origin="observed",
        selected=True,
        value=0,
        value_disagreement=False,
        evidence=dict(
            status="located", original="0", unit="deg", uncertainty="± 2", claim=dict(quote="0 ± 2 deg")
        ),
    )
    assert review_reasons(a) == []
    for quote in ["10 ± 2", "0 ± 20", "0 ± 2.4", "0 10 ± 2"]:
        assert review_reasons(dict(a, evidence=dict(a["evidence"], claim=dict(quote=quote)))) == [
            "unverified-uncertainty"
        ]
    b = dict(a, value_disagreement=True, record_id="", eligibility={"table": "Table 1"}, origin="assumed")
    assert len(review_reasons(b)) == 4
    source = tmp_path / "in"
    source.write_text("".join(json.dumps(v) + "\n" for v in (a, b, dict(a, selected=False))))
    write_screened(source, tmp_path / "out")
    with (tmp_path / "out").open() as f:
        rows = list(csv.DictReader(f))
    assert [r["value"] for r in rows] == ["0", ""]


@pytest.mark.parametrize(
    "rows",
    [
        R + "\nOTHER_3 10 18",
        "SDSS J1224 13 16\n" + R,
        R + "\nCAT_3 ... 17",
        R.replace("12 13", "12 13 comparison"),
        R.replace("12 13", "12 13 interloper"),
        R + "\n3 15 19",
        "Name control sample\n" + R,
        R + "\nNotes: additional sources",
    ],
)
def test_counted_table_must_account_for_every_data_row(rows):
    assert not counted_member([(C, rows)], "CAT_2", [S], E)


def test_counted_table_accepts_column_headers_and_numeric_continuations():
    rows = "Name Distance Radius\n[Mpc] [kpc]\n(1) (2) (3)\n" + R + "\n−1.2 +2"
    assert counted_member([(C, rows)], "CAT_2", [S], E)

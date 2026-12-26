import subprocess

import pytest
from sci_etl_core.parsers import PdfPlumberParser

from udg_catalogue.evidence import locate
from udg_catalogue.layout import LayoutParser, table_blocks
from udg_catalogue.validation import ExtractionValidator


def test_reading_order_and_alignment(monkeypatch):
    def fake(command, **kwargs):
        text = "Left paragraph.\nRight paragraph.\f"
        if "-layout" in command:
            text = "Table 1. Properties\nof our sample.\n\nName    Distance\nAGC 3     45\nNote: End\f"
        return subprocess.CompletedProcess(command, 0, stdout=text.encode())

    monkeypatch.setattr(subprocess, "run", fake)
    result = LayoutParser().extract_text(b"pdf")
    assert result.startswith("Left paragraph.\nRight paragraph.")
    assert "Table 1. Properties of our sample.\nName Distance\nAGC 3 45" in result
    assert "Note" not in result


@pytest.mark.parametrize("fail", [True, False])
def test_poppler_unavailable_or_empty(monkeypatch, fail):
    def fake(command, **kwargs):
        if fail:
            raise FileNotFoundError
        return subprocess.CompletedProcess(command, 0, stdout=b"")

    monkeypatch.setattr(subprocess, "run", fake)
    monkeypatch.setattr(PdfPlumberParser, "extract_text", lambda self, data: "fallback")
    assert LayoutParser().extract_text(b"pdf") == "fallback"


def test_table_boundaries():
    text = "Table 1. Data\nA    22\nTable 2. Empty\nTable 3. More\nB    33\n" + "x" * 70
    blocks = list(table_blocks(text))
    assert len(blocks) == 2
    assert "B 33" not in blocks[0]
    assert "A 22" not in blocks[1]


def test_offsets_recover_exact_source_and_keep_numbers():
    source = "Note. Phys-\nical radius  −3.5 kpc."
    start, end = locate(source, "Physical radius -3.5 kpc")[0]
    assert source[start:end] == "Phys-\nical radius  −3.5 kpc"
    assert locate(source, "Physical radius 3.5 kpc") == []
    assert locate("A 1 23", "A 123") == []
    assert len(locate("A 3.5 and A  3.5", "A 3.5")) == 2


GROUP = "Our sample consists of six UDGs from a survey by Smith et al. (2020)."
TABLE = "[Table layout]\nTable 2. Properties of our sample.\nName Radius\nAGC 5 30\n[/Table layout]"


@pytest.mark.parametrize(
    ("statement", "table", "member", "valid"),
    [
        (GROUP, TABLE, "AGC 5 30", True),
        (GROUP, TABLE, "AGC 5 31", False),
        (GROUP, TABLE, "AGC 5", False),
        (GROUP, TABLE.replace("AGC 5", "AGC 55"), "AGC 55 30", False),
        (GROUP, TABLE.replace("2.", "3."), "AGC 5 30", False),
        (GROUP, TABLE.replace("our sample", "comparison galaxies"), "AGC 5 30", False),
        (GROUP, TABLE + "\n" + TABLE, "AGC 5 30", False),
        ("Our sample consists of UDGs and dwarf galaxies.", TABLE, "AGC 5 30", False),
        ("Some members of our sample are UDGs.", TABLE, "AGC 5 30", False),
        ("We studied our sample of possible UDGs.", TABLE, "AGC 5 30", False),
        ("Our sample consists of future UDGs.", TABLE, "AGC 5 30", False),
    ],
)
def test_group_membership_requires_unmixed_classification_and_linked_row(statement, table, member, valid):
    validator = ExtractionValidator()
    validator.set_source(statement + "\n\n" + table)
    eligibility = {"status": "udg", "quote": statement, "table": "Table 2", "member_quote": member}
    assert validator.is_valid({"galaxy_name": "AGC 5", "distance_mpc": 30, "eligibility": eligibility}) is valid


def test_blank_quote_is_never_grounded():
    assert locate("measurements", "   ") == []


def test_formatted_quote_roundtrips_to_actual_text():
    from sci_etl_core.claims import Claim, ExtractionStamp, content_hash

    from udg_catalogue.provenance import capture

    text = "DF1 has a phys-\nical radius of  2 kpc."
    entity = {
        "galaxy_name": "DF1",
        "effective_radius_kpc": 2,
        "evidence": {
            "effective_radius_kpc": {
                "original": "2",
                "unit": "kpc",
                "conversion": "identity",
                "quote": "DF1 has a physical radius of 2 kpc.",
            }
        },
    }
    stamp = ExtractionStamp(model="model", prompt_hash="hash", schema_hash="", extractor_version="test")
    result = capture(entity, "p", text, stamp, content_hash(text))
    item = result["_provenance"]["fields"]["effective_radius_kpc"]
    claim = Claim.from_row(item["claim"])
    assert item["alignment"] == "formatting"
    assert claim.span.quote == text
    assert text[claim.span.start : claim.span.end] == claim.span.quote


@pytest.mark.parametrize(
    ("member", "expected"),
    [
        ("AGC 5 30 +2\n−3 12", True),
        ("AGC 5 30 +2 -3 12", True),
        ("AGC 5 3", False),
        ("AGC 5 30 +2 -3 12 AGC 6 50", False),
        ("AGC 5 30 +2 -4 12", False),
    ],
)
def test_wrapped_rows_stop_at_next_object(member, expected):
    validator = ExtractionValidator()
    validator.set_source(GROUP + "\n\n" + TABLE.replace("AGC 5 30", "AGC 5 30 +2\n−3 12\nAGC 6 50"))
    eligibility = {"status": "udg", "quote": GROUP, "table": "Table 2", "member_quote": member}
    assert validator.is_valid({"galaxy_name": "AGC 5", "distance_mpc": 30, "eligibility": eligibility}) is expected


def test_no_number_prefix_or_sign_loss():
    assert not locate("−5 kpc", "5 kpc")
    assert not locate("D = 23.8", "D = 23")
    assert not locate("D = 123", "23")


def test_only_unique_cited_table_can_resolve_repeated_quotes():
    from udg_catalogue.evidence import table_span

    source = "AGC 5 30\n" + TABLE
    (span,) = table_span(source, "Table 2, row AGC 5", "AGC 5 30")
    assert span[0] == source.rindex("AGC 5 30")
    assert table_span(source, "Table 1", "AGC 5 30") == []
    assert table_span(source + "\n" + TABLE, "Table 2", "AGC 5 30") == []
    assert table_span(source, "Table 2 and Table 3", "AGC 5 30") == []


def test_cited_table_alignment_survives_capture():
    from sci_etl_core.claims import ExtractionStamp, content_hash

    from udg_catalogue.provenance import capture

    source = "AGC 5 30\n" + TABLE
    evidence = {"quote": "AGC 5 30", "unit": "Mpc", "original": "30", "conversion": "identity", "location": "Table 2"}
    entity = {"galaxy_name": "AGC 5", "distance_mpc": 30, "evidence": {"distance_mpc": evidence}}
    stamp = ExtractionStamp(model="m", prompt_hash="p", schema_hash="", extractor_version="v")
    entry = capture(entity, "p", source, stamp, content_hash(source))["_provenance"]["fields"]["distance_mpc"]
    assert entry["scope"] == "cited-table"
    assert entry["claim"]["span_start"] == source.rindex("AGC 5 30")

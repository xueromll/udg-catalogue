from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping
from typing import Any

from sci_etl_core.claims import sentence_bounds
from sci_etl_core.processors import (
    KeywordExclusionValidator,
    RecordValidator,
    ValidationResult,
    Violation,
)
from udg_catalogue.config import (
    KEY_COLUMN,
    MEASUREMENT_FIELDS,
    MEASUREMENT_RANGES,
    PHYSICAL_FIELDS,
    POSITION_FIELDS,
    STRICTLY_POSITIVE_FIELDS,
)
from udg_catalogue.evidence import compact, fold

SIMULATION_KEYWORDS: tuple[str, ...] = (
    "sim",
    "simulation",
    "mock",
    "synthetic",
    "toy",
    "model",
    "tng",
    "illustris",
    "fire",
    "eagle",
    "romulus",
    "nihao",
    "gadget",
    "gizmo",
    "subhalo",
    "test",
    "example",
    "idealized",
    "artific",
)
_NULL_LIKE_NAMES = frozenset({"null", "none", "unknown", "n/a", "nan", ""})
PAPER_LOCAL_NAME = re.compile(r"(?:(?:id|no\.?|object|source|#)\s*)?\d+", re.IGNORECASE)


class HasAnyMeasurement(RecordValidator):
    """Accept a record with a physical measurement, or with a complete sky position.

    ``ra`` or ``dec`` alone locates nothing, so neither counts on its own.
    """

    def __init__(
        self,
        physical_fields: Iterable[str] = PHYSICAL_FIELDS,
        position_fields: Iterable[str] = POSITION_FIELDS,
    ) -> None:
        self._physical_fields = tuple(physical_fields)
        self._position_fields = tuple(position_fields)

    def is_valid(self, record: dict[str, Any]) -> bool:
        if any(record.get(field) is not None for field in self._physical_fields):
            return True
        return all(record.get(field) is not None for field in self._position_fields)


def _violation(code: str, field: str | None, message: str) -> ValidationResult:
    return ValidationResult(
        violations=(Violation(code=code, field=field, severity="error", message=message),)
    )


class GalaxyValidator(RecordValidator):
    """Apply the catalogue rules and say which one a rejected galaxy broke.

    A galaxy is rejected when its name is missing, matches a simulation
    keyword, or only has meaning inside one paper, such as ``4692`` or
    ``ID 4692``; when a value lies outside its physical range; or when it has
    neither a physical measurement nor a complete sky position. Out-of-range
    values reject the galaxy rather than being clipped, since a value such as a
    dark-matter fraction of 96 usually means the paper was misread.
    """

    def __init__(
        self,
        simulation_keywords: Iterable[str] = SIMULATION_KEYWORDS,
        measurement_ranges: Mapping[str, tuple[float, float]] = MEASUREMENT_RANGES,
        strictly_positive_fields: Iterable[str] = STRICTLY_POSITIVE_FIELDS,
    ) -> None:
        self._keyword_validators = {
            keyword: KeywordExclusionValidator(KEY_COLUMN, [keyword]) for keyword in simulation_keywords
        }
        self._measurement_ranges = dict(measurement_ranges)
        self._strictly_positive_fields = frozenset(strictly_positive_fields)
        self._has_measurement = HasAnyMeasurement()

    def is_valid(self, record: dict[str, Any]) -> bool:
        return self.validate(record).ok

    def validate(self, record: dict[str, Any]) -> ValidationResult:
        """Return the first rule the galaxy breaks, with a code a reviewer can filter on, or no violation."""
        name = str(record.get(KEY_COLUMN, "")).strip()
        if name.lower() in _NULL_LIKE_NAMES:
            return _violation("no-name", KEY_COLUMN, "no galaxy name")
        if PAPER_LOCAL_NAME.fullmatch(name):
            return _violation(
                "paper-local-name", KEY_COLUMN, f"name {name!r} only identifies the object within its paper"
            )
        for keyword, validator in self._keyword_validators.items():
            if not validator.is_valid(record):
                return _violation(
                    "simulation-keyword", KEY_COLUMN, f"name matches simulation keyword {keyword!r}"
                )
        for field, (low, high) in self._measurement_ranges.items():
            violation = self._range_violation(field, record.get(field), low, high)
            if violation is not None:
                return violation
        if not self._has_measurement.is_valid(record):
            return _violation(
                "no-measurement",
                None,
                "no measurements (every physical field is null and the position is incomplete)",
            )
        return ValidationResult()

    def _range_violation(self, field: str, value: Any, low: float, high: float) -> ValidationResult | None:
        if value is None:
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            if field in POSITION_FIELDS:
                return _violation("not-a-number", field, f"{field}={value!r} is not a number in degrees")
            return None
        if math.isnan(number):
            return None
        if field in self._strictly_positive_fields and number <= low:
            return _violation("not-positive", field, f"{field}={number:g} must be greater than {low:g}")
        if not low <= number <= high:
            return _violation("out-of-range", field, f"{field}={number:g} is outside [{low:g}, {high:g}]")
        return None


def build_galaxy_validator() -> GalaxyValidator:
    return GalaxyValidator()


_UDG = re.compile(r"\b(?:udgs?|ultra[\s-]*diffuse galax(?:y|ies))\b", re.I)
_DISQUALIFY = re.compile(
    r"\b(?:progenitors?|precursors?|future|descendants?|simulated|synthetic|mock|"
    r"comparison|control|become|becomes|becoming|evolve[sd]?|evolving|will|never|"
    r"not|neither|non[- ]?udgs?|excluded|misclassified|unlikely)\b",
    re.I,
)


def _designation(name: str) -> re.Pattern[str]:
    """Recognize an explicitly shared catalogue prefix in a pair such as NGC 1052-DF2 and DF4."""
    literal = re.escape(name)
    pair = re.fullmatch(r"(.+?\d+)[-–]([A-Za-z]+)(\d+)", name)
    if pair:
        prefix, series, number = map(re.escape, pair.groups())
        shared = rf"{prefix}[-–]{series}\d+\s+(?:and|&)\s+[-–]?{series}{number}"
        literal = rf"(?:{literal}|{shared})"
    return re.compile(r"(?<!\w)" + literal + r"(?!\w)", re.I)


_TABLE = re.compile(r"^\[Table layout\]\n([^\n]+)\n(.*?)^\[/Table layout\]", re.M | re.S)
_SAMPLE = re.compile(r"\bour sample\b", re.I)
_MIXED = re.compile(
    r"\b(?:some|subset|including|includes?|among|part of|mixed|except|interlopers?|and|both|or|plus|other|only some)\b",
    re.I,
)


def _logical_rows(rows: str):
    """Join wrapped numeric uncertainty lines without ever consuming a new named row."""
    current = ""
    for line in fold(rows).splitlines():
        if current and re.fullmatch(r"[+±-]\d[\d. +±-]*", line):
            current += " " + line
        else:
            if current:
                yield current
            current = line
    if current:
        yield current


def group_member(tables, name: str, statement: str, eligibility: dict) -> bool:
    """Require a homogeneous sample, caption link and an actual data row in one marked table."""
    table = eligibility.get("table")
    member = eligibility.get("member_quote")
    if not isinstance(table, str) or not isinstance(member, str) or not member.strip():
        return False
    if not _SAMPLE.search(statement) or _MIXED.search(statement) or not _UDG.search(statement):
        return False
    if not re.search(
        r"\bour sample (?:consists of|comprises|contains only|is composed of|is made up of)\b",
        statement,
        re.I,
    ):
        return False
    matches = [
        (caption, rows)
        for caption, rows in tables
        if re.match(re.escape(table.strip()) + r"[.:]", caption, re.I)
    ]
    if len(matches) != 1:
        return False
    caption, rows = matches[0]
    if (
        not _SAMPLE.search(caption)
        or _DISQUALIFY.search(caption)
        or re.search(r"\b(?:mixed|subset|except|interlopers?)\b", caption, re.I)
    ):
        return False
    quoted = " ".join(fold(member).split())
    if not re.match(re.escape(name) + r"\s+[+-]?\d", quoted, re.I):
        return False
    return any(
        not _DISQUALIFY.search(line) and (line == quoted or line.startswith(quoted + " "))
        for line in _logical_rows(rows)
    )


def counted_member(tables, name, sentences, eligibility):
    """Bind a complete sample statement to one caption and an independently counted set of rows."""
    if len(sentences) != 1:
        return False
    sentence = " ".join(sentences[0].split())
    if sentence != " ".join(fold(eligibility["quote"]).split()):
        return False
    candidates = re.fullmatch(
        r"The final sample consists of (\d+) UDGs(?:, including (\d+) field systems and "
        r"(\d+) UDGs associated with galaxy groups or clusters)?[.]?",
        sentence,
        re.I,
    )
    survey = re.fullmatch(
        r"[A-Z][A-Z0-9-]{2,} comprises (?:deep, high-resolution )?H i observations of "
        r"(\d+) (?:isolated )?(?:gas-rich )?UDGs(?: obtained with the [\w -]+ interferometers)?[.]?",
        sentence,
    )
    if candidates and eligibility["status"] == "candidate":
        count = int(candidates[1])
        if candidates[2] and int(candidates[2]) + int(candidates[3]) != count:
            return False
        caption_pattern = rf"(?:[\w -]+ of )?the {count} (?:high-quality )?UDG candidates(?: in [\w-]+)?[.]?"
    elif survey and eligibility["status"] == "udg":
        count = int(survey[1])
        caption_pattern = r"H i properties of our galaxy sample[.]?"
    else:
        return False
    table = eligibility.get("table")
    member = eligibility.get("member_quote")
    if not isinstance(table, str) or not isinstance(member, str) or not re.fullmatch(r"Table \d+", table):
        return False
    captions = [
        (cap, rows)
        for cap, rows in tables
        if re.match(re.escape(table) + r"[.:] ", cap)
        and not re.match(re.escape(table) + r"[.] (?:In |While |We )", cap)
    ]
    if len(captions) != 1:
        return False
    caption, rows = captions[0]
    if (
        not re.fullmatch(caption_pattern, caption[len(table) + 2 :], re.I)
        or _DISQUALIFY.search(caption)
        or re.search(r"\b(?:mixed|subset|except|interlopers?|other|possible contaminants)\b", caption, re.I)
    ):
        return False
    designation = re.fullmatch(r"([A-Za-z]+[ _-])[+-]?\d[\d._+-]*", name)
    if not designation:
        return False
    pattern = re.compile(r"(" + re.escape(designation[1]) + r"[+-]?\d[\d._+-]*)[∗*†‡]* [+-]?\d")
    # Count the whole table. Filtering by the requested prefix first can hide
    # comparison objects or a duplicate row from another catalogue.
    members = []
    for line in _logical_rows(rows):
        if _DISQUALIFY.search(line) or re.search(
            r"\b(?:interlopers?|contaminants?|nonmembers?)\b", line, re.I
        ):
            return False
        if not members and re.fullmatch(r"(?:Name|ID) [A-Za-z].*|(?:\[[^\]]+\] *)+|(?:\([^)]+\) *)+", line):
            continue
        match = pattern.match(line)
        if not match:
            return False
        members.append((match[1], line))
    quoted = " ".join(fold(member).split())
    return (
        len(members) == len({key for key, _ in members}) == count
        and re.match(re.escape(name) + r"[∗*†‡]* [+-]?\d", quoted) is not None
        and any(key == name and (line == quoted or line.startswith(quoted + " ")) for key, line in members)
    )


class ExtractionValidator(GalaxyValidator):
    """Screen new extractions against the exact text sent to the model.

    Each request owns its validator. Historical rows still use GalaxyValidator.
    """

    def __init__(self) -> None:
        super().__init__()
        self.sentences: list[tuple[str, str]] = []
        self.tables: list[tuple[str, str]] = []

    def set_source(self, text: str) -> None:
        self.tables = _TABLE.findall(text)
        self.sentences = [(fold(text[a:b]), compact(text[a:b])) for a, b in sentence_bounds(text)]

    def validate(self, record: dict[str, Any]) -> ValidationResult:
        result = super().validate(record)
        if not result.ok:
            return result
        for field in MEASUREMENT_FIELDS:
            value = record.get(field)
            if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
                return _violation("invalid-number", field, "expected a finite JSON number")
        eligibility = record.get("eligibility")
        if not isinstance(eligibility, dict) or eligibility.get("status") not in ("udg", "candidate"):
            return _violation("eligibility-review", "eligibility", "no explicit current UDG classification")
        quote = eligibility.get("quote")
        # Check the entire source sentence. A clipped quote can hide a negation or "progenitor".
        quote = fold(quote) if isinstance(quote, str) else ""
        target = compact(quote)
        matches = [part for part, joined in self.sentences if target and target in joined]
        if not matches:
            return _violation(
                "eligibility-unlocated", "eligibility", "classification quote missing from input"
            )
        name = fold(str(record[KEY_COLUMN]).strip())
        quote = " ".join(quote.split())
        designation = _designation(name)
        direct = designation.search(quote) and _UDG.search(designation.sub(" ", quote))
        group = group_member(self.tables, name, quote, eligibility) and not any(
            _MIXED.search(part) for part in matches
        )
        group = group or counted_member(self.tables, name, matches, eligibility)
        if (
            len(sentence_bounds(quote)) != 1
            or not (direct or group)
            or _DISQUALIFY.search(quote)
            or any(_DISQUALIFY.search(part) for part in matches)
        ):
            return _violation("eligibility-review", "eligibility", "check classification, object or epoch")
        return result

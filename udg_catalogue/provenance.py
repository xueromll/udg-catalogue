"""Keep per-field evidence separate from the public catalogue layout."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
from sci_etl_core.claims import (
    CanonicalValue,
    Claim,
    ClaimContext,
    EvidenceSpan,
    ExtractionStamp,
    Quantity,
    make_claim_id,
)
from sci_etl_core.processors import DeduplicationStep, Processor

from udg_catalogue.config import KEY_COLUMN, MEASUREMENT_FIELDS
from udg_catalogue.evidence import fold, locate, table_span

UNITS = {
    "ra": "deg",
    "dec": "deg",
    "distance_mpc": "Mpc",
    "effective_radius_kpc": "kpc",
    "stellar_mass_solar": "M_sun",
    "dark_matter_fraction": "1",
}
DIMENSIONS = {"Mpc": (("L", 1),), "kpc": (("L", 1),), "M_sun": (("M", 1),)}
ORIGINS = ("observed", "assumed", "fitted", "derived")
ROW_ID = "_raw_row"


def capture(entity: dict, record_id: str, text: str, stamp: ExtractionStamp, text_hash: str) -> dict:
    """Attach trusted offsets only for unambiguous, literal quotations."""
    supplied = entity.get("evidence")
    evidence = supplied if isinstance(supplied, dict) else {}
    fields = {}
    for field in MEASUREMENT_FIELDS:
        if entity.get(field) is None:
            continue
        item = evidence.get(field)
        entry = fields[field] = {"status": "missing", "origin": "unknown"}
        if not isinstance(item, dict):
            continue
        details = {
            key: str(item.get(key) or "").strip() for key in ("quote", "original", "unit", "conversion", "location")
        }
        origin = item.get("origin")
        entry["origin"] = origin if origin in ORIGINS else "unknown"
        for key in ("method", "band", "aperture", "uncertainty"):
            entry[key] = str(item.get(key) or "").strip()
        entry.update(details)
        quote = details["quote"]
        hits = locate(text, quote)
        if not hits:
            entry["status"] = "unlocated"
            continue
        if len(hits) > 1:
            hits = table_span(text, details["location"], quote)
            if len(hits) != 1:
                entry["status"] = "ambiguous"
                continue
            entry["scope"] = "cited-table"
        start, end = hits[0]
        source_quote = text[start:end]
        entry["alignment"] = "exact" if source_quote == quote else "formatting"
        entry["status"] = "incomplete"
        if (
            not details["original"]
            or not re.search(
                r"(?<![0-9.+−-])" + re.escape(fold(details["original"])) + r"(?![0-9]|[.][0-9])", fold(quote)
            )
            or not details["unit"]
            or not details["conversion"]
        ):
            continue
        try:
            value = float(entity[field])
        except (ValueError, TypeError):
            continue
        span = EvidenceSpan(record_id=record_id, start=start, end=end, quote=source_quote)
        context = ClaimContext.from_mapping(
            {key: entry[key] for key in ("origin", "method", "band", "aperture") if entry[key]}
        )
        normalized = CanonicalValue(
            value=value,
            unit=UNITS[field],
            kind=field,
            uncertainty=None,
            dimension=DIMENSIONS.get(UNITS[field], ()),
            conversion_path=(details["conversion"],),
        )
        quantity = Quantity(verbatim=details["original"], unit_text=details["unit"], value=None, canonical=normalized)
        subject = str(entity[KEY_COLUMN])
        identity = make_claim_id(
            record_id=record_id,
            kind="measurement",
            subject=subject,
            predicate=field,
            object="",
            polarity=0,
            context=context,
            quantity=quantity,
            span=span,
            schema_hash=stamp.schema_hash,
        )
        claim = Claim(
            claim_id=identity,
            kind="measurement",
            subject=subject,
            predicate=field,
            quantity=quantity,
            span=span,
            stamp=stamp,
            context=context,
        )
        entry.update(status="located", claim=claim.to_row())
    return {**entity, "_provenance": {"text_hash": text_hash, "stamp": stamp.to_dict(), "fields": fields}}


def _metadata(value) -> dict:
    try:
        extra = json.loads(str(value))
    except ValueError:
        return {}
    return extra if isinstance(extra, dict) else {}


class TracedMerge(Processor):
    """Carry raw row numbers through the same first-present operations as each value."""

    def __init__(self, merge: DeduplicationStep):
        self.merge = merge
        self.by_index: dict[int, list[dict]] = {}

    def process(self, frame: pd.DataFrame) -> pd.DataFrame:
        frame = frame.reset_index(drop=True)
        frame[ROW_ID] = frame.index.astype(str)
        fields = [field for field in MEASUREMENT_FIELDS if field in frame]
        for field in fields:
            frame["_winner_" + field] = frame[ROW_ID].where(frame[field].notna())
        merged = self.merge.process(frame)
        self.by_index.clear()
        raw = frame.to_dict("records")
        for index, row in merged.iterrows():
            members = sorted(map(int, row["source_papers"].split("; ")))
            papers = {str(raw[i]["_record_id"]) for i in members if pd.notna(raw[i]["_record_id"])}
            merged.at[index, "source_papers"] = "; ".join(sorted(papers - {""}))
            candidates = self.by_index[index] = []
            for i in members:
                source = raw[i]
                extra = _metadata(source.get("_extra"))
                provenance = extra.get("_provenance") or {}
                for field in fields:
                    if pd.isna(source[field]):
                        continue
                    selected = int(row["_winner_" + field]) == i
                    evidence = provenance.get("fields", {}).get(field, {"status": "legacy"})
                    candidates.append(
                        {
                            "field": field,
                            "value": source[field],
                            "unit": UNITS[field],
                            "selected": selected,
                            "origin": evidence.get("origin", "unknown"),
                            "eligibility": extra.get("eligibility"),
                            "raw_row": i + 1,
                            "source_name": source[KEY_COLUMN],
                            "record_id": str(source["_record_id"]) if pd.notna(source["_record_id"]) else None,
                            "stamp": provenance.get("stamp"),
                            "text_hash": provenance.get("text_hash"),
                            "evidence": evidence,
                            "galaxy_quote": extra.get("quote"),
                        }
                    )
            for field in fields:
                alternatives = [item for item in candidates if item["field"] == field]
                distinct = len({item["value"] for item in alternatives})
                for item in alternatives:
                    item["candidate_count"] = len(alternatives)
                    item["value_disagreement"] = distinct > 1
        return merged

    def write(self, catalogue: pd.DataFrame, path: Path) -> None:
        """Use one-based data row numbers, independent of names and CSV headers."""
        with path.open("w", encoding="utf-8") as stream:
            for number, (index, row) in enumerate(catalogue.iterrows(), 1):
                for candidate in self.by_index[index]:
                    item = {"catalogue_row": number, "galaxy_name": row[KEY_COLUMN], **candidate}
                    stream.write(json.dumps(item, ensure_ascii=False, allow_nan=False) + "\n")

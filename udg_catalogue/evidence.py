"""Formatting-only alignment. Never approximate numbers or substitute words."""

import re
import unicodedata


def fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(str.maketrans("‐‑–−", "----")).replace("\u00ad", "")


def compact(text: str) -> str:
    return "".join(fold(text).split())


def locate(text: str, quote: str) -> list[tuple[int, int]]:
    """Return at most two spans in original offsets, distinguishing repeats.

    Collapse whitespace, retain boundaries between numeric tokens, and allow
    a hyphenated word to span lines. Never delete an ordinary minus sign.
    """
    if not quote.strip():
        return []
    parts = []
    if quote[0].isdigit():
        parts.append(r"(?<![0-9.+−-])")
    for token in re.findall(r"\s+|\S", quote):
        if token.isspace():
            parts.append(r"\s+")
        elif token in "-‐‑–−":
            parts.append("[-‐‑–−]")
        else:
            parts.append(re.escape(token))
    if quote[-1].isdigit():
        parts.append(r"(?![0-9]|[.][0-9])")
    pattern = "".join(parts)
    # No inserted separators between adjacent digits, signs, or decimals.
    pattern = re.sub(r"(?<=[A-Za-z])(?=[A-Za-z])", lambda _: r"(?:-\r?\n[ \t]*)?", pattern)
    hits = []
    for match in re.finditer(pattern, text):
        hits.append(match.span())
        if len(hits) == 2:
            break
    return hits


def table_span(text: str, location: str, quote: str) -> list[tuple[int, int]]:
    """Disambiguate duplicate readings only inside one explicitly cited layout block."""
    labels = re.findall(r"\bTable\s+([A-Z]?\.?\d+)\b", location, re.I)
    if len(labels) != 1:
        return []
    block = re.compile(
        r"^\[Table layout\]\nTable\s+" + re.escape(labels[0]) + r"[.:][^\n]*\n(.*?)^\[/Table layout\]",
        re.I | re.M | re.S,
    )
    tables = list(block.finditer(text))
    if len(tables) != 1:
        return []
    table = tables[0]
    offset = table.start(1)
    return [(offset + start, offset + end) for start, end in locate(table[1], quote)]

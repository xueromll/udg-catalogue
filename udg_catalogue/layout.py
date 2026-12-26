"""Read prose in column order and retain numerical rows from the physical layout."""

import re
import subprocess

from sci_etl_core.parsers import PdfPlumberParser

_CAPTION = re.compile(r"(?:^| {5,})(Table\s+[A-Z]?\.?\d+[.:]\s+)", re.I)


def table_blocks(page: str, *, centered=False):
    lines = page.splitlines()
    for index, line in enumerate(lines):
        match = _CAPTION.search(line)
        if not match:
            continue
        # Narrow tables can occupy the right column alongside unrelated prose.
        start = match.start(1)
        edge = start if start > 45 else 0
        # A centered full-width caption may start over the middle of a table.
        if (
            centered
            and edge
            and not line[:edge].strip()
            and any(
                re.match(r"^\s*(?:Name|ID)\s{2,}", header, re.I) and header[:edge].strip()
                for header in lines[index + 1 : index + 5]
            )
        ):
            edge = 0
        caption = line[edge:].strip()
        rows = []
        for following in lines[index + 1 : index + 100]:
            if _CAPTION.search(following):
                break
            part = following[edge:].strip()
            if not part:
                continue
            if re.match(r"^(?:Notes?|Fig(?:ure)?)\b", part, re.I):
                break
            if re.search(r"\S {2,}\S", part):
                rows.append(" ".join(part.split()))
            elif rows and len(part) > 65:
                break
            elif not rows:
                caption += " " + part
        if rows:
            yield (
                "[Table layout]\n" + " ".join(caption.split()) + "\n" + "\n".join(rows) + "\n[/Table layout]"
            )


class LayoutParser(PdfPlumberParser):
    """Use Poppler's reading order and physical layout when available."""

    centered = False

    def extract_text(self, content: bytes) -> str:
        def render(*options: str) -> str:
            result = subprocess.run(
                ["pdftotext", "-enc", "UTF-8", *options, "-", "-"],
                input=content,
                capture_output=True,
                timeout=60,
                check=True,
            )
            return result.stdout.decode("utf-8")

        try:
            prose = render()
            physical = render("-layout")
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return super().extract_text(content)
        if not prose.strip():
            return super().extract_text(content)
        pages = []
        for flow, layout in zip(prose.split("\f"), physical.split("\f"), strict=True):
            if flow.strip():
                pages.append("\n\n".join([flow.strip(), *table_blocks(layout, centered=self.centered)]))
        return "\n\n".join(pages)


class SurveyLayoutParser(LayoutParser):
    """Keep left-hand identifiers under centered captions."""

    centered = True

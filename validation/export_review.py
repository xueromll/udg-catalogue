"""Write an offline, script-free inspection report from local catalogue builds."""

import argparse
from html import escape
from pathlib import Path

from udg_catalogue.postprocess import read_catalogue
from udg_catalogue.ui.review import (
    decisions,
    distance_history,
    pilot_comparisons,
    read_groups,
    source_url,
)

STYLE = """
*{box-sizing:border-box} body{margin:0;background:#f3f5f3;color:#192f3b;font:16px/1.55 system-ui,sans-serif}
main,header>div{max-width:1060px;margin:auto;padding:24px} header{background:#113344;color:white}
header>div{padding-block:38px} small{font:600 12px/1.5 monospace;letter-spacing:1.3px;text-transform:uppercase}
h1{font:normal clamp(32px,5vw,53px)/1.1 Georgia;margin:12px 0} h2{font:normal 30px/1.2 Georgia;margin:38px 0 12px}
a{color:#00665c;text-underline-offset:3px} nav{display:flex;flex-wrap:wrap;gap:20px}
section{background:white;border:1px solid #d4deda;border-radius:10px;margin:16px 0;padding:18px}
details{border-top:1px solid #d4deda;padding:13px 0}summary{cursor:pointer;font-weight:600}
summary span{float:right;color:#9c461d}article{padding:10px;border-left:3px solid #699e97;background:#f6f9f8;margin:12px 0}
p{max-width:78ch;margin:10px 0} .note{background:#fff3d8;padding:14px;color:#75390e;border-radius:6px}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
td,th{padding:10px 9px;border-bottom:1px solid #dee7e4;text-align:left;vertical-align:top}
th{background:#e4eeeb} .scroll{overflow:auto} strong{color:#00665c}
@media(max-width:600px){main,header>div{padding:14px} section{padding:10px}summary span{float:none;display:block}}
"""


def e(value):
    return escape(str(value))


def paper(key, page=None):
    url = source_url(key or "")
    if not url:
        return e(key or "No source")
    if page:
        url = url.replace("/abs/", "/pdf/") + "#page=" + str(int(page))
    return f'<a href="{e(url)}">{e(key)}{f" · p. {e(page)}" if page else ""}</a>'


def table(headers, rows):
    head = "".join(f"<th>{e(v)}</th>" for v in headers)
    body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def archive(path):
    frame = read_catalogue(path)
    history = distance_history(frame)
    checks = pilot_comparisons(frame)
    if not history or not checks:
        raise ValueError("Expected the historical release")
    rows = []
    for r in history:
        value = r["distance_mpc"] + (" ± " + r["error_mpc"] if r["error_mpc"] else "")
        rows.append([e(value), e(r["role"]), e(r["context"]), paper(r["record_id"], r["page"])])
    yield '<h2 id="distance">AGC 114905 · distance history</h2>'
    yield '<p class="note">The archived 68 Mpc matches a model fit. The original export cannot identify its winning paper. Several studies reuse earlier distances.</p>'
    yield "<section>" + table(["Mpc", "Role", "Method and assumptions", "PDF"], rows) + "</section>"
    yield f'<h2 id="archive">{len(checks)} archive comparisons</h2><p>These checks compare one cited paper at a time. A difference can reflect method choice or another source. Catalogue units are degrees, Mpc, kpc, solar masses and fractions.</p><section>'
    for r in checks:
        yield f"<details><summary>{e(r['galaxy'])} · {e(r['field'])} <span>{e(r['comparison'])}</span></summary>"
        yield f"<p>Catalogue <b>{e(r['catalogue_value'])}</b> · Paper <b>{e(r['paper_value'])} {e(r['unit'])}</b></p>"
        yield f"<p>{e(r['context'])}</p>{paper(r['source'])} · {e(r['location'])}</details>"
    yield "</section>"


def build(folder):
    df = read_catalogue(folder / "data/udg_database_sorted.csv")
    groups = read_groups(df, folder / "data/measurement_provenance.jsonl")
    fields = decisions(groups, df).sort_values(["candidates", "decision"], ascending=[False, True])
    yield f"<h2>{e(folder.name)} · {len(df)} galaxies</h2><p>{len(fields)} selected fields · {sum(fields.decision == 'hold')} held for review. Expand a field for the alternatives.</p><section>"
    for row in fields.itertuples():
        items = groups[row.catalogue_row, row.field]
        opened = " open" if len(items) > 1 else ""
        yield f"<details{opened}><summary>{e(row.galaxy_name)} · {e(row.field)} <span>{e(row.decision)}</span></summary>"
        if row.reasons:
            yield '<p class="note">' + e(row.reasons.replace("-", " ")) + "</p>"
        for item in items:
            ev = item["evidence"]
            role = "Selected in run" if item["selected"] else "Alternative"
            yield f"<article><strong>{e(item['value'])} {e(item['unit'])}</strong> · {role} · {paper(item['record_id'])}"
            context = [
                item["origin"],
                ev["status"],
                ev.get("location"),
                ev.get("method"),
                ev.get("band"),
                ev.get("aperture"),
            ]
            yield "<p>" + " · ".join(e(x) for x in context if x) + "</p>"
            if ev.get("uncertainty"):
                yield "Extracted uncertainty, verify against source: " + e(ev["uncertainty"])
            yield "</article>"
        yield "</details>"
    yield "</section>"


def report(files):
    yield (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>UDG measurement review</title><style>'
        + STYLE
        + "</style><body>"
    )
    yield "<header><div><small>UDG catalogue / scientific review</small><h1>Which measurement should I use?</h1><p>Compare source papers and methods before adopting a value. Links open the versioned paper on arXiv.</p></div></header>"
    yield '<main><nav><a href="#distance">Distance history</a><a href="#archive">Archive checks</a><a href="#runs">Extraction runs</a></nav>'
    yield from archive(Path("data/udg_database_sorted.csv"))
    yield '<h2 id="runs">Isolated extraction runs</h2><p>These results are separate from the archive. The review screen withholds flagged choices from numerical export. Provisional choices still need a source check.</p>'
    for folder in files:
        yield from build(folder)
    yield "</main></body></html>"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("runs", nargs="+", type=Path)
    args = parser.parse_args()
    content = "\n".join(report(args.runs))
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(content)

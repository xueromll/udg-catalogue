# UDG pilot review

Start with P01 and P02. Use the versioned PDF links below and a copy of
[review.csv](review.csv). The [paper list](papers.csv) fixes the scope.
There are 21 paper–object slots and six fields per slot. Some objects
appear in two papers. Keep those entries separate. The last three slots
are for diagnosis only. No model measurements are supplied.

| ID | Paper | What to inspect | Slots |
|---|---|---|---:|
| P01 | [Nearby tidal streams](https://arxiv.org/pdf/2504.02071v1) | Check whether the authors identify a UDG candidate around NGC 150. | 1 |
| P02 | [NGC 3785 tidal tail](https://arxiv.org/pdf/2410.18811v1) | Candidate at the end of the tail. | 1 |
| P03 | [Baryon-dominated galaxies](https://arxiv.org/pdf/1909.01363v2) | All six study galaxies in paper order. | 6 |
| P04 | [Euclid Perseus dwarfs](https://arxiv.org/pdf/2405.13502v1) | First four explicitly designated UDGs or candidates in table order, then text order. | 4 |
| P05 | [Deep imaging of DF2 and DF4](https://arxiv.org/pdf/2402.04304v2) | DF2 then DF4. | 2 |
| P06 | [NGC 1052 field distances](https://arxiv.org/pdf/2606.05144v2) | DF2 then DF4. Check method and object identity independently. | 2 |
| P07 | [Resolved neutral hydrogen](https://arxiv.org/pdf/2102.04564v1) | Both study galaxies in paper order. Distinguish stellar, gas and dynamical masses. | 2 |
| P08 | [Ram pressure study](https://arxiv.org/pdf/2111.01140v2) | Tables 1 and 2, rows 13, 14 and 16. Check eligibility first. | 3 |

## Record the paper before looking at the pipeline

1. Open the specified paper version. If unavailable, mark the slot unresolved.
   Do not substitute another version silently. Record the name exactly as printed.
   Include real observed UDGs and candidates explicitly identified as such.
   Record eligibility as yes, no or uncertain. A proposed progenitor alone
   does not establish eligibility. Mark unused slots out_of_scope.
2. For each field, enter a status from the list below. Record the source
   page, table and row or section, a short supporting excerpt, original text,
   unit, measurement context and reviewer initials. Preserve uncertainty,
   photometric band, aperture and method where stated.
3. Record the central value separately in decimal degrees (ICRS RA and Dec),
   Mpc, kpc, solar masses or fraction in [0, 1]. Document every conversion.
   Never infer a physical radius from an angle or a distance from redshift.
   Use zero only if reported. Leave unresolved numbers blank.
4. Freeze the completed reference copy before examining predictions. Ask a
   second reader to check ambiguous cases if available. Log disagreements.
   A second reader has not reviewed this template.

| Status | Meaning |
|---|---|
| reported | A central value in the required context is supported. |
| absent | No eligible value after checking tables and text. |
| limit | Only a bound or range. No central prediction expected. |
| ambiguous | Competing measurements, uncertain identity or unclear units. |
| unresolved | Source unavailable or review incomplete. |
| out_of_scope | Ineligible object or unfilled slot. |

## Scoring after review

Restrict scoring to reviewed objects and fields. Match by paper version,
object alias, field and context before merging. Count a prediction against
an absent or limit-only field as extra. Count an omitted reported value
as missing. Flag incorrect values as both a false positive and a false
negative. Exclude ambiguous and unresolved entries from the denominator
and list their counts separately. Report ineligible objects separately.
An unlocated quote is an evidence issue. Keep the prediction in the
numeric assessment. Flag source attribution and conversion issues separately.

For review, use half a unit of the last published digit in the original
unit as a rounding allowance. Convert both endpoints before comparison,
including for logarithmic mass. Do not use scientific error bars as a
rounding allowance. Require consistent units and context. Freeze this rule
before inspecting model results.

Report counts, precision and recall per field for P01–P07. For P05–P06
check whether each selected output links to the correct pre-merge value
and all competing candidates remain accessible. Report P08 separately
because its results have already been inspected.

## How the sample was chosen

Run `python validation/verify_sample.py` from the UDG repository.
The script checks the SHA-256 digest of the released sorted CSV at
e085acc after normalizing line endings and reproduces the eight IDs.
It uses sorted pools and separate Python random shuffles. Seeds 42 and
43 select two single-source, single-row papers and two papers linked to
at least six rows. Seed 44 selects one pair sharing a galaxy. Seed 45
selects one paper linked to two to five rows with at least one populated
dark matter fraction. The diagnostic was fixed in advance.

These are catalogue-based sampling criteria. The papers may contradict
the catalogue. This design cannot estimate overall catalogue accuracy,
screening recall, or missed galaxies outside the chosen scope. It
deliberately includes overlap and challenging cases.

## Running a fresh extraction

From the repository root, place the eight registered PDFs in a separate
directory as versioned arXiv IDs followed by .pdf, or as 1.pdf to 8.pdf in
sample order. Verify checksums and parse them without calling the model.

```sh
.venv/bin/python -m validation.run_pilot /path/to/pdfs
```

To run live extraction, set DEEPSEEK_API_KEY locally in the ignored .env
file and specify a new output directory. This sends paper text to the
configured model and may incur charges.

```sh
.venv/bin/python -m validation.run_pilot /path/to/pdfs --extract-to output/pilot-01
```

This procedure bypasses discovery and relevance screening. It uses the PDF
parser for all eight papers and the production extraction character cap.
Check the printed lengths for truncation. Results include the raw CSV,
per-paper JSON with accepted and rejected entities, and, when measurements
survive, the sorted CSV and field provenance. The reference values are never
sent to the model. Keep P08 separate and evaluate pre-merge predictions using
the frozen eligibility, object scope and rounding rules above. Score missing
objects as misses wherever the reference contains reported measurements.

## Running a fresh extraction

From the repository root, place the eight registered PDFs in a separate
directory as versioned arXiv IDs followed by .pdf, or as 1.pdf to 8.pdf in
sample order. Verify checksums and parse them without calling the model.

```sh
.venv/bin/python -m validation.run_pilot /path/to/pdfs
```

To run live extraction, set DEEPSEEK_API_KEY locally in the ignored .env
file and specify a new output directory. This sends paper text to the
configured model and may incur charges.

```sh
.venv/bin/python -m validation.run_pilot /path/to/pdfs --extract-to output/pilot-01
```

This procedure bypasses discovery and relevance screening. It uses the PDF
parser for all eight papers and the production extraction character cap.
Check the printed lengths for truncation. Results include the raw CSV,
per-paper JSON with accepted and rejected entities, and, when measurements
survive, the sorted CSV and field provenance. The reference values are never
sent to the model. Keep P08 separate and evaluate pre-merge predictions using
the frozen eligibility, object scope and rounding rules above. Score missing
objects as misses wherever the reference contains reported measurements.

## Scoring and offline replay

```sh
.venv/bin/python -m validation.score_pilot output/pilot-01
.venv/bin/python -m validation.replay_pilot /path/to/pdfs output/pilot-01 output/replay-01 --legacy
.venv/bin/python -m validation.score_pilot output/replay-01
```

The scorer verifies the reference hash, restricts comparisons to the registered
objects and separates P08. Inspect object-links.csv for unmatched names and
the field files for method and unit compatibility. The P02 alias "candidate UDG"
is specific to this paper and requires the tail-tip aperture context.
Each reference can match at most once. Surplus numeric predictions count as
extras. A wrong value contributes one false positive and one false negative.
Blank precision or recall means the denominator is zero. The proposed counts
include rejected rows recovered from the rejection store, which collapses
identical rejections. The accepted counts include only rows passed downstream.

Replay checks the parsed text hash and reruns validation on archived responses
without making model calls. Original output order cannot be inferred from
rejection IDs, so replay evaluates pre-merge fields only. Report changed rules
as exploratory when they were developed after viewing results.


### Comparing parsers

Use a new directory per run. The default parser now combines Poppler
reading order and table rows. For a replay of the first pilot using its
original pdfplumber parser, pass `--legacy` to `validation.replay_pilot`.
Replays verify the complete parsed input hash and character cap before
applying current validation to accepted and rejected proposals. They do not
reorder candidates to infer merge winners. Score the original and replay
directories individually. Keep post-run adjustments separate from live results.

## Independent evaluation

See the [20-paper study](independent/README.md), [results](independent/results.md) and [review decisions](independent/adjudication.csv).

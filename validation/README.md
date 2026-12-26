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

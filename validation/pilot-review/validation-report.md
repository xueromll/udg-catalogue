# Eight-paper UDG validation review

**The largest concern is source attribution.** Of 26 central values recorded in the seven pilot papers, 25 agree numerically with the published merged CSV within the specified rounding intervals. The remaining value also appears in the literature under different assumptions. This comparison cannot tell us how often extraction succeeds. It excludes absent measurements and compares against a mixture of sources.

## What was checked

I verified all eight version identifiers on the PDFs and annotated 21 paper–object slots, six fields each. I used the versioned PDFs as the review boundary. I checked the 108 pilot entries separately from 18 diagnostic entries. The review reflects one AI reader, with no independent second review. The earlier conversation had already exposed some names and results, particularly P08. I froze the numeric annotations before running this comparison. The manifest documents later context clarifications and the two file hashes.

| Pilot field | Reported | Absent | Limit | Ambiguous | Unresolved | Within rounding / reported |
|---|---:|---:|---:|---:|---:|---:|
| RA | 4 | 10 | 0 | 0 | 4 | 4/4 |
| Dec | 4 | 10 | 0 | 0 | 4 | 4/4 |
| Distance | 13 | 0 | 0 | 5 | 0 | 12/13 |
| Effective radius | 2 | 3 | 12 | 1 | 0 | 2/2 |
| Stellar mass | 3 | 13 | 0 | 2 | 0 | 3/3 |
| Dark matter fraction | 0 | 17 | 0 | 1 | 0 | No central values |
| Total | 26 | 53 | 12 | 9 | 8 | 25/26 |

These are field labels before the eligibility filter. The six P05 DF4 entries have uncertain eligibility. No reported central value is in that group. Half a unit of the last published digit defines the rounding allowance, with both endpoints converted to the output unit. Measurement uncertainty was kept separately. The 26 checks include common distance assumptions and repeated study contexts. They are not statistically independent.

**Extraction precision and recall are unavailable for every field.** Only the published merged CSV and a historical archive without paper IDs were present. The original per-paper prediction file and field provenance are missing. A blank field in one paper can have a valid value from another. Of the pilot fields, 35 have a merged number despite an absent or limit-only reference in that paper and multiple possible sources. Counting them as extractions from that paper would be misleading. No live extraction was run. The original precision, recall and merge decisions require the corresponding run's raw predictions. A new run would evaluate a different prompt.

## Review priorities

1. **AGC 114905, P03.** [Table 1](https://arxiv.org/pdf/1909.01363v2#page=3) adopts 76 ± 5 Mpc. The comparison interval is 75.5–76.5 Mpc. The nine-source row contains 68 Mpc. [Lelli, abstract](https://arxiv.org/pdf/2408.05269v1#page=1) reports a MOND rotation-curve fit of 68 ± 13 Mpc, while [another cited analysis](https://arxiv.org/pdf/2404.06537v2) uses 78.7 ± 1.5 Mpc. Keep the fit separate from an adopted distance. This evidence does not prove which paper supplied the CSV entry.
2. **DF2 and DF4, P05–P06.** [P06 Table 1](https://arxiv.org/pdf/2606.05144v2#page=5) lists DF2 at 17.7 ± 1.4 (HST SBF), 21.7 ± 1.2 (HST TRGB), and 17.6 ± 0.6 Mpc (JWST TRGB). DF4 has 18.8 ± 1.7 and 20.0 ± 1.6 Mpc. The merged numbers match the HST TRGB values. The authors favour approximately 18 Mpc for DF2. [P05](https://arxiv.org/pdf/2402.04304v2#page=14) discusses conflicting group assignments. Both paper IDs appear on both rows, which cite 42 and 21 papers respectively. All four P06 coordinates agree. The CSV cannot verify the source selected for any field or whether competing values were retained. Neither paper supports turning qualitative dark matter deficiency into a measured zero. Review DF4's explicit UDG classification in P05.
3. **P08, diagnostic only.** [Figure 4 and Tables 1–2](https://arxiv.org/pdf/2111.01140v2#page=5) describe additional post-starburst objects in an evolutionary study. GMP 2552 and GMP 2662 do not meet the paper's present surface-brightness cut and are out of scope here. GMP 2673 clears the numeric cut, but its explicit current designation is unclear. Keep it pending. The sole citation on the GMP 2662 row makes eligibility especially important. The earlier mass and radius disagreements for the other two objects cannot establish an extraction error. P08's 99 Mpc is cluster context. None of these 18 entries contributes to pilot scores.
4. **P07.** [Table 1](https://arxiv.org/pdf/2102.04564v1#page=2) gives J2000 positions, including a negative-zero degree component for SdI–2. All ten tabulated target values match after conversion. The [H I analysis](https://arxiv.org/pdf/2102.04564v1#page=5) gives baryon fractions. SdI–2's catalogue value 0.86 equals one minus 0.14. Such a calculation must be marked as derived if that is its source. UDG–B1 changes with inclination. No directly reported central dark fraction was scored.
5. **P04.** [Figure 4](https://arxiv.org/pdf/2405.13502v1#page=6) names the first four candidates. The PDF appendix gives only a sample of rows. All eight coordinate entries remain unresolved. The 72 Mpc distance is common to Perseus and the radius cutoff is a bound. Consult the matching supplementary catalogue before supplying coordinates.
6. **P01 and P02.** [P01 Table 5](https://arxiv.org/pdf/2504.02071v1#page=10) gives 3.90 kpc in g and 4.12 in r. The CSV matches g, but the protocol specified no band. [P02, pp. 4–5](https://arxiv.org/pdf/2410.18811v1#page=5) distinguishes the full aperture from a clump. The merged stellar mass matches 10^8.82 solar masses for the aperture. Confirm whether host distance 131.8 Mpc applies to the candidate.

## Files

- [Field annotations and rounding intervals](reference.csv)
- [Rows needing a decision](review-queue.csv)
- [Comparison against the merged catalogue](merged-check.csv)
- [Counts and unavailable metrics](counts.csv)
- [Versioned papers and scope](papers.csv)
- [Review hashes](review-manifest.json)

Keep the two analyses separate. For a future scored rerun, preserve each raw field prediction and context before deduplication, including missing and rejected records. Independently resolve eligibility and the review queue first. Compare the same paper, object, field and method. Report false positives and false negatives for wrong values, and separately check the chosen claim and alternatives after merging.

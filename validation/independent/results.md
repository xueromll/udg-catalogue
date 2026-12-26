# Independent UDG extraction audit

**15 of 27 reviewed central values survived the pipeline.** The model proposed all 27. The eligibility filter rejected the other 12 across two papers. This points to group membership verification as the first problem to address.

## Frozen evaluation

Twenty versioned papers outside the 462-paper manifest ran once through commit 8366997 with DeepSeek V4 Flash and Poppler 26.12.0. All PDF and parsed-text hashes were verified. Labels came from one assistant review before seeing predictions. Four papers supplied seven targets and 42 field checks, including 15 blanks. Sixteen other papers were screened diagnostically. The sample was purposive, and some galaxies recur in the earlier pilot.

| Field | Accepted correct | Extra | Missed | Recall |
|---|---:|---:|---:|---:|
| Right ascension | 3 | 0 | 2 | 60% |
| Declination | 3 | 0 | 2 | 60% |
| Distance | 3 | 0 | 4 | 42.9% |
| Effective radius | 3 | 0 | 2 | 60% |
| Stellar mass | 3 | 0 | 2 | 60% |
| Dark matter fraction | 0 | 0 | 0 | Undefined |
| **All** | **15** | **0** | **12** | **55.6%** |

Observed precision was 15/15, based on just two papers. Resampling four papers gives a 95% recall percentile range of 0–100%. All defined precision draws equal 100% because there are no observed errors to resample. Neither result establishes population precision. The earlier 21/26 pilot used a different, previously inspected sample. The difference cannot establish a change in pipeline quality.

* [H04](https://arxiv.org/pdf/2611.35656v1) yielded 10/10 and [H09](https://arxiv.org/pdf/2611.01653v1) 5/5. H09 explicitly calls Coma-B122 a UDG despite a conventional brightness caveat.
* [H05](https://arxiv.org/pdf/2611.27441v1#page=8) yielded 0/10. All 24 candidate rows went to eligibility review. Only the first two had numeric references. The caption identifies candidates, while the group rule requires specific sample wording.
* [H06](https://arxiv.org/pdf/2611.14635v2#page=5) yielded 0/2. All 12 FRIDA rows went to review. The project name introduces the group. The filter expects a sentence beginning with “our sample” for this route. Both reviewed distances were correct before filtering. Neither paper hit the character limit.
* All numeric targets came from the direct stratum. Only H11, a diagnostic paper, exceeded the 120,000-character limit. There is no controlled comparison by truncation or by discovery stratum. Fourteen diagnostic papers had no accepted objects. Eight accepted values from two remaining papers were reviewed separately.

## What the numerical score misses

Across all 23 accepted values, 21 had a verified literal source span. H04’s AGC 748816 stellar mass and H13’s 21.7 Mpc distance for DF2 matched tabulated or printed values but lacked located model quotes. Correction after visual inspection of the rotated Table 1 on PDF page 5 of H04: the three previously questioned uncertainties are present on continuation lines. AGC 748816 has 87.2 ± 2.2 Mpc and log stellar mass 7.59 ± 0.03 dex. AGC 110319 has 69.9 ± 2.3 Mpc and log stellar mass 8.50 ± 0.04 dex. The frozen error column omitted these uncertainties. See the separate source check in h04-errors.csv. Central-value scores are unchanged. Quoting a figure correctly cannot establish that a paper measured it independently.

[H12](https://arxiv.org/pdf/2610.39431v1#page=2) repeats AGC 114905’s distance. The reviewed pilot and FRIDA values are 76 ± 5 and 75.7 ± 5.2 Mpc. A 0.3 Mpc difference does not justify treating these as independent observations. Check the shared input catalogues before combining them.

**Hold the isolated DF2 and DF4 defaults.** [H13](https://arxiv.org/pdf/2610.07467v1) discusses a suggested 13 Mpc distance alongside other estimates. The merge selected 13 for both. DF2 retains alternatives of 21.7, 16.2 and 19.1 Mpc. DF4 retains 20.0 Mpc. The review queue flags both defaults. Keep the 16.2 Mpc statistical and systematic errors separate. The paper's main target has a dark matter fraction that must not be assigned to DF7. The public catalogue was left untouched.

## Descriptive analysis of the historical release

The archived CSV matches its manifest after restoring Windows line endings. Of 1,031 rows only 20 have all six fields. Just 27 have dark matter fractions. Restricting analysis to complete rows would strongly favour objects linked to several sources.

Among 374 rows with both stellar mass and radius, Spearman’s ρ is 0.684. The 245 single-source pairs give 0.786 and 129 multi-source pairs give 0.432. Omitting all rows linked to each of 239 sources in turn gives 0.609 to 0.702. The association survives this check, but sample composition matters. The catalogue lacks verified environment labels for this comparison. Source count is not an environment proxy.

Among 273 rows with distance, radius and mass, a hypothetical 10% distance reduction moves 31 below a 1.5 kpc radius threshold. A 10% increase moves eight above or onto the threshold. This fixed-flux, fixed-angle exercise illustrates sensitivity. It does not estimate actual distance errors or reclassify galaxies.

## Next experiment

Keep these results fixed. Test evidence from explicit candidate captions and named survey classifications against mixed samples, negated classifications and ambiguous rows. Assess any changes on another independently labelled set with more positive papers and direct dark matter fractions. Obtain a second review of object identity, central values, error bars and source lineage before scientific release.

# Overnight research log — 26 December

## Baseline uncertainty

The frozen run recovered 15 of 27 values. The four papers contributed 10/10, 0/10, 0/2 and 5/5. Under a beta-binomial model, the estimated mean recall for comparable papers is 53.0% with a 95% credible interval of 17.6–86.2%. This describes the original frozen pipeline. The sample was purposive. No performance guarantee follows for the wider literature or the revised code.

Each paper has a latent recall drawn from Beta(κμ, κ(1−μ)). Within a paper the number recovered is binomial given that recall. The baseline uses μ uniform and κ = 1, giving within-paper correlation 0.5. This is a sensitivity assumption, not an estimate. Field-specific differences and repeated galaxies across papers remain unmodelled. With κ = 0.1 or 10, posterior means are 50.4% and 56.8%. With an optimistic Beta(4,1) prior and κ = 1, the mean rises to 67.7%. Omitting each paper in turn gives means from 35.5% to 70.3%.

The marginal likelihood expands into a finite beta mixture via rising factorials. Its exact mean and quantiles provide an independent check on random-walk Metropolis sampling on the logit scale. Each scenario uses four chains with 2,000 warmup steps and 12,000 retained draws per chain. Across six scenarios classical split R-hat is below 1.001 and batch-means effective sample size exceeds 9,500. Baseline MCMC mean 0.53019 vs exact 0.53029. This checks computation only. All-success resampling cannot establish precision.

## Offline development replay

Changing eligibility alone restored 24 KiDS rows. Fixing centered captions then restored 12 FRIDA objects. The registered numeric score changed from 15/27 to 27/27 with no scored extras. The previous pilot remains 21/26. The same responses were reused and both studies have informed development. Do not present the revised score as blind performance. Signed identifiers, counts, classification wording and row prefixes must all match. The two new wording patterns are narrow. A matching count does not establish survey identity on its own, so group-based winners require review.

A separate post-hoc column check on KiDS Table 1 and FRIDA Table 2 matched 120 and 12 central values respectively. Log masses use transformed rounding intervals. All 132 have located evidence. The layout parser and audit share Poppler, so this does not independently validate OCR. Poppler reported syntax warnings on the KiDS PDF. The original eight-paper experiment and frozen results remain unchanged.

## Release safeguards

New catalogue builds write screened_measurements.csv alongside the existing outputs. Held values are blank there. The ordinary sorted catalogue remains backwards compatible and may still contain disputed defaults. Read the decision and reasons, then inspect measurement_provenance.jsonl for alternatives. The screen holds disagreements, unknown or assumed origins, missing sources, unlocated values, group claims and uncertainty strings that cannot be aligned to their central value. Provisional values still require lineage and unit checks. The original holdout screen withholds both debated 13 Mpc defaults.

## Reproduce from the repository root

Use the project environment with NumPy and SciPy. The Bayesian command uses the saved frozen paper counts. The replay uses the local original holdout responses and versioned PDFs. Supply new output paths.

```sh
python -m validation.independent.bayesian output/posterior
python -m validation.independent.replay_survey papers output/holdout-01 output/new-survey
python -m validation.independent.evaluate output/new-survey output/new-evaluation
python -m validation.independent.audit_tables papers output/new-survey output/table-check.csv
python -m pytest -q --cov
```

## 21:41 CET — Can the baseline model reproduce whole-paper failures?

Every scoring paper had either all its values recovered or all missed. For a replicate with the same four paper sizes, I computed the probability of that pattern with at least one paper of each kind. This check was chosen after observing the pattern. It is exploratory.

| Within-paper correlation | Replicate probability | Leave-one-paper-out log score |
|---|---:|---:|
| 0.091 | 0.019% | −17.64 |
| 0.500 (baseline) | 4.66% | −7.60 |
| 0.909 | 51.59% | −4.17 |

The three cases use a uniform prior on mean recall. Larger log scores indicate better prediction of held-out counts. Stronger clustering fits these four outcomes better. The baseline posterior mean alone hides the risk of missing a whole table. This could reflect deterministic filtering of entire surveys. Four purposively selected papers are insufficient to estimate a universal correlation. Prioritize distinct papers and formats over more rows in the same tables.

I integrated over mean recall by 64-node Gauss–Jacobi quadrature and checked the result using the existing four MCMC chains for each of six scenarios. All six discrepancies were within five batch standard errors. The baseline MCMC estimate was 4.65%. All four targeted Bayesian and predictive tests passed. No changes to the release or frozen benchmark.

Reproduce after the Bayesian command with `python -m validation.independent.predictive output/posterior/chains.npz output/predictive`. The summary includes prior and posterior probabilities. The held-out file uses zero-based scenario order matching the sensitivity table.

## 22:11 CET — Estimating paper dependence jointly with recall

The previous model fixed the within-paper correlation. This analysis estimates it jointly with the average recall of comparable papers, using only the original four scoring papers. Uniform priors on both parameters give a posterior mean recall of 50.8% (95% credible interval 15.2–85.5%) and mean within-paper correlation of 0.846 (0.513–0.996).

For a hypothetical similar paper with five reported measurements, the model gives a 42.4% chance of missing all five and 43.9% of recovering all five. Across four priors on correlation, the all-missed probability spans 29.3–44.8%. This is a sensitivity exercise on the frozen pipeline. The purposive sample and observed all-or-nothing pattern make extrapolation to the revised parser especially uncertain. Next validation should sample more independent papers, including mixed-success cases, and report whole-paper misses.

Each prior uses four chains with 3,000 warmup iterations and 16,000 retained draws per chain. Split R-hat was below 1.002 throughout. All marginal means agreed with independent quadrature within five Monte Carlo standard errors. Six targeted tests passed. Reproduce with `python -m validation.independent.dependence output/dependence.csv` using a new output filename.

## Distance and missing stellar masses — 26 December, 22:13 CET

The archive contains 765 rows with a radius. Stellar mass is available for 67/155 (43%) of the smallest-radius group and 96/150 (64%) of the largest. The 374 measured pairs give a Spearman correlation of 0.684. Mass coverage varies with radius, so generalising from these pairs is risky.

**Missing mass experiment.** I held all 374 observed pairs fixed. For the remaining 391 radii I assigned evenly spaced empirical quantiles of observed masses, varying the ordering using normal rank scores plus random noise. For each of 21 settings I ran 1,000 assignments with common random numbers. With random ordering the median combined correlation was 0.345 (middle 95% of assignments 0.301–0.396). It crossed zero between missing-subset rank correlations of −0.787 and −0.684. The extreme orderings yield −0.136 and 0.829. These limits apply only to this fixed donor distribution. The experiment cannot identify the actual missing values or account for 266 rows without radius.

**Paper dependence.** On 245 measured pairs linked to one source each, I compared Bayesian bootstrap weights drawn independently for each row with a shared exponential weight per source paper. Weighted ranks preserve ties. Across 4,000 draws, the middle 95% interval widened from 0.736–0.824 to 0.679–0.830 when grouping by the 38 papers. The sign persisted. This is conditional on this subset and its selection.

**Distance sensitivity.** For the 273 complete triples, the original correlation was 0.616. At fixed angular size, flux and mass-to-light ratio, I multiplied radius by a distance factor and mass by its square. Independent lognormal factors with log standard deviation 0.10 gave 0.608–0.645 across the central 95% of simulations. Sharing factors across identical reported distances gave 0.598–0.654. Exact distance matches are a proxy and can arise through rounding. Shared scaling can inflate the correlation even without new physics. These simulations do not calibrate actual distance errors.

Run from the repository root in the project environment, choosing a fresh folder. Both commands are offline and keep the release unchanged.

```sh
python -m validation.independent.robustness output/robustness
python -m validation.independent.tipping output/robustness/tipping.csv
```

## 22:30 CET — Dashboard, source inspection and map fixes

Measurement review now ships inside the Streamlit table view. There are 32 matched archive comparisons including 25 within rounding, six ambiguous and one different. For AGC 114905 the archive lists 68 Mpc, consistent numerically with the 68 ± 13 Mpc MOND fit in arXiv 2408.05269v1. A 76 Mpc flow distance and a 78.7 Mpc luminosity distance have different assumptions. The ledger covers all nine archived sources and 13 verified page anchors. Do not average them or infer which paper supplied the original export.

The standalone map now distinguishes 499 missing fractions from 26 measurements, including three zeros. Linear mode preserves radii without clipping. The standalone review report presents five conflicting measurement groups from the two saved runs. The archive is unchanged.

**Correction to H04.** Visual inspection of the rotated Table 1 on p. 5 of arXiv 2611.35656v1 confirmed all three previously questioned uncertainties. See h04-errors.csv for the four paired values including the 0.03 dex error of AGC 748816. The check validates the original PDF hash, table column positions and continuation row. The historical frozen labels and numerical scores remain intact. Automated screening still holds wrapped errors for inspection. Correcting ± spacing recovered four coordinate cells, so nine of 19 holdout fields are provisional and ten are held.

## 22:32 CET — Independent unit checks for screened exports

The screen now recomputes known linear scales, percentage fractions, explicitly base-ten stellar masses and sexagesimal sky coordinates, preserving negative zero declinations. Unsupported or inconsistent conversions are held. In the holdout, the DF7 log mass has an unspecified logarithm base in model metadata. Although the model's conversion is plausible, its automated check is unresolved. This leaves eight of 19 holdout fields provisional and eleven held, superseding the nine-field figure above. In the pilot 12 of 18 remain provisional. No published numbers or frozen scores changed.

## 22:36 CET — Mixed-table safeguards

Counted samples now require every data row to match the same identifier format. An extra comparison source, an unrecognised row, or a contaminant label anywhere in the table sends the claim to review. Nine new adversarial and positive tests cover this path. All 43 layout and survey tests passed. Replaying all 20 saved responses retained 27/27 registered matches and the 132-value table comparison remained byte-identical. Poppler still reports the documented KiDS syntax warnings. These remain development checks on previously seen papers.

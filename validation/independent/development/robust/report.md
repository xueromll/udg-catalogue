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

# Independent UDG challenge and catalogue audit

The protocol, source list, screening decisions, reference values and extraction runner are pinned in frozen.sha256. The data release is unchanged. Read the results alongside the paper-level counts. A paper can discuss real objects in a simulation study. Diagnostic does not mean ineligible.

## Sampling and review

The historical frame is the 462 IDs in data/run_manifest.json. Exclude version-independent ID matches to the release, pilot and cached candidates. The arXiv API searches used descending submitted date and the following terms.

* Direct, 600 maximum, cat:astro-ph* AND any of "ultra-diffuse", "UDGs", "ultra diffuse", "NGC1052-DF2", "Dragonfly 44".
* Related, 700 maximum, cat:astro-ph* AND any of "NGC 1052", "low surface brightness galaxies", "dark matter deficient", "diffuse dwarf", "DF44", "AGC 114905", "SMUDGes", "UDG". Keep title or abstract matches for DF2 or DF4 with optional space or hyphen, diffuse dwarf, dark matter deficient, AGC 114905, ultra diffuse, SMUDGes or UDG(s). Exclude direct hits.

The frozen list defines the sample even if a future query changes. Exclusions after the topic search were 2609.30361, 2611.11094 and 2603.29210. No prior catalogue outcomes were used for sampling. Screening and measurement labels are one assistant review, unblinded to article content and blinded to the new model responses. They require second review. An empty error means none recorded. Error values retain the printed unit, including dex. Rounding bounds for scoring use half the last printed digit, transformed at both endpoints. Printed errors never widen them.

## Reproduce locally

Run from the repository root with the project environment active and Poppler on PATH. Save the exact PDFs linked in papers.csv under their arXiv IDs, including versions, in a folder called papers. Record the output of pdftotext -v. The frozen extraction code is commit 8366997. The research scripts are additional files. To repeat with that commit, copy this directory into its validation folder.

```sh
(cd validation/independent && sha256sum -c frozen.sha256)
python -m validation.independent.extract papers
python -m validation.independent.research output/new-analysis
python -m validation.independent.plot output/mass-size.png
```

The first Python command verifies PDF hashes, historical disjointness and parsing offline. Live extraction uses the configured API and consumes credits. Run it only for a fresh experiment, with a previously absent output directory.

```sh
python -m validation.independent.extract papers --extract-to output/new-holdout
```

For a saved run substitute its directory below. Scoring, verification and evidence reconciliation are offline. They expect complete inputs. Raw model responses, paper text, credentials and PDFs do not belong in Git.

```sh
python -m validation.independent.evaluate output/new-holdout output/new-scores
python -m validation.independent.verify papers output/new-holdout output/new-evidence
python -m validation.independent.claims output/new-holdout/data/measurement_provenance.jsonl output/new-claims
python -m pytest -q --cov
```

The evaluator checks the frozen files, paper IDs, prompt and model. Verification additionally recomputes parsed text hashes and checks every located accepted claim against the cited string and offsets. Counts refer to linked objects. Unlinked predictions remain visible in links.csv. The proposals table includes both accepted and rejected entities and is only a diagnostic. Its numbers must not replace accepted performance.

## Interpretation

Cluster bootstrap draws resample the four scoring papers with replacement 5,000 times using seed 8366997. Discard draws with undefined denominator for the particular metric and omit intervals with fewer than two contributing papers. These are descriptive stability checks. All-success resampling cannot give a meaningful lower precision bound. Results are conditional on the targets, one prompt/model run and one review. No comparison with a different sample isolates a causal change.

The reviewed ledger preserves original errors, assumptions and selection thresholds separately from central values. The sidecar audit preserves raw uncertainty strings and computes numeric offsets only for unique literal expressions with matching central values and simple unit conversions. An error marked for review is not zero. Compare band, aperture, adopted distance, method and source lineage before combining any reported quantities. Preserve disagreement and catalogue winner separately. Same-name pairs are candidates for manual comparison. No automatic alias resolution or averaging is performed.

The released catalogue has row-level paper lists. Omitting a source drops every linked row, even those containing other papers. This tests sensitivity to rows associated with that paper. Rebuilding a catalogue without a source would require original per-paper measurements. Repeated distances can reflect rounding or shared assumptions. The hypothetical distance experiment holds angular size, flux and mass-to-light ratio fixed and uses the nearby-galaxy approximation. A radius threshold by itself does not define a UDG.

Run `python -m validation.independent.triage output/new-claims/measurements.csv output/new-claims/queue.csv` to flag the current winners. This is a separate review queue. It does not block the production exporter. "Check lineage" still requires source verification. Review adjudication.csv for issues discovered by reading the papers. See results.md for outcomes, and results/ for the saved numeric tables.

[Development replay, release screening and Bayesian analysis](overnight.md) · [Development results](development/)

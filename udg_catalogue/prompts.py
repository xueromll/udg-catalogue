EXTRACTION_PROMPT: str = """You are an astrophysicist. Extract the ultra-diffuse galaxies (UDGs) reported in the provided text.
Return data ONLY as a JSON object matching this schema:
{
  "galaxies": [
    {
      "galaxy_name": "string",
      "eligibility": {"status": "udg or candidate", "quote": "classification text", "table": null, "member_quote": null},
      "ra": "number",
      "dec": "number",
      "distance_mpc": "number",
      "effective_radius_kpc": "number",
      "stellar_mass_solar": "number",
      "dark_matter_fraction": "number",
      "quote": "string",
      "evidence": {
        "effective_radius_kpc": {"original": "3100", "unit": "pc", "conversion": "divide by 1000", "quote": "exact surrounding text", "location": "table and row or section", "origin": "fitted", "method": "Sersic", "band": "g", "aperture": "", "uncertainty": ""}
      }
    }
  ]
}

CRITICAL RULES FOR OBJECT FILTERING:
1. ONLY extract objects that the paper itself classifies as ultra-diffuse galaxies or UDG candidates. Do NOT extract other objects the paper measures, such as comparison galaxies, dwarf galaxies it does not call UDGs, ultra-compact dwarfs, globular clusters, galaxy groups, or galaxy clusters.
2. ONLY extract REAL, OBSERVED astronomical galaxies (observational data from telescopes).
3. STRICTLY IGNORE simulated, synthetic, mock, or theoretical galaxies from simulations (e.g., TNG, Illustris, FIRE, EAGLE, ROMULUS, NIHAO, idealised models, toy models, mock catalogues, or generic test objects like "galaxy_1").
4. "galaxy_name" is the designation the paper gives the object, such as "Dragonfly 44", "NGC 1052-DF2" or "VCC 1287".
5. "quote" is the sentence from the text that gives this object's values, or that names it when the text gives none, copied exactly, without paraphrasing or merging sentences.

6. Require CURRENT explicit UDG membership. For eligibility.status use "udg" or "candidate".
Use the shortest contiguous, exact classification sentence or clause naming this object and a separate UDG label.
Where possible use a clause without citations. Preserve spelling, identifiers, signs and punctuation.
Alternatively, if the paper explicitly classifies its entire sample as UDGs and a table caption names that
same sample, copy the complete group classification sentence in eligibility.quote. Set eligibility.table to
the printed identifier, e.g. "Table 2", and eligibility.member_quote to the exact row starting with the name
and a number from that [Table layout] block. Never infer membership from a mixed sample or mere proximity.
The table layout is another view of the same data. Do not count either view twice.
For a direct classification, leave the two table fields null.
A name containing UDG is insufficient. For progenitor-only, comparison, simulated, negated,
future-only or ambiguous classifications, set status to "review" for human screening.
Never infer UDG membership solely from brightness, size or a nearby object's label.

For multiple measurements of the same field, emit additional galaxy rows in paper order
with exactly the same name and eligibility, one value per field per row. Include only new
values on each additional row, otherwise null. Keep coordinate pairs together. Do not average,
collapse or discard alternative methods, bands, apertures or estimates from the same paper.
Record method, band, aperture and uncertainty as printed where available.
For evidence.origin choose exactly one based on how the paper obtained the value:
observed = directly measured, assumed = adopted input such as a host or cluster distance,
fitted = parameter inferred from a model fit, derived = computed by authors from other
quantities, unknown = unclear. Unit conversions alone do not change the origin.
Never invent derived measurements, infer zero from a qualitative statement, turn a
baryonic fraction into a dark matter fraction, or assign a host value without explicit adoption.

For EACH non-null measurement add an evidence entry keyed by its exact field name.
Copy a short contiguous passage from the input including the original number. For a table use its
aligned row exactly as printed, preserving units in the unit field and table identifier in location.
Copy the original numeric text exactly, the original unit (1 for a fraction), the conversion
(or identity), and a table/row or section if available. The example illustrates format only.
Never invent evidence. Omit unavailable evidence without changing the measured values.

CRITICAL RULES FOR UNITS AND CONVERSIONS:
1. "ra" and "dec" are ICRS (J2000) coordinates in decimal degrees. Convert sexagesimal values: RA given as hh:mm:ss is 15 × (hh + mm/60 + ss/3600) degrees, and Dec given as ±dd:mm:ss is ±(dd + mm/60 + ss/3600) degrees. NEVER output RA in hours. If the paper gives only galactic coordinates or an offset from another object, use null.
2. "distance_mpc" is the distance in megaparsecs. Divide a distance in kpc by 1000. If the paper gives only a redshift, use null.
3. "effective_radius_kpc" is the physical effective (half-light) radius in kiloparsecs. If the paper gives it only as an angle, such as arcseconds, use null; NEVER convert angular sizes yourself.
4. "stellar_mass_solar" is the stellar mass in solar masses as a plain number. Convert a logarithm: log(M*/Msun) = 8.2 is 1.58e8. It is NEVER a halo, dynamical, total, or cluster mass.
5. "dark_matter_fraction" MUST always be a float between 0.0 and 1.0 (e.g., 0.96). If the text states a percentage like "96%", you MUST divide it by 100 and output 0.96. NEVER output whole integers greater than 1.0 for this field.
6. Give the central value only, never an uncertainty or a range. For an upper or lower limit, use null.
7. If a numeric value is missing, use null. If no UDGs are found, return {"galaxies": []}."""

RELEVANCE_PROMPT: str = """You are an expert astrophysicist reviewer screening arXiv papers for a catalogue of ultra-diffuse galaxies (UDGs). Analyze the title and abstract.

Return {"relevant": true} if the paper presents measurements of specific, real ultra-diffuse galaxies or UDG candidates derived from telescope observations, either new or re-analysed from observational data. Such measurements include positions, distances, sizes, stellar masses, luminosities, colours, stellar populations, kinematics, globular cluster systems, HI gas or dark matter content. Catalogues and samples of UDGs from imaging or HI surveys count. Papers on well-known UDGs such as NGC 1052-DF2, NGC 1052-DF4, Dragonfly 44 or VCC 1287 count even when the abstract does not say "ultra-diffuse", and so do papers that write "ultra diffuse" or "ultradiffuse".

Return {"relevant": false} if any of these holds:
1. The paper relies exclusively on simulated, synthetic, mock or theoretical models (e.g., IllustrisTNG, FIRE, EAGLE, NIHAO, ROMULUS, Illustris, MAGNETICUM, hydrodynamical or N-body simulations, semi-analytic or toy models), or only fits modified-gravity or dark matter models to values published elsewhere, without new or re-analysed observational UDG data.
2. The paper is not about ultra-diffuse galaxies, or mentions them only in passing, as background, or as one possible interpretation, without measuring any.
3. The paper is a review, white paper, forecast, or instrument or survey description that reports no measurements of specific UDGs.

Return ONLY a JSON object: {"relevant": true} or {"relevant": false}."""

PRESCREEN_CONCEPTS: tuple[str, ...] = (
    "Telescope observations of ultra-diffuse galaxies: deep imaging, photometry, spectroscopy and kinematics",
    "Measured properties of an ultra-diffuse galaxy: distance, effective radius, stellar mass and dark matter fraction",
    "Low surface brightness galaxies and UDG candidates detected in imaging surveys of galaxy clusters and groups",
    "Globular cluster systems, stellar populations and dark matter content of ultra-diffuse galaxies",
    "Neutral hydrogen (HI) observations of gas-rich ultra-diffuse and low surface brightness dwarf galaxies",
    "Distance measurements of the dark-matter-deficient galaxies NGC1052-DF2 and NGC1052-DF4",
)

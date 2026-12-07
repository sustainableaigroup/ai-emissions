# Pending for the Next Version

Changes agreed for the next CAIEC version (likely CAIEC-0327). Nothing here is in the published text yet.
On release, move each item into `_changelog.qmd` with a change ID (see `VERSIONING.md`) and delete it here.

## Behind-the-Meter Gas (§6.4)

1. **Clarification: site-level evidence.** Point §6.4 to the evidence register in `data/btm/` as the record of
   documented exposure behind each provider at rung 4. No numerical effect.
2. **Clarification: contracted capacity.** State that exposure through a neocloud or colocation chain counts, for
   example Microsoft at Nebius's Vineland campus, operated by DataOne. No numerical effect.
3. **Clarification: application-stage plants.** State that an off-grid plant whose permit application is filed
   counts once the campus it would power is under construction (Google, Goodnight). Already within §6.4's
   trigger, which accepts air permits and filings; the text should say so. No numerical effect.
4. **Clarification: firming gas.** State that on-site gas covering a minority share of a campus's demand, beside
   renewables or a grid connection, counts as qualifying generation (Google and Intersect at Meitner, Texas,
   permitted May 2026). No numerical effect.
5. **Method: regional test.** With the localization layer, a region-specific grid factor applies unless qualifying
   generation is operating in the same grid zone with a confirmed link to that region's provider. Provider-level
   exposure keeps the committed threshold.

## Localization (Region-Specific Factors)

Decided 7 December 2026, to be written into §5 (PUE), §6 (grid) and the licensee specification:

- **PUE:** use the provider's reported facility or region figures; fall back to the provider or default value
  where that fallback is defensible. Design PUE targets are excluded.
- **Development energy:** stays on the provider default. Model development does not happen in the customer's
  region.
- **Market-based reporting:** use a market-based factor only where the provider can show that the specific
  facility serving the customer is covered by qualifying contractual instruments (GHG Protocol Scope 2 quality
  criteria). Otherwise the market-based figure equals the location-based one. The exact evidence standard is
  still to be written.
- **Routing:** conservative. Where calls may be served outside the stated region (cross-region or global
  endpoints), use the highest-emitting factor among the regions that may serve them, or the provider default if
  that is higher. Exact rule still to be written.

Still open: whether the regional table format (spec and empty schema) ships with the 1226 licence package or waits
for this version.

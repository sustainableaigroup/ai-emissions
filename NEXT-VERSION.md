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
- **Market-based reporting (changed 20 December 2026):** CLEER gives location-based figures only and does not
  calculate market-based emissions. Setting market-based equal to location-based understates it, because a
  residual-mix factor is usually higher (raised by Watershed). A customer with contractual instruments meeting the
  Scope 2 quality criteria for the facility serving them applies them in their own market-based calculation.
  Certificates cannot reduce the rung-4 factor, because behind-the-meter generation is the provider's on-site fuel
  combustion, not grid electricity. The licensee spec and regional table changed in CLEER 1226. CAIEC §6.2 and
  §10.1 still say the market-based figure equals the location-based one and should be brought in line.
- **Routing:** conservative. Where calls may be served outside the stated region (cross-region or global
  endpoints), use the highest-emitting factor among the regions that may serve them, or the provider default if
  that is higher. Exact rule still to be written.

**Regional grid table (decided 15 December 2026).** The table ships with the 1226 licence package as
`data/regional-grid.csv`, built by `scripts/regions.py` from `data/regions/` (method in `data/regions/README.md`).
For this version, write into §6.1 and §6.3:

- Rung 1 sources: eGRID2024 subregion with the §6.3 upstream method for US regions; Ember 2024 country lifecycle
  intensity elsewhere; the national grid loss rate on both.
- The region test above, applied per cloud region with Electricity Maps zones. On the register at 15 December 2026
  it keeps Azure eastus and eastus2 at rung 4 (Microsoft at Vineland, PJM).
- Usage with only a geography or global scope keeps the provider factor (rung 4). No averaging across regions.
- PUE at rung 1 where the provider reports it for the region or serving campus (AWS by region; Google by campus, highest
  facility). Azure's continent-wide figures count as fleet values and do not qualify. Decided 17 December 2026.
- Québec (Montréal): NIR 2024 generation by source times Ember's Canadian lifecycle intensity per source, since Ember
  has no provincial rows.
- Water in the same table follows CAIWC: AWS regional WUE converted from withdrawal at 75% (CAIWC §7), and CAIWC's
  regional generation water factors (§4.2) where the zone has one. CAIWC's next version should say so in §3.4 and §4.2.

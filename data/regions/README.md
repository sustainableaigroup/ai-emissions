# Regional Factors

Grid carbon intensity, PUE and water factors for the cloud regions that serve closed-model inference (Amazon Bedrock,
Azure OpenAI and Foundry, Google Vertex AI). They replace the provider factor for usage whose serving region is confirmed (§6.1,
rung 1). The table is generated: `scripts/regions.py` writes `../regional-grid.csv` from the files here, in the
columns of the licensee regional factor table (CLEER Implementation Specification §4.4). CLEER Manager ships it
unchanged as `regional_factors.csv` in every licence release.

The values change only when a source or a rule is revised, not every quarter. When they do, set `REVISED_IN` in
`scripts/regions.py` to the CAIEC version that carries the change; it fills `regional_CAIEC_version`.

```
python scripts/regions.py          # rebuild ../regional-grid.csv
python scripts/regions.py check    # fail if it is stale (CI)
```

| File | What it holds |
| --- | --- |
| `inference-scope.csv` | For each platform setup (Bedrock model ID or profile, Azure deployment type, Vertex endpoint, Claude `inference_geo`, OpenAI residency), where inference can run, the `inference_scope` and `data_center_region` a licensee records (CLEER Implementation Specification §2.1), how to confirm the region per request, and the provider page with a short quote and the date it was checked |
| `regions.csv` | One row per region: key, cloud, the provider that runs it, location, eGRID subregion (US), Electricity Maps zone, the provider PUE record it takes (`pue_ref`), and the provider page giving the location |
| `sources/egrid2024-srl24.csv` | Columns of eGRID2024 sheet SRL24 used here, copied unchanged |
| `sources/ember-2024.csv` | Ember Yearly Electricity Data, "Total generation" rows for 2024, copied unchanged |
| `sources/ember-2024-canada-by-fuel.csv` | Ember's 2024 rows for Canada by source, for the Québec factor |
| `sources/nir-quebec-2024.csv` | Québec electricity generation by source, 2024, from Canada's National Inventory Report, Annex 7, Table A7–6 |
| `sources/aws-pue-wue.csv` | AWS PUE and WUE by region, 2025 |
| `sources/google-pue.csv` | Google trailing-twelve-month PUE by facility at Q4 2025 |
| `sources/caiwc-zones.csv`, `sources/caiwc-parameters.csv` | CAIWC-1226 values used here, copied from ai-water at commit dff9c4f: regional generation water factors (`data/zones.csv`) and the on-site consumption share |

Region keys follow the licensee specification: the platform's own region code with the platform as a prefix
(`aws:us-east-1`, `azure:swedencentral`, `gcp:us-central1`).

## Method

**US regions.** The §6.3 method applied to the region's eGRID2024 subregion instead of the national row: the CO₂e total
output rate, plus upstream fuel supply. Fossil heat input per MWh of net generation is each fuel's CO₂ output rate
divided by its CO₂ input rate, times its resource-mix share; gas, coal and oil take 16.7, 6.0 and 12.0 kgCO₂e/GJ. The
script stops if the US national row no longer reproduces the published rung-3 components (341 and 69 gCO₂e/kWh).

**Other regions.** Ember's 2024 lifecycle emissions intensity of the country's total generation. Ember's lifecycle
factors include plant construction, which the US method does not; the difference is small next to the spread between
regions. Ember publishes no provincial data, so `gcp:northamerica-northeast1` (Montréal) takes Canada's national
factor, well above Québec's mostly hydro grid.

**Québec.** Ember publishes no provincial data, so `gcp:northamerica-northeast1` (Montréal) is built the same way Ember
builds a country factor: Québec's 2024 generation by source from Canada's National Inventory Report (Annex 7, Table
A7–6, 2024 preliminary), times Ember's 2024 Canadian lifecycle intensity for each source. Hydro takes Ember's hydro
value, other renewables (wind, solar, tidal) its wind value, and other combustion fuels its "other fossil" value, the
higher of the two options for that row. The result is 27.9 gCO₂e/kWh before losses, against Canada's 184.8.

**Grid losses.** Every factor is divided by (1 − `grid_gross_loss`), the national rate applied at every grid rung (§6.3).

**Behind-the-meter test.** `onsite_gas_documented` is TRUE when the region's cloud provider has a `confirmed` link to
a site in the same Electricity Maps zone with qualifying generation that is `operating` (the region test in
`../btm/README.md`). The provider's rung-4 gas factor then applies in place of the regional factor, which is still
shown in `grid_ci_lb_gco2e_per_kwh`.

**PUE (rung 1).** Measured 2025 PUE that the provider reports for the region or for the campus serving it (§5.4,
rung 1): AWS's per-region values, and Google's trailing-twelve-month PUE at Q4 2025 for the campus serving the region.
Where Google reports several facilities on one campus, the region takes the highest. Microsoft reports only
continent-wide figures since 2022, which count as fleet values (§5.4), so Azure regions keep the provider value.
Regions whose serving campus is not confirmed (Google Tokyo, London, Mumbai, Montréal) also keep it. The Green
Software Foundation's Cloud Region Metadata was used to find these figures; every value is taken from the provider's
own page.

**On-site water (CAIWC §3.4).** AWS reports WUE by region as water withdrawn per kWh of IT energy. It is converted to
consumption with CAIWC's 75% on-site consumption share (§7) and applied at rung 1. Google and Microsoft report no
regional WUE, so their regions keep the provider value.

**Generation water (CAIWC §4.2).** Where the region's Electricity Maps zone has a CAIWC regional factor, the row takes
its consumption-based value at rung 1. Rows with documented on-site gas keep the regional generation water factor,
which is the conservative case for water (CAIWC §4.5). Scarcity factors stay at the provider values.

`regional_CAIWC_version` is set on rows with a water value.

**Location-based only.** The table gives location-based grid factors and no market-based column. CLEER does not
calculate market-based emissions: a residual-mix factor is usually higher than the location-based one, so reporting
the location-based figure as market-based would understate it. A customer who holds contractual instruments meeting
the Scope 2 quality criteria for the facility serving them can apply them in their own market-based calculation.
Certificates cannot reduce the rung-4 factor, because behind-the-meter generation is on-site fuel combustion, not
grid electricity.

**On-site gas evidence.** A row flagged `onsite_gas_documented` names the qualifying site in its `source`, with the
register's evidence links for the generation and for the provider's link to the site (`data/btm/`). The test is at
grid-zone level: the provider does not say which of its regions the site serves.

**Data year.** 2024 for grid factors; 2025 for PUE and WUE, the latest provider disclosures; 2025 for CAIWC's
Electricity Maps factors.

## Sources

- eGRID2024, 2026 release by the Cornerstone Sustainability Data Initiative, `egrid2024_data_metric.xlsx`, sheet SRL24.
  Zenodo, doi:10.5281/zenodo.18968658.
- Ember, Yearly Electricity Data, `release_generation_yearly_global.csv` (file dated 1 December 2026).
- Environment and Climate Change Canada, National Inventory Report 1990–2024, Annex 7 (Electricity intensity tables),
  `EN_Annex7_Electricity_Intensity.xlsx`, Table A7–6.
- AWS, Amazon Sustainability, AWS Cloud (sustainability.aboutamazon.com/products-services/aws-cloud): PUE and WUE by
  AWS Region, 2025.
- Google, Data Centers, Power usage effectiveness (datacenters.google/efficiency): 2025 yearly report, Q4.
- CAIWC-1226 (ai-water), `data/zones.csv` and `data/parameters.csv`.
- Green Software Foundation, real-time-cloud, `Cloud_Region_Metadata.csv` (commit ac8dc55): used to locate the
  provider figures only.
- Region locations: AWS, Microsoft Azure and Google Cloud region pages, linked per row in `regions.csv`.

## Inference scope

`inference-scope.csv` is the sourced form of the table in §2.3 of the CLEER Implementation Specification. It decides
which usage can take a regional factor: only setups where the platform confirms the region (`inference_scope` =
`region`). The other rows keep the provider factor. Each rule keeps the provider's own wording in `source_quote`, so a
periodic check can flag when a page changes. `scripts/regions.py check` fails on an unknown scope or a rule without a
source and date.

## Adding a region

Add a row to `regions.csv` with its location and zone from the provider's own page, add the source rows it needs, and
run the script. A US region needs its eGRID subregion; another country needs its Ember row. Set `pue_ref` only where
the provider reports PUE for that region or for the campus confirmed to serve it.

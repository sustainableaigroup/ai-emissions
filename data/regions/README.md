# Regional Grid Factors

Grid carbon-intensity factors for the cloud regions that serve closed-model inference (Amazon Bedrock, Azure OpenAI
and Foundry, Google Vertex AI). They replace the provider factor for usage whose serving region is confirmed (§6.1,
rung 1). The table is generated: `scripts/regions.py` writes `../regional-grid.csv` from the files here, in the
columns of the licensee regional factor table (CLEER Implementation Specification §4.5). CLEER Manager ships it
unchanged as `regional_factors.csv` in every licence release.

The values change only when a source or a rule is revised, not every quarter. When they do, set `REVISED_IN` in
`scripts/regions.py` to the CAIEC version that carries the change; it fills `regional_CAIEC_version`.

```
python scripts/regions.py          # rebuild ../regional-grid.csv
python scripts/regions.py check    # fail if it is stale (CI)
```

| File | What it holds |
| --- | --- |
| `regions.csv` | One row per region: key, cloud, the provider that runs it, location, eGRID subregion (US), Electricity Maps zone, and the provider page giving the location |
| `sources/egrid2024-srl24.csv` | Columns of eGRID2024 sheet SRL24 used here, copied unchanged |
| `sources/ember-2024.csv` | Ember Yearly Electricity Data, "Total generation" rows for 2024, copied unchanged |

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

**Grid losses.** Every factor is divided by (1 − `grid_gross_loss`), the national rate applied at every grid rung (§6.3).

**Behind-the-meter test.** `onsite_gas_documented` is TRUE when the region's cloud provider has a `confirmed` link to
a site in the same Electricity Maps zone with qualifying generation that is `operating` (the region test in
`../btm/README.md`). The provider's rung-4 gas factor then applies in place of the regional factor, which is still
shown in `grid_ci_lb_gco2e_per_kwh`.

**Market-based, PUE and water.** Left blank, so licensees use the provider table values. Market-based results equal location-based results unless contractual instruments
meeting the Scope 2 quality criteria are attributed to the customer's workload (§6.2). Certificates cannot reduce the
rung-4 factor, because behind-the-meter generation is on-site fuel combustion, not grid electricity.

**Data year.** 2024 for both sources.

## Sources

- eGRID2024, 2026 release by the Cornerstone Sustainability Data Initiative, `egrid2024_data_metric.xlsx`, sheet SRL24.
  Zenodo, doi:10.5281/zenodo.18968658.
- Ember, Yearly Electricity Data, `release_generation_yearly_global.csv` (file dated 1 December 2026).
- Region locations: AWS, Microsoft Azure and Google Cloud region pages, linked per row in `regions.csv`.

## Adding a region

Add a row to `regions.csv` with its location and zone from the provider's own page, add the source rows it needs, and
run the script. A US region needs its eGRID subregion; another country needs its Ember row.

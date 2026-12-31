# Pending for the Next Version

Changes agreed for the next CAIEC version (likely CAIEC-0327). Nothing here is in the published text yet. The
behind-the-meter clarifications, the region test, location-based reporting and the regional factors went into
CAIEC-1226 (republished 21 December 2026, C1226-14 to C1226-17).
On release, move each item into `_changelog.qmd` with a change ID (see `VERSIONING.md`) and delete it here.

## Routing for Geography and Global Scopes

CAIEC-1226 (§6.5) keeps the provider factor for usage recorded only by geography or as global, with no average
across regions. Still to decide: whether such usage should take the highest-emitting factor among the regions that
may serve it where that is higher than the provider factor (for example a geography that includes gcp:asia-south1).

**Clarification to add to §6.5.** The text says there is no average but not why the gas factor is the fallback, which
readers ask about most for EU-only endpoints. No numerical effect. Suggested sentence: "Usage confirmed only to a
geography keeps the provider factor, because the data center is unknown and some operating on-site gas plants, including
in Europe, do not disclose who uses them."

- **Evidence in Europe:** three gas-powered campuses are running in Dublin and none has a public AI tenant: Pure DC DUB01,
  Echelon DUB10 and EdgeConneX (`data/btm/`).
- **The range is wide:** the EU regions in the table run from 36 to 356 gCO₂e/kWh, and no provider publishes how much runs
  in each. Poland, which has an Azure region, was at 662 g in 2023 (Ember), above the 636 g gas factor.
- **Region test unchanged:** a confirmed region still needs a confirmed link. Otherwise one plant with an unnamed tenant,
  such as Vantage VA2 in Virginia, would move every cloud region on its grid to the gas factor.

## Water (CAIWC)

The regional table's water values follow CAIWC: AWS regional WUE converted from withdrawal at 75% (CAIWC §7), and
CAIWC's regional generation water factors (§4.2) where the zone has one. CAIWC should say so in §3.4 and §4.2.

## Vineland and the Azure East US Regions

Vineland, NJ is the only site behind `onsite_gas_documented` for `azure:eastus` and `azure:eastus2`. The flag still
holds, but the register rows need these changes, held because they alter the text of `regional-grid.csv`:

- `g-vineland-gens`: 58 generators of 1,982 kW remain, 115 MW. State inspectors found 51 of them running on
  10 November 2026. A consent order signed on 16 December requires 16 to be removed by 1 January 2027 and all of them by
  16 April 2027 ([PhillyVoice](https://www.phillyvoice.com/vineland-dataone-center-fined-violations-new-jersey/),
  [Lowenstein](https://www.lowenstein.com/news-insights/publications/client-alerts/new-jersey-signals-more-aggressive-data-center-enforcement-with-significant-settlement-environmental)).
  Set the row to `retired` once they are gone.
- `g-vineland-bloom`: the 328 MW is the full contract, and only the first fuel cells are online
  ([Nebius, Q3 2026 letter to shareholders](https://assets.nebius.com/assets/51f8e479-732f-4e56-bade-a6bde21024ab/SHL%20%282%29.pdf)). Split the row into the part that is operating and the
  part still being installed.

After April the flag rests on the fuel cells alone. Bloom said in October that the first block was ready, but neither its
size nor its use is on public record. Confirm that they are running before the release.

## Gas Plants Described as Backup

The register counts on-site gas turbines and engines even where the operator calls them backup, and leaves out diesel
emergency generators (`data/btm/README.md`). §6.4 does not mention backup, so the next version should say this.

- **Today:** two plants are affected, OpenAI's Stargate Abilene (operating) and Microsoft's Grange Castle in Dublin
  (under construction). No factor or region changes.
- **To decide before Grange Castle starts:** under §6.5 an operating plant switches its host's region to the gas
  factor, so Azure North Europe would move off the Irish grid factor even if the plant rarely runs. Decide whether the
  region test should need evidence of regular running for these plants.
- **What evidence is available:** federal data does not show whether these plants run (next section). For US plants,
  that leaves state permit reports, emissions inventories and satellite imagery.

## No Public Output Data for On-Site Plants

§6.4 applies the gas factor unblended because the share of load served on site is not disclosed. Two additions support
that.

**Federal data does not fill the gap.** Checked 28 December 2026 for the US sites the register lists as operating:

- EIA Forms 860 and 923 cover plants of 1 MW or more at sites connected to the grid
  ([Form 923 instructions](https://docs.catalyst.coop/pudl/en/v2026.8.0/_downloads/0405d5fe5d87cb23c3dc22ba85e2710d/eia923_instructions_2029-07-31.pdf)).
  Fully off-grid plants such as Meta's Socrates South are outside that rule. EIA also says many backup generators
  above 1 MW are reported inconsistently or omitted
  ([Federal Register, 21 July 2026](https://www.govinfo.gov/content/pkg/FR-2026-07-21/pdf/2026-14660.pdf)).
- The xAI, Crusoe (Abilene), Williams (Socrates), VoltaGrid (Vantage San Antonio) and DataOne (Vineland) units are
  missing from EIA's September 2026 generator inventory, by
  [Metro Colo Advisory's match](https://metrocoloadvisory.com/data-center-power-plants/). A
  [separate scan](https://github.com/recozers/openobservatory/pull/22) of the July file also found no Abilene or xAI
  Memphis turbines. A plant files Form 860 before Form 923, so we expect no generation data for these units. Neither
  check covers Vantage VA2.
- EPA reads the Acid Rain Program as not applying to plants with no grid connection
  ([memo, 16 July 2026](https://www.epa.gov/system/files/documents/2026-07/epa-issues-clarification-on-islanded-power-generators-and-acid-rain-program-provisions.pdf)),
  so its hourly emissions data is unlikely to cover the off-grid sites.

**State permits can fill part of it.** The
[Southaven air permit](https://opc.deq.state.ms.us/get_doc.aspx?dt=finalp&id=1834338) (xAI's Colossus 2) requires a
report to Mississippi's regulator every 31 January and 31 July, with operating hours for the turbines and 12-month CO₂
totals for each emission point (conditions 6.1(b), 6.4 and 6.5). It has to say which equipment is not yet operating, and
such reports are public unless the regulator grants confidentiality (condition 1.16).

- Request the reports due 31 July 2026 and 31 January 2027. CO₂ and the permit's heat rates would give an estimate of
  generation, the first for a plant in the register.
- Use them to check whether a plant runs and whether the simple-cycle factor is fair. They do not change a provider's
  factor (next section).
- The reports cover the permanent turbines only. The temporary ones have no permit.
- The permit's heat inputs average 10,600 Btu/kWh, 0.56 kgCO₂/kWh from combustion if they are on a higher heating value
  basis (the permit does not say). Our simple-cycle factor assumes 0.53, so 0.70 is not high for this plant.
- Check the other operating plants' permits for the same reporting conditions.

We have not opened EIA's own files. Before release, search the latest 860M and Form 923 files for these operators and
counties, and add Vantage VA2.

**A paper to cite.** Ding, Y. (2026), *Beyond the Fence Line: The Land Use Impact of AI Datacenters*,
[arXiv:2612.31883](https://arxiv.org/abs/2612.31883) (v1, 19 December 2026; preprint, not peer reviewed).

- Cite it in §6.4 for Stargate Abilene: it says the share of demand met by the 360.5 MW on-site plant is not public,
  and tests 0%, 25% and 46% (§5.3, Appendix C.1).
- Do not use its 0.48 tCO₂/MWh for simple-cycle gas. It covers combustion only, at 9.0 MMBtu/MWh. Our 0.70 is
  lifecycle, and its combustion part is about 0.53.
- Do not cite it for site facts. It describes Abilene's permit as an application, although the permit was approved on
  22 January 2025, and it models Colossus 1 and 2 on the TVA grid alone, with no on-site gas.

## Whose Generation Data Replaces the Gas Factor

§6.1 applies rung 4 where "actual generation data are unavailable", without saying from whom. §6.4 says where the
provider does not disclose them. Once state permit reports on a plant are public, §6.1 could be read as ending rung 4
for its provider. Align the rung 4 row of the §6.1 table with §6.4, using the coverage test §5.4 applies to PUE:

> where documented exposure exists and the provider does not disclose generation data that demonstrably covers the
> capacity serving its customers

- **Why a filing is not enough:** it covers one plant, not the provider's fleet, and gives output without the campus's
  total demand. The gas share would have to be inferred, which §6.4 rules out.
- **Users:** nothing changes. They choose a provider, and a region where it is confirmed; SAIG supplies the factor.
- No factor changes.

## Second Source for the Planned-Capacity Sensitivity

§6.4 weights the technology factors by planned behind-the-meter capacity as a sensitivity (0.60 kgCO₂e/kWh), on
Earthjustice's mix. Global Energy Monitor's August 2026 briefing gives a similar picture and can be cited beside it:
Martos, J. (2026, August 25), [US gas power proposals tied to data centers nearly double in six
months](https://globalenergymonitor.org/research/us-gas-power-proposals-tied-data-centers-nearly-double-six-months).

- Reciprocating engines are 45 GW, nearly a quarter of the capacity tied to data centers (Earthjustice: 27%). Engines
  and gas turbines together are nearly half (Earthjustice: 52%).
- With the rest taken as combined cycle or fuel cells (0.49), the mix gives about 0.60. The briefing does not break
  down the rest, so this is our estimate.
- More than half of data center projects have no named turbine or engine manufacturer, which supports keeping binding
  orders as the basis for the central factor (0.64).

No factor changes. Before citing, read the PDF for the national data center total: the web page gives 189 GW without
saying whether it covers all gas or only plants tied to data centers.

## Cloud Regions to Add

Regions in the grid zone of a register site, where a confirmed serving region is possible and `regions.csv` has no row.
Factors are the §6.3 method on eGRID2024, before the region test.

| Region | Grid zone | eGRID subregion | gCO₂e/kWh | On-site gas in the zone |
| --- | --- | --- | --- | --- |
| `aws:us-east-2` (Ohio) | US-MIDA-PJM | RFCW | 494 | AWS Hilliard, under construction |
| `azure:southcentralus` (Texas) | US-TEX-ERCO | ERCT | 409 | Kilby Power Plant, permitted |
| `azure:northcentralus` (Illinois) | US-MIDA-PJM, to confirm | RFCW | 494 | Vineland, operating |

## Azure Standard Deployments

Microsoft's pages disagree on where Standard and Regional Provisioned deployments run. The
[region availability page](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)
says the deployment region. The
[deployment types page](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types) says
the Azure geography, possibly across regions within it. `inference-scope.csv` follows the first, and the quote it
stores for this rule is not on the page it links to. Get a written answer from Microsoft, then correct the row.

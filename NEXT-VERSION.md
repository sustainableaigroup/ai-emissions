# Pending for the Next Version

Changes agreed for the next CAIEC version (likely CAIEC-0327). Nothing here is in the published text yet. The
behind-the-meter clarifications, the region test, location-based reporting and the regional factors went into
CAIEC-1226 (republished 21 December 2026, C1226-14 to C1226-17).
On release, move each item into `_changelog.qmd` with a change ID (see `VERSIONING.md`) and delete it here.

## Routing for Geography and Global Scopes

CAIEC-1226 (§6.5) keeps the provider factor for usage recorded only by geography or as global, with no average
across regions. Still to decide: whether such usage should take the highest-emitting factor among the regions that
may serve it where that is higher than the provider factor (for example a geography that includes gcp:asia-south1).

## Water (CAIWC)

The regional table's water values follow CAIWC: AWS regional WUE converted from withdrawal at 75% (CAIWC §7), and
CAIWC's regional generation water factors (§4.2) where the zone has one. CAIWC should say so in §3.4 and §4.2.

## Vineland and the Azure East US Regions

Vineland, NJ is the only site behind `onsite_gas_documented` for `azure:eastus` and `azure:eastus2`. The flag still
holds, but the register rows need these changes, held because they alter the text of `regional-grid.csv`:

- `g-vineland-gens`: 58 generators of 1,982 kW remain, 115 MW. A state consent order of 21 December 2026 stops 16 of
  them by 1 January 2027 and all of them by 16 April 2027
  ([PhillyVoice](https://www.phillyvoice.com/vineland-dataone-center-fined-violations-new-jersey/)). Set the row to
  `retired` once they are gone.
- `g-vineland-bloom`: the 328 MW is the full contract, and only the first fuel cells are online
  ([Nebius, Q3 2026 letter to shareholders](https://assets.nebius.com/assets/51f8e479-732f-4e56-bade-a6bde21024ab/SHL%20%282%29.pdf)). Split the row into the part that is operating and the
  part still being installed.

After April the flag rests on the fuel cells alone. Confirm that they are running before the release.

## Gas Plants Described as Backup

The register counts on-site gas turbines and engines even where the operator calls them backup, and leaves out diesel
emergency generators (`data/btm/README.md`). §6.4 does not mention backup, so the next version should say this.

- **Today:** two plants are affected, OpenAI's Stargate Abilene (operating) and Microsoft's Grange Castle in Dublin
  (under construction). No factor or region changes.
- **To decide before Grange Castle starts:** under §6.5 an operating plant switches its host's region to the gas
  factor, so Azure North Europe would move off the Irish grid factor even if the plant rarely runs. Decide whether the
  region test should need evidence of regular running for these plants.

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

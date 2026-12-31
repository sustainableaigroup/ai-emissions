# Behind-the-Meter Gas Evidence Register

Site-level evidence for grid rung 4 (§6.4, `{#behind-the-meter-generation}`). It records which AI data center
campuses run on on-site or dedicated gas generation, and which companies operate, rent or use them.

These tables are evidence, not calculation inputs. `scripts/caiec.py` does not read them, and no value in them
changes a factor. The rung-4 factor and technology mix stay in `../btm-technologies.csv`.

| File | One row per |
| --- | --- |
| `sites.csv` | Campus: location, grid zone, campus status |
| `generation.csv` | Generation block at a site. Phases with a different status get separate rows |
| `links.csv` | Company at a site, with its role and its own source |
| `history.csv` | Plant per snapshot date: its state on that day, for trends |
| `fleet.csv` | Dated turbine count for a plant that grew or shrank quickly, so its peak stays on record |

```
python scripts/btm.py            # check the tables and print the provider summary
python scripts/btm.py --region   # also list operating sites by grid zone and provider
python scripts/btm.py snapshot   # record today's state of every plant in history.csv
python scripts/btm.py history    # totals per snapshot and what changed between them
```

Data checks run `scripts/btm.py` on every pull request.

## Rules

**Qualifying generation:** on-site natural gas whose `grid_connection` is not `dedicated_grid_connected` and whose
`role` is not `unclear`. This includes gas plants the operator describes as backup. Diesel emergency generators and
plants that feed the grid never count. Grid purchase agreements with off-site plants are not recorded.

**Provider test (CAIEC-1226, rung 4):** a provider is exposed when a `confirmed` link with role `operator`,
`tenant` or `end_user` ties it to a site with qualifying generation that is `committed`, `permitted`, under
`construction` or `operating`. An off-grid plant at the `applied` stage also counts once its site is under
construction or operating, because the buildings it would power have no other planned supply.

This threshold is stricter than §6.4, which accepts air permits, filings, procurement records and local
reporting as the trigger. Every provider in `../providers.csv` at rung 4 should show `Supported`.

**Contracted capacity:** a provider that uses a site through another company counts through that chain. For
example, Microsoft is the `end_user` at Vineland, where Nebius is the tenant and DataOne the operator.

**Region test (CAIEC-1226, §6.4):** a region-specific factor applies unless qualifying generation
is `operating` at a site in the same grid zone with a confirmed link to that cloud region's provider. It needs
the cloud regions table from the localization work.

## Columns

**sites.csv**

| Column | Meaning |
| --- | --- |
| `site_id` | Stable id used by the other tables |
| `country`, `admin1`, `locality` | ISO country code, state or province, place |
| `grid_zone` | Electricity Maps zone id, the same ids the water method uses |
| `site_type` | `ai_campus`, `hyperscale_campus`, `neocloud_campus`, `colocation` |
| `lat`, `lon` | For a map. Taken from GEM or the permit record, so they mark the power plant, which is on or next to the campus. Where neither has it, a rough position from the address, with "Map position approximate" in `notes`; blank until checked |
| `epoch_id` | Slug in Epoch AI's data center directory, where listed |
| `site_status` | The campus, not its plant: `planned`, `construction`, `operating`, `stalled`, `cancelled`; blank where not yet checked |

**generation.csv**

| Column | Meaning |
| --- | --- |
| `technology` | `simple_cycle_gt`, `recip_engine`, `combined_cycle`, `fuel_cell`, mixes, `unknown` |
| `role` | `primary`, `bridging` (until a grid connection), `firming` (a minority share of demand at a campus mostly supplied by renewables or the grid), `backup` (the operator's description; still counts), `unclear` |
| `grid_connection` | `off_grid`, `behind_meter_grid_tied`, `dedicated_grid_connected` (built for the site but feeding the grid), `unknown` |
| `capacity_mw` | Nameplate, where published. An estimate is explained in `notes` |
| `status` | `announced`, `applied` (permit filed, not granted), `committed` (FID or equipment ordered), `permitted`, `construction`, `operating`, `stalled`, `cancelled`, `retired` |
| `evidence_type` | What the source is: permit, regulator, company statement, news, satellite |
| `permit_id` | The plant's main state air permit or registration number, as the regulator writes it |
| `permit_status` | `applied`, `draft_issued`, `final_issued`, `withdrawn`, `void`; blank where no permit is recorded |
| `permit_date` | Date of that permit status |
| `gem_location_id` | The plant's location ID in GEM's Global Oil and Gas Plant Tracker, where listed |

**links.csv**

| Column | Meaning |
| --- | --- |
| `party_type` | `ai_lab`, `hyperscaler`, `neocloud`, `colocation`, `developer`, `power_provider` |
| `role` | `operator`, `tenant`, `end_user`, `developer`, `power_provider`, `financier`. Only the first three count |
| `cleer_provider` | Filled only for companies that are CLEER providers. `xai` is the key for SpaceXSI, SpaceX's AI unit, which was called xAI and then SpaceXAI |
| `confidence` | `confirmed` (primary source or two independent ones), `reported` (one secondary source), `speculative` |

**fleet.csv**

| Column | Meaning |
| --- | --- |
| `units`, `capacity_mw` | Turbines or engines on site on `date` and their nameplate; blank where not known |
| `basis` | `record` (worked out from a regulator's unit list), `reported` (a count someone published), `expected` (a plan or deadline) |

In all four tables, `evidence_source` and `evidence_url` hold one or more sources separated by `; `, in the same
order, and `checked` is the date the row was last confirmed against its source.

**Plants described as backup.** Gas turbines and engines count whether or not the operator calls them backup.
Operators have permitting and reputational reasons to use the word, and there is rarely a public record of how much a
plant runs. Set `role` to `backup` where the operator or tenant says so, and say who in `notes`. It is a record of the
claim and does not change what counts. Diesel emergency generators are not recorded.

## History

`history.csv` keeps a dated copy of every plant's state, starting 24 December 2026. Run `snapshot` in every pull
request that changes a plant or a company link; the data check fails if the latest snapshot and the register differ.
A month with no snapshot had no changes.

`fleet.csv` keeps the count for temporary plants that peaked before the first snapshot or change quickly between
snapshots, such as xAI's Southaven turbines.

`outcome` is the plant's phase if it counts (`operating`, `building`, `permitted`, `proposed`), otherwise the reason
it does not (`stalled`, `cancelled`, `retired`, `feeds_grid`, `unclear`). `providers` lists the CLEER
providers with a confirmed link.

Trends should show projects changing, not our research catching up:

- **Corrections:** if a row was wrong or a rule changes, fix it in the earlier snapshots too.
- **New rows:** a plant that is new to the register is an addition, not growth. `history` lists additions separately
  from changes of phase. Compare plants present in both snapshots when describing a trend.
  If a dated record shows the plant was already in that state on an earlier snapshot's date, add it to that snapshot
  as well.
- **Replaced plans:** a cancelled plan that was replaced at the same site stays as its own row (Project Jupiter's
  turbines). It is not lost demand.

Keep cancelled and stalled rows. Never delete them.

## Maintenance

Review the register once a quarter or when new evidence comes up, especially before each quarterly CLEER/CAIEC release, following [QUARTERLY-CHECK.md](QUARTERLY-CHECK.md).
New sites can be added between reviews, under the rules in its "Between Checks" section.

Permit fields are public regulator records. Confirm a permit in the regulator's own portal before the report
cites it.

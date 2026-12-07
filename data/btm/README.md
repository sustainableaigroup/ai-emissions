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

```
python scripts/btm.py            # check the tables and print the provider summary
python scripts/btm.py --region   # also list operating sites by grid zone and provider
```

Data checks run `scripts/btm.py` on every pull request.

## Rules

**Qualifying generation:** natural gas whose role is `primary` or `bridging` and whose `grid_connection` is not
`dedicated_grid_connected`. Backup plants and plants that feed the grid never count. Grid purchase agreements
with off-site plants are not recorded.

**Provider test (CAIEC-1226, rung 4):** a provider is exposed when a `confirmed` link with role `operator`,
`tenant` or `end_user` ties it to a site with qualifying generation that is `committed`, `permitted`, under
`construction` or `operating`. An off-grid plant at the `applied` stage also counts once its site is under
construction or operating, because the buildings it would power have no other planned supply.

This threshold is stricter than §6.4, which accepts air permits, filings, procurement records and local
reporting as the trigger. Every provider in `../providers.csv` at rung 4 should show `Supported`.

**Contracted capacity:** a provider that uses a site through another company counts through that chain. For
example, Microsoft is the `end_user` at Vineland, where Nebius is the tenant and DataOne the operator.

**Region test (proposed for the next version):** a region-specific factor applies unless qualifying generation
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
| `lat`, `lon` | For a map; blank until checked |
| `epoch_id` | Slug in Epoch AI's data center directory, where listed |
| `site_status` | The campus, not its plant: `planned`, `construction`, `operating`, `stalled`, `cancelled`; blank where not yet checked |

**generation.csv**

| Column | Meaning |
| --- | --- |
| `technology` | `simple_cycle_gt`, `recip_engine`, `combined_cycle`, `fuel_cell`, mixes, `unknown` |
| `role` | `primary`, `bridging` (until a grid connection), `backup`, `unclear` |
| `grid_connection` | `off_grid`, `behind_meter_grid_tied`, `dedicated_grid_connected` (built for the site but feeding the grid), `unknown` |
| `capacity_mw` | Nameplate, where published |
| `status` | `announced`, `applied` (permit filed, not granted), `committed` (FID or equipment ordered), `permitted`, `construction`, `operating`, `stalled`, `cancelled`, `retired` |
| `evidence_type` | What the source is: permit, regulator, company statement, news, satellite |

**links.csv**

| Column | Meaning |
| --- | --- |
| `party_type` | `ai_lab`, `hyperscaler`, `neocloud`, `colocation`, `developer`, `power_provider` |
| `role` | `operator`, `tenant`, `end_user`, `developer`, `power_provider`, `financier`. Only the first three count |
| `cleer_provider` | Filled only for companies that are CLEER providers |
| `confidence` | `confirmed` (primary source or two independent ones), `reported` (one secondary source), `speculative` |

In all three tables, `evidence_source` and `evidence_url` hold one or more sources separated by `; `, in the same
order, and `checked` is the date the row was last confirmed against its source.

## Maintenance

The working copy is a Claude Sheet. Edit there, then export to these files through a pull request. Check
Goodnight (`g-goodnight`) once Texas resumes data-center air permits: if TCEQ denies permit 182880, the row
falls out and Google returns to a gap.

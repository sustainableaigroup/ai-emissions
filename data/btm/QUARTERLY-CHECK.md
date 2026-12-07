# Quarterly Check of the Behind-the-Meter Register

Run this once a quarter, about a month before each CAIEC release, so changes can go into that release. It
takes about a day. The result is a pull request that updates `sites.csv`, `generation.csv` and `links.csv`
and records the date in each row's `checked` column.

The aim is to answer two questions for each CLEER provider: does a confirmed site with qualifying gas still
back its rung-4 assignment, and has a new one appeared? The rules are in [README.md](README.md).

## Sources

### Trackers: where new leads come from

| Source | What it gives | Licence and use |
| --- | --- | --- |
| [Global Energy Monitor, Global Oil and Gas Plant Tracker (GOGPT)](https://globalenergymonitor.org/projects/global-oil-gas-plant-tracker/) | Every gas plant worldwide, with a captive-use field that marks data centers, a backup flag, status, capacity, coordinates and a stable `GEM location ID`. Updated about twice a year. Download via the form on the project page | CC BY 4.0. Commercial use allowed. Cite as "Global Energy Monitor, Global Oil and Gas Plant Tracker, [month year] release." |
| [Oil & Gas Watch](https://oilandgaswatch.org/search) (Environmental Integrity Project) | US gas projects for data centers, each with its air permits: permit number, status (application pending, draft, final, withdrawn, void) and dates, plus permit documents. Checked often, so permit changes show up here first | CC BY-NC 4.0, non-commercial. Use it only to find records. Do not copy its descriptions or tables into this repo; record the regulator's permit number and date, and link the facility page as a pointer |
| [Cleanview, behind-the-meter data centers report](https://cleanview.co/reports/behind-the-meter-data-centers) | Case studies per campus: operator, power partner, grid strategy, capacity, satellite status | Cite the case page |
| [Epoch AI, data center directory](https://epoch.ai/data/ai-data-centers) | Owner and user of frontier AI campuses, construction status from satellite images, on-site power notes | Cite the site page; its slug goes in `epoch_id` |

### Primary records: what a row is confirmed against

| Source | Use |
| --- | --- |
| State air regulators: TCEQ (Texas), Ohio EPA, IDEM (Indiana), PA DEP, Mississippi DEQ, WV DEP, NMED (New Mexico) | Permit number, status and date. Look up each permit found through Oil & Gas Watch before the report cites it |
| Siting boards and planning bodies: Ohio Power Siting Board, Alberta Utilities Commission, UK Planning Inspectorate, Irish planning and the CRU | Approvals for plants that need siting consent. Ireland's CRU rule requires on-site dispatchable generation to be available to the grid, so those plants are recorded but not counted |
| Company statements: hyperscaler blogs, developer pages (Intersect, Williams, Crusoe, VoltaGrid, Pembina), equipment orders (Bloom, Caterpillar, GE Vernova), securities filings | The link between a site and a provider, and the role of the gas (primary, bridging, firming, backup) |

### Reporting: for leads and context

SemiAnalysis, Data Center Dynamics, POWER, Data Center Frontier, E&E News, Baxtel (utility and grid
operator for a campus), datacenterairpollution.com, and datacenterbombs.org for European sites. A news report
alone makes a link `reported`, not `confirmed`.

## Steps

1. **Pull GEM.** If a GOGPT release has come out since the last check, download it. Keep units where the
   captive industry type includes data center, or the plant name or owner names a data center campus. Drop
   units flagged as backup power and units on diesel or oil: GEM's data center tag includes emergency fleets.
   Compare `GEM location ID` with `gem_location_id` in `generation.csv`. An ID not in the register is a lead; a
   changed status or capacity on a listed ID is an update.
2. **Pull Oil & Gas Watch.** The site has no download, so read its JSON API from a browser tab open on
   oilandgaswatch.org (requests from a script outside the site are blocked). Query the projects table
   (`01-03_PROJECTS`) with `POST /api/01-03_PROJECTS/query` and a filter on `GasPower_CaptiveIndustry` equal to
   `Data Center`, paging with `{"page": {"size": 200, "after": <cursor>}}`. Follow the link tables to facilities
   (`01-03-0_link_Projects_Facilities`, `01-00_FACILITIES`) and to air permits
   (`03-00-0_link_AirConstruction_Projects`, `03-00_AIR_CONSTRUCTION`). Permit fields: `nsr_per_id`,
   `PermitStatus`, `ApplicationDate`, `DraftPermitIssuanceDate`, `FinalPermitIssuanceDate`. This is the site's
   internal API, not a published one; if it changes, read the facility pages instead. Keep the pull outside the
   repo.
3. **Diff permits.** For every row with a `permit_id`, compare status and date with the pull. Watch for voided
   and refiled applications (Goodnight, November 2026) and withdrawn final permits (Hubbard, December 2025):
   the new number goes in `permit_id` and the history in `notes`.
4. **Confirm in the regulator's portal** each permit whose status changed, and each new one, before it goes in.
5. **Work the leads.** For each new plant, find (a) what the gas does for the campus, which sets `role`, and
   (b) who operates, rents or uses the campus. A link counts only when a primary source or two independent
   sources confirm it. Add the site, its generation rows and its links, even when no CLEER provider is involved
   yet; a tenant often comes out later.
6. **Recheck open rows.** Rows at `announced`, `applied` or `committed`, sites with a blank `site_status`, links
   at `reported`, and every note that says "confirm". Update `site_status` from Epoch or Cleanview satellite
   notes.
7. **Outside the US.** Rerun the GEM filter for other countries; Oil & Gas Watch is US only. Check
   datacenterbombs.org and national planning records for Europe and the AUC for Alberta.
8. **Update the Sheet**, set `checked` to the day of the check on every row looked at, and export the three
   tables to this folder.
9. **Run `python scripts/btm.py`** and compare the provider table with the last one. Open a pull request with the
   table in its description. A provider that falls to "Gap" or a new provider that gains a committed site is a
   CAIEC change: note it in `NEXT-VERSION.md` before the release.

## Open Leads (7 December 2026)

Found in the first GEM and Oil & Gas Watch pass and not yet in the register.

| Lead | What is known | What is missing |
| --- | --- | --- |
| Bluegrass Power Generation Facility, Fayette County, OH (Kindle Energy) | 1,184 MW, off-grid, final Ohio EPA permit March 2026 | Oil & Gas Watch says it may serve an Amazon data center; no primary source found |
| Socrates the Younger, Licking County, OH (Will-Power OH) | 350 MW, draft permit September 2026, for an adjacent data center | Which campus and tenant; likely Meta, not confirmed |
| Shackelford Power Plant, Shackelford County, TX (Atlas Energy) | 439 MW, permit issued 16 November 2026, for co-located data centers | Tenant |
| CloudBurst, near San Marcos, TX | Gas plant permitted 16 November 2026 for a data center | Tenant, size |
| Non-US GEM leads | Ireland (Echelon DUB10-DUB40, Art, Herbata, Winthrop), Romania (ClusterPower Craiova), Greece (Kardia, Ptolemaida, Agios Dimitrios), Gibraltar (Pelagos), Mexico (Fermaca Digital City), Singapore (Jurong Island), Brazil (Nova Era), Australia (Southern Highlands), Germany (Frank Cube, IQ Energy Center), Canada (Kalina, Synapse, Mihta Askiy, Genesee, Beacon Spruce Lake) | Role of the gas and any CLEER provider link. Irish plants that export to the grid do not count |

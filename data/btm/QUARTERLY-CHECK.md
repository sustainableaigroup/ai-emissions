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
| Siting boards and planning bodies: Ohio Power Siting Board, Alberta Utilities Commission, UK Planning Inspectorate, Irish planning and the CRU; Ireland's EPA (industrial emissions licences, site visits and yearly reports in its LEAP portal) | Approvals for plants that need siting consent. Ireland's CRU rule requires on-site dispatchable generation to be available to the grid, so those plants are recorded but not counted |
| Company statements: hyperscaler blogs, developer pages (Intersect, Williams, Crusoe, VoltaGrid, Pembina), equipment orders (Bloom, Caterpillar, GE Vernova), securities filings | The link between a site and a provider, and the role of the gas (primary, bridging, firming, backup) |

### Reporting: for leads and context

SemiAnalysis, Data Center Dynamics, POWER, Data Center Frontier, E&E News, Baxtel (utility and grid
operator for a campus), datacenterairpollution.com, and datacenterbombs.org for European sites. A news report
alone makes a link `reported`, not `confirmed`.

## Steps

1. **Pull GEM.** If a GOGPT release has come out since the last check, download it. Keep units where the
   captive industry type includes data center, or the plant name or owner names a data center campus. Drop
   units on diesel or oil: GEM's data center tag includes emergency fleets. Keep gas units flagged as backup.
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
6. **Look for cancelled and stalled projects.** Search the trackers and the news for plants that were withdrawn,
   denied, shelved or replaced, and set the row to `cancelled` or `stalled` with a source and the date in `notes`.
   Add cancelled projects that were never in the register if they planned on-site gas. A delayed hearing or a legal
   challenge is not a stall while the application is active. Nor is a pause with a restart date: keep the
   phase, put the pause in `notes`, and mark the project `stalled` if the date passes without work resuming.
7. **Recheck open rows.** Rows at `announced`, `applied` or `committed`, sites with a blank `site_status`, links
   at `reported`, and every note that says "confirm". Update `site_status` from Epoch or Cleanview satellite
   notes.
8. **Outside the US.** Rerun the GEM filter for other countries; Oil & Gas Watch is US only. Check
   datacenterbombs.org and national planning records for Europe and the AUC for Alberta.
9. **Update the Sheet**, set `checked` to the day of the check on every row looked at, and export the three
   tables to this folder.
10. **Take a snapshot** with `python scripts/btm.py snapshot`, then **run `python scripts/btm.py`** and compare the provider table with the last one. Open a pull request with the
   table in its description. A provider that falls to "Gap" or a new provider that gains a committed site is a
   CAIEC change: note it in `NEXT-VERSION.md` before the release.

## Between Checks

The register is a live tracker: a new site or a changed row can go in at any time, without waiting for a CAIEC
release. The `checked` date and the git history show when each row was added or changed.

1. Check whether the site is already in the register or in the open leads below.
2. Confirm it as in step 5. A confirmed site goes in the Sheet and then in these files, on a branch. Export only
   after checking that the Sheet holds every change already made in this folder.
3. Anything not confirmed goes in the open leads, with what is missing.
4. Run `python scripts/btm.py snapshot`, then `python scripts/btm.py` and `python scripts/regions.py check`.

**Hold for the next release** any row that changes a published result:

- Operating gas in a cloud region's grid zone with a confirmed link to that region's provider. The region test
  reads the register, so `regions.py check` fails and `regional-grid.csv` would change under the current version.
- A provider that moves to or from "Supported" in the `btm.py` table.

Note these in `NEXT-VERSION.md` with their sources and add the rows on the release branch.

## Open Leads (23 December 2026)

Found in the first GEM and Oil & Gas Watch pass (7 December) and in leads sent in since, and not yet in the
register. Capacities marked EIP come from the Environmental Integrity Project's
[December 2026 update](https://environmentalintegrity.org/wp-content/uploads/2026/12/EIP_Data_Center_Power_Plants_Update-12.16.26.pdf)
and need a primary record before a row is added.

EIP's plant list (130 proposed US plants as of 16 November 2026) was compared with the register on 23 December.
It names no data center tenants. 30 of the plants are in the register, 16 are leads below, and 84 have not been
checked for a tenant. Check those with a final permit first. The list comes from Oil & Gas Watch, so use it to find
records and do not copy it here.

| Lead | What is known | What is missing |
| --- | --- | --- |
| Bluegrass Power Generation Facility, Fayette County, OH (Kindle Energy) | 1,184 MW, off-grid, final Ohio EPA permit March 2026 | Oil & Gas Watch says it may serve an Amazon data center; no primary source found |
| Shackelford Power Plant, Shackelford County, TX (Atlas Energy) | 439 MW, permit issued 16 November 2026, for co-located data centers | Tenant |
| CloudBurst, near San Marcos, TX | 1,605 MW (EIP); TCEQ 185103 final 16 November 2026 | Tenant |
| Recycled Resources plant, King Ranch near Bishop, Kleberg County, TX (linked to SpaceX) | Up to 129 temporary turbines, 3,490 MW, with average use at any one location capped at about 57% of that ([application, November 2026](https://www.citizen.org/wp-content/uploads/20261113-01-Exec-Summary-Recycled-Resources.pdf)). None of the power would be sold to the local grid. SpaceX paid the permit fee and its consultant filed the application ([Public Citizen](https://www.citizen.org/news/tceq-laundering-spacex-gas-plant-permit-through-king-ranch/)). Texas sent the draft permit to public notice on 11 December 2026 and has not issued it; TCEQ 186015L001, PSDTX1728 ([DCD](https://www.datacenterdynamics.com/en/news/texas-congressman-challenges-permitting-process-of-spacex-linked-gas-plant/)) | That it will power a data center, and where. The turbines would be permitted as portable and could move to other Texas sites such as Starbase, so some may already be counted there |
| Non-US, Ireland | Equinix DB5, Blanchardstown: nine dual-fuel turbines, 168 MW thermal, licensed as the main supply for the first two years and then for grid emergencies ([EPA P1168-01](https://epawebapp.epa.ie/licences/lic_eDMS/090151b280842cda.pdf)). Vantage DUB1, Profile Park: 100 MVA gas and HVO plant under construction, EPA P1227-01 applied. Echelon DUB40, Grange Castle: 120 MW; GEM says operating since 2025, other directories say under construction. Echelon DUB20, Arklow: 249 MW, GEM says under construction. Also Digital Realty DUB4, Art, Herbata and Winthrop | Equinix: the plant's 2024 and later annual reports to the EPA. Vantage: the licence decision, and whether its temporary gas units ran. Echelon DUB40: an EPA licence or site visit. All: tenant. Irish plants that export to the grid do not count |
| Non-US GEM leads | Romania (ClusterPower Craiova), Greece (Kardia, Ptolemaida, Agios Dimitrios), Gibraltar (Pelagos), Mexico (Fermaca Digital City), Singapore (Jurong Island), Brazil (Nova Era), Australia (Southern Highlands), Germany (Frank Cube, IQ Energy Center), Canada (Kalina, Synapse, Mihta Askiy, Genesee, Beacon Spruce Lake) | Role of the gas and any CLEER provider link |
| Project Matador, Carson County, TX (Fermi America) | 11,280 MW (EIP), first 6,000 MW under construction; TCEQ 181009 final 25 February 2026, 183462 draft 10 July 2026. An unnamed investment-grade hyperscaler prepaid $200 million toward 600 MW; the TensorWave lease was terminated ([Baxtel, November 2026](https://baxtel.com/posts/fermi-secures-600mw-hyperscaler-deal-terminates-tensorwave-lease)) | Tenant name; grid connection |
| Project Star, La Salle County, TX (NextEra, Related Digital, Lewis Energy) | 6,472 MW combined cycle for an adjacent 5 GW campus, surplus to ERCOT; first power 2029 ([Fox 4](https://www.fox4news.com/news/south-texas-get-22b-power-project-tied-data-center)) | Tenant; whether the plant is behind the meter or grid-connected |
| Stratos Project, Box Elder County, UT (O'Leary Digital, West GenCo) | 7,500 MW (EIP). EIP also calls it Wonder Valley; it is not the Alberta site in the register | Tenant, permit status, grid connection |
| Texas Power Generation Hub, Anderson County, TX (NextEra, Comstock) | 5,200 MW (EIP) | Tenant, permit status, grid connection |
| FO Permian Partners complex, Midland County, TX | 5,000 MW (EIP) | Tenant, permit status, grid connection |
| Hill Valley Energy Center, Hill County, TX (Pacifico Energy) | 4,000 MW of fuel cells (EIP); TCEQ 184900 applied 5 August 2026. Same county as Nexus Hubbard, different developer | Tenant, permit status, grid connection |
| Project Thunderbird, Garfield County, OK (Plainsmen Holdings) | 3,300 MW (EIP) | Tenant, permit status, grid connection |
| STAK Energy Campus, North Slope Borough, AK | 3,000 MW (EIP) | Tenant, permit status, grid connection |
| Plaquemines Campus Power Plant No. 1, Plaquemines Parish, LA (Venture Global) | 2,880 MW (EIP); Louisiana application 2240-00467-V0, 30 October 2026 | Tenant, permit status, grid connection; that it serves a data center and not the LNG plant |
| Adams Fork Harless campus, Mingo County, WV (TransGas) | 2,850 MW (EIP); WV DEP R13-3714 final 2 October 2025 | Tenant, grid connection |
| Adams Fork campus, Mingo County, WV (TransGas) | 2,850 MW (EIP); WV DEP R13-3715 final 2 October 2025 | Tenant, grid connection |
| TECfusions Keystone Connect, Westmoreland County, PA | 2,700 MW (EIP) | Tenant, permit status, grid connection |
| AmpZ Champion campus, Lufkin, Angelina County, TX | Gas plant proposed for a campus on a former paper mill site ([Red River Radio, July 2026](https://www.redriverradio.org/news/2026-07-06/texas-leads-nation-in-proposed-natural-gas-fired-power-plants-for-new-data-centers)); also raised by Politico, 5 December 2026 | Tenant; whether EIP's Verdant Power Plant in the same county (600 MW, TCEQ 178506) is this project |

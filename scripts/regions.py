"""Regional factors (data/regions/): build data/regional-grid.csv and check it.

    python scripts/regions.py          # rebuild data/regional-grid.csv and print it
    python scripts/regions.py check    # the same without writing; fails if the file is stale (CI)

The method is set out in data/regions/README.md. Standard library only.
"""
import csv
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REG = DATA / "regions"
OUT = DATA / "regional-grid.csv"

# Upstream fuel supply, kgCO2e per GJ of fossil heat input (§6.3).
UPSTREAM = {"gas": 16.7, "coal": 6.0, "oil": 12.0}
# Ember country codes for the regions' ISO 3166 alpha-2 country codes.
ISO3 = {"AU": "AUS", "CA": "CAN", "CH": "CHE", "DE": "DEU", "FR": "FRA", "GB": "GBR", "IN": "IND",
        "JP": "JPN", "KR": "KOR", "NL": "NLD", "SE": "SWE", "US": "USA"}
# The licensee format (cleer-license spec §4.4). Blank PUE and water fields fall back to the
# provider table. Grid factors are location-based only: CLEER does not calculate market-based figures.
COLUMNS = ["regional_CAIEC_version", "regional_CAIWC_version", "data_center_region", "grid_zone",
           "onsite_gas_documented", "grid_ci_lb_gco2e_per_kwh", "grid_ci_rung",
           "pue", "pue_rung", "wue_site_l_per_kwh_it", "wue_rung", "ewif_l_per_kwh", "ewif_rung",
           "aware_cf_onsite", "aware_cf_generation", "source"]
# Versions in which the regional values were last revised. Change them only when a value changes.
REVISED_IN = "CAIEC-1226"
WATER_REVISED_IN = "CAIWC-1226"
# NIR Annex 7 generation rows, matched to Ember's source for its lifecycle intensity (Québec).
NIR_TO_EMBER = {"Combustion: Coal": "Coal", "Combustion: Natural Gas": "Gas",
                "Combustion: Other Fuels": "Other fossil", "Nuclear": "Nuclear", "Hydro": "Hydro",
                "Other Renewables": "Wind"}


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def egrid_lifecycle(row):
    """Generation (eGRID CO2e total output rate) plus upstream fuel supply, gCO2e/kWh, before losses.

    Fossil heat input per MWh of net generation = fuel output CO2 rate / fuel input CO2 rate x resource mix share.
    """
    f = lambda k: float(row[k])  # noqa: E731
    heat = {fuel: (f(out) / f(inp) if f(inp) else 0.0) * f(share)
            for fuel, out, inp, share in [("gas", "SRGCO2RT", "SRGCO2R", "SRGSPR"),
                                          ("coal", "SRCCO2RT", "SRCCO2R", "SRCLPR"),
                                          ("oil", "SROCO2RT", "SROCO2R", "SROLPR")]}
    return f("SRC2ERTA"), sum(heat[k] * UPSTREAM[k] for k in heat)


def btm_operating_sites(provider, zone):
    """Region test (data/btm/README.md): sites in the zone with operating qualifying gas and a confirmed link."""
    b = DATA / "btm"
    sites = {r["site_id"]: r for r in read(b / "sites.csv")}
    qualifying = {g["site_id"] for g in read(b / "generation.csv")
                  if g["fuel"] == "natural_gas" and g["role"] in ("primary", "bridging", "firming")
                  and g["grid_connection"] != "dedicated_grid_connected" and g["status"] == "operating"}
    return sorted({l["site_id"] for l in read(b / "links.csv")
                   if l["cleer_provider"] == provider and l["confidence"] == "confirmed"
                   and l["role"] in ("operator", "tenant", "end_user") and l["site_id"] in qualifying
                   and sites.get(l["site_id"], {}).get("grid_zone") == zone})


def btm_source(site_id, provider):
    """The register evidence for one qualifying site, so a flagged row names its site and sources."""
    b = DATA / "btm"
    site = next(r for r in read(b / "sites.csv") if r["site_id"] == site_id)
    gas = [g for g in read(b / "generation.csv") if g["site_id"] == site_id and g["fuel"] == "natural_gas"
           and g["status"] == "operating" and g["role"] in ("primary", "bridging", "firming")
           and g["grid_connection"] != "dedicated_grid_connected"]
    link = next(l for l in read(b / "links.csv") if l["site_id"] == site_id and l["cleer_provider"] == provider
                and l["confidence"] == "confirmed" and l["role"] in ("operator", "tenant", "end_user"))
    plants = " and ".join(g["name"] + (f" ({g['capacity_mw']} MW)" if g["capacity_mw"] else "") for g in gas)
    urls = sorted({u.strip() for g in gas for u in g["evidence_url"].split(";")})
    link_urls = [u.strip() for u in link["evidence_url"].split(";")]
    return (f"On-site gas: {site['name']}, {site['locality']}, {site['admin1']} ({site['grid_zone']}), {plants} "
            f"operating ({' '.join(urls)}); {link['party']} is the {link['role'].replace('_', ' ')} "
            f"({' '.join(link_urls)})")


def quebec_lifecycle():
    """Québec has no Ember row: its 2024 generation by source (NIR) times Ember's 2024 Canadian
    lifecycle intensity for each source. Other fuels take Ember's 'Other fossil', the higher option."""
    gwh = {r["row"]: float(r["gwh_2024"]) for r in read(REG / "sources" / "nir-quebec-2024.csv")}
    ember = {r["Electricity source"]: float(r["Intensity_gCO2e_per_kWh"])
             for r in read(REG / "sources" / "ember-2024-canada-by-fuel.csv")}
    parts = sum(gwh[k] for k in NIR_TO_EMBER) + gwh.get("Other Generation", 0.0)
    if abs(parts - gwh["Overall Total"]) > 0.01:
        raise SystemExit(f"NIR Québec rows add up to {parts}, not the overall total {gwh['Overall Total']}")
    return sum(gwh[k] * ember[v] for k, v in NIR_TO_EMBER.items()) / gwh["Overall Total"]


def pue_wue():
    """Provider-reported 2025 PUE (and AWS WUE, withdrawal) keyed as in regions.csv pue_ref.

    Google reports TTM PUE per facility; a campus takes its highest facility value."""
    out = {}
    for r in read(REG / "sources" / "aws-pue-wue.csv"):
        out[f"aws:{r['aws_region_name']}"] = (float(r["pue_2025"]), float(r["wue_2025_withdrawal_l_per_kwh_it"]),
                                             "AWS cloud efficiency page, 2025")
    for r in read(REG / "sources" / "google-pue.csv"):
        key, pue = f"google:{r['campus']}", float(r["ttm_pue_q4_2025"])
        if key not in out or pue > out[key][0]:
            out[key] = (pue, None, "Google data center efficiency page, Q4 2025 TTM")
    return out


def build():
    params = {r["parameter"]: r for r in read(DATA / "parameters.csv")}
    loss = float(params["grid_gross_loss"]["value"])
    rung3 = float(params["grid_ci_rung3"]["value"])
    egrid = {r["SUBRGN"]: r for r in read(REG / "sources" / "egrid2024-srl24.csv")}
    ember = {r["ISO3"]: r for r in read(REG / "sources" / "ember-2024.csv")}
    zones = {r["zone_id"]: r for r in read(REG / "sources" / "caiwc-zones.csv")}
    share = float({r["parameter"]: r for r in read(REG / "sources" / "caiwc-parameters.csv")}
                  ["consumption_share_onsite"]["value"])
    site = pue_wue()

    # The national row must reproduce the published rung-3 default, or the method has drifted.
    gen, up = egrid_lifecycle(egrid["US"])
    expected = (float(params["grid_ci_rung3_generation"]["value"]), float(params["grid_ci_rung3_upstream"]["value"]))
    if (round(gen), round(up)) != expected or round((gen + up) / (1 - loss)) != rung3:
        raise SystemExit(f"eGRID US row gives {gen:.1f} + {up:.1f}, not the rung-3 components {expected}")

    rows = []
    for m in read(REG / "regions.csv"):
        if m["country"] == "US":
            gen, up = egrid_lifecycle(egrid[m["egrid_subregion"]])
            base = gen + up
            source = f"eGRID2024 {m['egrid_subregion']}: generation {gen:.1f} + upstream {up:.1f}"
        elif m["grid_zone"] == "CA-QC":
            base = quebec_lifecycle()
            source = f"Québec: NIR 2024 generation by source x Ember Canadian lifecycle intensities = {base:.1f}"
        else:
            e = ember[ISO3[m["country"]]]
            base = float(e["Intensity_gCO2e_per_kWh"])
            source = f"Ember Yearly Electricity Data, {e['Area']}: lifecycle {base}"
        sites = btm_operating_sites(m["host_provider"], m["grid_zone"])
        row = dict.fromkeys(COLUMNS, "")
        row.update({
            "regional_CAIEC_version": REVISED_IN,
            "data_center_region": m["region"],
            "grid_zone": m["grid_zone"],
            "onsite_gas_documented": "TRUE" if sites else "FALSE",
            "grid_ci_lb_gco2e_per_kwh": round(base / (1 - loss)),
            "grid_ci_rung": 1,
            "source": f"Grid: {source} (2024 data)",
        })
        notes = [btm_source(i, m["host_provider"]) for i in sites]
        if m["pue_ref"]:
            pue, wue, where = site[m["pue_ref"]]
            row.update({"pue": f"{pue:.2f}", "pue_rung": 1})
            note = f"PUE {pue:.2f}"
            if wue is not None:
                row.update({"wue_site_l_per_kwh_it": f"{wue * share:.3f}", "wue_rung": 1})
                note += f", WUE {wue:.2f} withdrawn x {share} = {wue * share:.3f} consumed"
            notes.append(f"{note}: {where}")
        z = zones.get(m["grid_zone"])
        if z:
            row.update({"ewif_l_per_kwh": z["consumption_based"], "ewif_rung": 1})
            notes.append(f"EWIF {z['consumption_based']}: CAIWC regional factor, {z['zone']} (Electricity Maps 2025)")
        if row["wue_site_l_per_kwh_it"] or row["ewif_l_per_kwh"]:
            row["regional_CAIWC_version"] = WATER_REVISED_IN
        if notes:
            row["source"] += "; " + "; ".join(notes)
        rows.append(row)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue(), rows


SCOPES = {"region", "global"}


def check_inference_scope():
    """data/regions/inference-scope.csv: how each platform setup bounds where inference runs."""
    rows = read(REG / "inference-scope.csv")
    for i, r in enumerate(rows, start=2):
        scopes = [s.strip() for s in r["inference_scope"].replace(" or ", ",").split(",") if s.strip()]
        bad = [s for s in scopes if s not in SCOPES and not s.startswith("geo:")]
        if bad:
            raise SystemExit(f"inference-scope.csv line {i}: unknown inference_scope {bad}")
        if r["inference_scope"] and not (r["source_url"].startswith("https://") and r["checked"]):
            raise SystemExit(f"inference-scope.csv line {i}: a rule needs a source_url and a checked date")
    return len(rows)


def main(argv):
    n_scope = check_inference_scope()
    text, rows = build()
    if argv[1:] == ["check"]:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            raise SystemExit("data/regional-grid.csv is stale: run python scripts/regions.py")
        print(f"OK: {len(rows)} regions, data/regional-grid.csv is current; {n_scope} inference-scope rules")
        return
    OUT.write_text(text, encoding="utf-8")
    for r in rows:
        gas = r["onsite_gas_documented"] == "TRUE"
        print(f"{r['data_center_region']:32} {r['grid_ci_lb_gco2e_per_kwh']:>4} g/kWh  PUE {r['pue'] or '-':>4}"
              f"  WUE {r['wue_site_l_per_kwh_it'] or '-':>5}  EWIF {r['ewif_l_per_kwh'] or '-':>4}"
              + ("  on-site gas: provider gas factor for carbon" if gas else ""))


if __name__ == "__main__":
    main(sys.argv)

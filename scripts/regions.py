"""Regional grid factors (data/regions/): build data/regional-grid.csv and check it.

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
# The licensee format (cleer-license spec §4.5). Blank PUE, water and market-based fields fall
# back to the provider table; market-based then equals location-based.
COLUMNS = ["regional_CAIEC_version", "regional_CAIWC_version", "data_center_region", "grid_zone",
           "onsite_gas_documented", "grid_ci_lb_gco2e_per_kwh", "grid_ci_mb_gco2e_per_kwh", "grid_ci_rung",
           "pue", "pue_rung", "wue_site_l_per_kwh_it", "wue_rung", "ewif_l_per_kwh", "ewif_rung",
           "aware_cf_onsite", "aware_cf_generation", "source"]
# CAIEC version in which the regional values were last revised. Change it only when a value changes.
REVISED_IN = "CAIEC-1226"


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


def build():
    params = {r["parameter"]: r for r in read(DATA / "parameters.csv")}
    loss = float(params["grid_gross_loss"]["value"])
    rung3 = float(params["grid_ci_rung3"]["value"])
    egrid = {r["SUBRGN"]: r for r in read(REG / "sources" / "egrid2024-srl24.csv")}
    ember = {r["ISO3"]: r for r in read(REG / "sources" / "ember-2024.csv")}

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
        else:
            e = ember[ISO3[m["country"]]]
            base = float(e["Intensity_gCO2e_per_kWh"])
            source = f"Ember Yearly Electricity Data, {e['Area']}: lifecycle {base}"
        sites = btm_operating_sites(m["host_provider"], m["grid_zone"])
        if sites:
            source += f"; behind-the-meter gas operating in zone: {', '.join(sites)}"
        row = dict.fromkeys(COLUMNS, "")
        row.update({
            "regional_CAIEC_version": REVISED_IN,
            "data_center_region": m["region"],
            "grid_zone": m["grid_zone"],
            "onsite_gas_documented": "TRUE" if sites else "FALSE",
            "grid_ci_lb_gco2e_per_kwh": round(base / (1 - loss)),
            "grid_ci_rung": 1,
            "source": f"{source} (2024 data)",
        })
        rows.append(row)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue(), rows


def main(argv):
    text, rows = build()
    if argv[1:] == ["check"]:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            raise SystemExit("data/regional-grid.csv is stale: run python scripts/regions.py")
        print(f"OK: {len(rows)} regions, data/regional-grid.csv is current")
        return
    OUT.write_text(text, encoding="utf-8")
    for r in rows:
        gas = r["onsite_gas_documented"] == "TRUE"
        print(f"{r['data_center_region']:32} {r['grid_ci_lb_gco2e_per_kwh']:>4} g/kWh"
              + ("  on-site gas documented: provider gas factor applies" if gas else ""))


if __name__ == "__main__":
    main(sys.argv)

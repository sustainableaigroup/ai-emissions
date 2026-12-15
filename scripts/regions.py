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
COLUMNS = ["region", "grid_ci_gco2e_per_kwh", "grid_ci_rung", "regional_grid_ci_gco2e_per_kwh",
           "btm_sites_in_zone", "country", "egrid_subregion", "grid_zone", "source", "data_year"]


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
    rung3, rung4 = float(params["grid_ci_rung3"]["value"]), float(params["grid_ci_rung4"]["value"])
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
        regional = round(base / (1 - loss))
        sites = btm_operating_sites(m["host_provider"], m["grid_zone"])
        rows.append({
            "region": m["region"],
            "grid_ci_gco2e_per_kwh": round(rung4) if sites else regional,
            "grid_ci_rung": 4 if sites else 1,
            "regional_grid_ci_gco2e_per_kwh": regional,
            "btm_sites_in_zone": ";".join(sites),
            "country": m["country"],
            "egrid_subregion": m["egrid_subregion"],
            "grid_zone": m["grid_zone"],
            "source": source,
            "data_year": "2024",
        })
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
        print(f"{r['region']:32} rung {r['grid_ci_rung']}  {r['grid_ci_gco2e_per_kwh']:>4} g/kWh"
              + (f"  (regional {r['regional_grid_ci_gco2e_per_kwh']}; behind-the-meter: {r['btm_sites_in_zone']})"
                 if r["btm_sites_in_zone"] else ""))


if __name__ == "__main__":
    main(sys.argv)

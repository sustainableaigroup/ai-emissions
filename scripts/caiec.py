#!/usr/bin/env python3
"""CAIEC data tables: checks, calculations and change effects.

    python scripts/caiec.py               # recalculate, write data/results.csv, run the checks
    python scripts/caiec.py check         # the same without writing; fails if results.csv is stale (CI)
    python scripts/caiec.py compare REF   # effect of every data change since REF on F.4 and §10.2
    python scripts/caiec.py review REF    # report sections and data rows to review since REF

The tables in data/ hold every value the calculation uses. Each row names the
report sections (by their {#id}) where the value is set out or quoted. The
first section listed is where the value is defined, and its text must show the
value as written in `shown_as`. A change to any listed section, or to the row,
means the other needs reviewing: `review` lists both.

Standard library only. Python 3.9 or later.
"""
import copy
import csv
import io
import os
import re
import subprocess
import sys
from decimal import ROUND_HALF_UP, Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLES = {
    "parameters": "data/parameters.csv",
    "providers": "data/providers.csv",
    "btm": "data/btm-technologies.csv",
    "examples": "data/examples.csv",
    "scenarios": "data/scenarios.csv",
}
KEYS = {"parameters": "parameter", "providers": "provider", "btm": "technology",
        "examples": ("example", "provider"), "scenarios": "scenario"}
RESULTS = "data/results.csv"
MINUS = "−"
HOURS = 8760
BTM_TOLERANCE_G = 5       # blend of the rounded technology factors vs the published rung-4 factor


# ---------------------------------------------------------------------------
# Reading

def read(path, ref=None):
    """A file from the working tree, or from a git ref. None if it does not exist there."""
    if ref is None:
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            return None
        with open(full, encoding="utf-8") as f:
            return f.read()
    r = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def load(ref=None):
    d = {}
    for name, path in TABLES.items():
        text = read(path, ref)
        if text is None:
            if ref is None:
                raise SystemExit(f"{path} is missing.")
            return None
        d[name] = list(csv.DictReader(io.StringIO(text)))
    d["P"] = {r["parameter"]: float(r["value"]) for r in d["parameters"]}
    d["prov"] = {r["provider"]: r for r in d["providers"]}
    return d


HEADING = re.compile(r"^#{1,6}\s+.*?\{#([^\s}]+)[^}]*\}\s*$")


def report_sections(ref=None):
    """Each section's own text (to the next heading of any level), keyed by its {#id}."""
    text = read("index.qmd", ref) or ""
    text = text.replace("{{< include _changelog.qmd >}}", read("_changelog.qmd", ref) or "")
    out, cur, buf = {}, None, []
    for line in text.splitlines():
        m = HEADING.match(line)
        if m:
            if cur:
                out[cur] = "\n".join(buf)
            cur, buf = m.group(1), []
        elif cur:
            buf.append(line)
    if cur:
        out[cur] = "\n".join(buf)
    return out


def row_sections(row):
    return [s.strip() for s in (row.get("sections") or row.get("section") or "").split(";") if s.strip()]


def row_key(name, row):
    k = KEYS[name]
    return " / ".join(row[c] for c in k) if isinstance(k, tuple) else row[k]


# ---------------------------------------------------------------------------
# Calculation (report §10.1)

def embodied_derived(P, hw):
    """Embodied intensity in gCO2e per kWh of accelerator energy (§7.3), and machine embodied carbon M."""
    if hw == "gpu-served":
        M = P["gpu_baseboard_kgco2e"] / (1 - P["gpu_host_share"]) * P["gpu_distribution_uplift"]
        kw = P["gpu_tray_tdp_kw"] * P["gpu_avg_power_share"]
    else:
        M = P["tpu_machine_kgco2e"]
        kw = P["tpu_chips_per_machine"] * P["tpu_chip_power_w"] / 1000
    return M / (P["service_life_years"] * HOURS * kw) * 1000, M


def factors(P, prov, hw, grid_rung=None, central=None):
    """Factor set for one provider row. With `central`, the adopted embodied intensity is scaled
    by the change in its derivation, so scenarios on derivation inputs flow through."""
    gpu = hw == "gpu-served"
    h = P["host_uplift_gpu" if gpu else "host_uplift_tpu"]
    n = P["dc_networking_uplift"]
    rung = int(grid_rung or prov["grid_ci_rung"])
    if f"grid_ci_rung{rung}" not in P:
        raise SystemExit(f"No grid_ci_rung{rung} in parameters.csv (provider {prov['provider']}).")
    emb = P["embodied_gco2e_per_kwh_gpu" if gpu else "embodied_gco2e_per_kwh_tpu"]
    if central is not None:
        emb *= embodied_derived(P, hw)[0] / embodied_derived(central, hw)[0]
    return {
        "serve": h * P["idle_uplift"] * P["pue"] * n,
        "dev": h * P["dev_idle_uplift"] * P["pue"] * n,
        "ci": P[f"grid_ci_rung{rung}"] / 1000,          # kgCO2e/kWh = tCO2e/MWh
        "kc": P["construction_gco2e_per_kwh"] / 1000,
        "emb": emb / 1000,
        "d": float(prov["dev_ratio"]) if prov.get("dev_ratio") else P["dev_ratio"],   # blank = sector default
    }


def footprint(e_acc, f):
    """Steps 1-7 of §10.1 for serving accelerator energy e_acc (MWh). Results in MWh and tCO2e."""
    e_dev = f["d"] * e_acc
    fac_s, fac_d = e_acc * f["serve"], e_dev * f["dev"]
    serving = fac_s * (f["ci"] + f["kc"]) + e_acc * f["emb"]
    development = fac_d * (f["ci"] + f["kc"]) + e_dev * f["emb"]
    return {
        "development_energy_mwh": e_dev,
        "facility_energy_mwh": fac_s + fac_d,
        "operational_t": (fac_s + fac_d) * f["ci"],
        "construction_t": (fac_s + fac_d) * f["kc"],
        "embodied_t": (e_acc + e_dev) * f["emb"],
        "inventory_t": serving + development,
        "development_t": development,
        "inference_t": serving,
    }


def example(d, name, P=None, central=None):
    """Sum of footprints over the rows of one example inventory."""
    P = d["P"] if P is None else P
    prov = d.get("prov_override") or d["prov"]
    total, by_hw = {}, {}
    for r in d["examples"]:
        if r["example"] != name:
            continue
        f = factors(P, prov[r["provider"]], r["hardware_class"], r["grid_ci_rung"] or None, central)
        fp = footprint(float(r["serving_accelerator_mwh"]), f)
        by_hw[r["hardware_class"]] = fp
        for k, v in fp.items():
            total[k] = total.get(k, 0) + v
    if not total:
        raise SystemExit(f"No rows for example {name} in examples.csv.")
    return total, by_hw


def serving_chain_gpu(P):
    return P["host_uplift_gpu"] * P["idle_uplift"] * P["pue"] * P["dc_networking_uplift"]


# ---------------------------------------------------------------------------
# Behind-the-meter gas generation (report §6.4). A reconstruction of the
# calculation workbook from the method the report sets out. The published
# central factor (grid_ci_rung4) is the reference; the model supplies the
# technology factors and the change in the central factor under each
# sensitivity, so every §6.4 value comes from one set of inputs.

LB = 0.45359237           # kg per lb
KWH_BTU = 3412.14         # Btu per kWh


def btm_shares(d):
    return {r["key"]: float(r["share"]) for r in d["btm"]}


def btm_lhv(d):
    return {r["key"]: float(r["lhv_efficiency"]) for r in d["btm"] if r["lhv_efficiency"]}


def btm_generator(P, kind, hhv_eff, leakage=None, gwp_ch4=None, gwp_ch4_combustion=None, other=None):
    """gCO2e per kWh generated, for one generator: combustion CO2, combustion CH4 and N2O (engine slip
    for reciprocating engines), upstream methane leakage and other upstream emissions."""
    fuel = KWH_BTU / hhv_eff / 1e6                                     # MMBtu (HHV) per kWh
    leakage = P["methane_leakage_rate"] if leakage is None else leakage
    gwp_f = P["gwp100_ch4"] if gwp_ch4 is None else gwp_ch4
    gwp_c = P["gwp100_ch4_combustion"] if gwp_ch4_combustion is None else gwp_ch4_combustion
    if kind == "rc":
        ch4 = P["engine_slip_ch4_lb_per_mmbtu"] * P["btm_engine_slip_multiplier"]
        n2o = 0.0
    elif kind in ("sc", "cc", "turbine"):
        ch4, n2o = P["turbine_ch4_lb_per_mmbtu"], P["turbine_n2o_lb_per_mmbtu"]
    else:                                                               # fuel cells: no combustion
        ch4 = n2o = 0.0
    upstream_ch4 = P["gas_ch4_kg_per_mmbtu"] * leakage / (1 - leakage)
    other = btm_other_upstream(P) if other is None else other
    kg = fuel * (P["combustion_co2_kg_per_mmbtu"] + ch4 * LB * gwp_c + n2o * LB * P["gwp100_n2o"]
                 + upstream_ch4 * gwp_f + other)
    return kg * 1000


def btm_other_upstream(P):
    """Other upstream supply-chain emissions, kgCO2e per MMBtu, calibrated so that a combustion turbine
    at the calibration efficiency and leakage reproduces the harmonized lifecycle median. The calibration
    keeps the GWP it was set with (btm_calibration_gwp_ch4)."""
    g = P["btm_calibration_gwp_ch4"]
    without = btm_generator(P, "turbine", P["btm_calibration_hhv_efficiency"], P["btm_calibration_leakage"],
                            g, g, other=0.0)
    fuel = KWH_BTU / P["btm_calibration_hhv_efficiency"] / 1e6
    return (P["btm_calibration_target_gco2e_per_kwh"] - without) / 1000 / fuel


def btm_technology(P, d, key):
    hhv = btm_lhv(d)[key] * P["btm_lhv_to_hhv"] * P["btm_efficiency_factor"]
    return btm_generator(P, key, hhv)


def btm_fleet(P, d, shares=None):
    """Share-weighted fleet factor, gCO2e/kWh. 'other' capacity takes the fleet average."""
    shares = shares or btm_shares(d)
    named = {k: s for k, s in shares.items() if k != "other" and s}
    return sum(s * btm_technology(P, d, k) for k, s in named.items()) / sum(named.values())


# ---------------------------------------------------------------------------
# Formatting

def rnd(x, places):
    q = Decimal(1).scaleb(-places)
    return Decimal(repr(round(x, 10))).quantize(q, rounding=ROUND_HALF_UP)


def fmt(x, places, prefix="", suffix="", thousands=False):
    v = rnd(x, places)
    s = f"{v:,}" if thousands else f"{v}"
    return prefix + s.replace("-", MINUS) + suffix


def published_number(text):
    """Signed number and its decimal places from a published string such as '−4.5%' or '164 g/kWh'."""
    m = re.search(r"([+\-−]?)(\d[\d,]*(?:\.(\d+))?)", text)
    if not m:
        return None, 0
    v = float(m.group(2).replace(",", ""))
    return (-v if m.group(1) in ("-", MINUS) else v), len(m.group(3) or "")


# ---------------------------------------------------------------------------
# Results written to data/results.csv

def results(d):
    P, prov = d["P"], d["prov"]
    rows = []

    def add(name, value, places, section="", shown_prefix="", shown_suffix="", thousands=False, in_text=True):
        rows.append({"result": name, "value": f"{value:.6f}".rstrip("0").rstrip("."),
                     "shown": fmt(value, places, shown_prefix, shown_suffix, thousands),
                     "section": section, "in_text": "yes" if in_text and section else "no"})

    g = factors(P, prov["default"], "gpu-served")
    t = factors(P, prov["google"], "tpu-served")
    add("serving_uplift_gpu", g["serve"], 2, "adopted-factors-1", "×")
    add("serving_uplift_tpu", t["serve"], 2, "adopted-factors-1", "×")
    add("development_uplift_gpu", g["dev"], 2, "application-in-the-calculation", "=")
    add("development_uplift_tpu", t["dev"], 2, in_text=False)
    for hw, short in (("gpu-served", "gpu"), ("tpu-served", "tpu")):
        intensity, M = embodied_derived(P, hw)
        add(f"embodied_machine_kgco2e_{short}", M, 0, "amortization", thousands=True, in_text=False)
        add(f"embodied_derived_gco2e_per_kwh_{short}", intensity, 0, "amortization", in_text=False)

    if "btm_lhv_to_hhv" in P:
        for r in d["btm"]:
            if r["key"] != "other":
                add(f"btm_factor_kgco2e_per_kwh_{r['key']}", btm_technology(P, d, r["key"]) / 1000, 3,
                    "behind-the-meter-generation", in_text=False)
        add("btm_fleet_model_gco2e_per_kwh", btm_fleet(P, d), 1, "behind-the-meter-generation", in_text=False)
        add("btm_other_upstream_kgco2e_per_mmbtu", btm_other_upstream(P), 3, in_text=False)
        cal = btm_generator(P, "turbine", P["btm_calibration_hhv_efficiency"], P["btm_calibration_leakage"])
        add("btm_reference_turbine_at_calibration_gco2e_per_kwh", cal, 0, "behind-the-meter-generation",
            "", " gCO₂e/kWh")

    we, _ = example(d, "worked-example")
    sec = "worked-example"
    add("worked_example_development_energy_mwh", we["development_energy_mwh"], 1, sec, "", " MWh")
    add("worked_example_facility_energy_mwh", we["facility_energy_mwh"], 1, sec, "", " MWh")
    add("worked_example_operational_t", we["operational_t"], 1, sec, "", " tCO₂e")
    add("worked_example_construction_t", we["construction_t"], 1, sec, "", " tCO₂e")
    add("worked_example_embodied_t", we["embodied_t"], 1, sec, "", " tCO₂e")
    add("worked_example_inventory_t", we["inventory_t"], 1, sec, "", " tCO₂e")
    add("worked_example_development_t", we["development_t"], 1, sec, "", " tCO₂e")
    add("worked_example_inference_t", we["inference_t"], 1, sec, "", " tCO₂e")
    add("worked_example_inventory_to_inference", we["inventory_t"] / we["inference_t"], 2, sec)
    add("worked_example_development_share_pct", 100 * we["development_t"] / we["inventory_t"], 0, sec, "", "%")

    f4, f4_hw = example(d, "reference-inventory")
    sec = "f.4-reference-inventory"
    for hw, fp in sorted(f4_hw.items()):
        short = hw.split("-")[0]
        for k in ("inventory_t", "inference_t", "development_t"):
            add(f"reference_inventory_{short}_{k}", fp[k], 1, sec, in_text=False)
    for k in ("inventory_t", "inference_t", "development_t"):
        add(f"reference_inventory_{k}", f4[k], 1, sec)
    return rows


def results_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["result", "value", "shown", "section", "in_text"], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Scenarios

def apply_changes(d, changes):
    """Parameters and technology shares with a scenario's changes applied.
    `name=value` sets a parameter; `share.<key>=value` sets a behind-the-meter technology share."""
    P2, shares = dict(d["P"]), btm_shares(d)
    for part in filter(None, (c.strip() for c in changes.split(";"))):
        k, v = (x.strip() for x in part.split("="))
        if k.startswith("share."):
            if k[6:] not in shares:
                raise SystemExit(f"Scenario changes an unknown technology share: {k}")
            shares[k[6:]] = float(v)
        elif k in P2:
            P2[k] = float(v)
        else:
            raise SystemExit(f"Scenario changes an unknown parameter: {k}")
    return P2, shares


def scenario_value(d, s):
    """(computed value, is_percent_change) for a scenario, or (None, False) if it is recorded only."""
    P, m = d["P"], s["measure"]
    if not s["changes"]:
        return None, False
    S, shares = apply_changes(d, "" if s["changes"] == "-" else s["changes"])   # "-": the central inputs
    if m == "serving_chain_gpu_change":
        return 100 * (serving_chain_gpu(S) / serving_chain_gpu(P) - 1), True
    if m in ("worked_example_inventory_change", "reference_inventory_change"):
        name = "worked-example" if m.startswith("worked") else "reference-inventory"
        d2 = dict(d, prov={k: dict(v, dev_ratio="") if "dev_ratio" in s["changes"] else v for k, v in d["prov"].items()})
        base = example(d, name)[0]["inventory_t"]
        return 100 * (example(d2, name, S, central=P)[0]["inventory_t"] / base - 1), True
    if m in ("embodied_gpu", "embodied_tpu"):
        return embodied_derived(S, m.replace("embodied_", "") + "-served")[0], False
    if m == "embodied_gpu_change":
        return 100 * (embodied_derived(S, "gpu-served")[0] / embodied_derived(P, "gpu-served")[0] - 1), True
    if m == "grid_rung3_change":    # grid factor rebuilt from its components and loss rate
        rebuilt = lambda X: (X["grid_ci_rung3_generation"] + X["grid_ci_rung3_upstream"]) / (1 - X.get("grid_gross_loss", 0))
        return 100 * (rebuilt(S) / rebuilt(P) - 1), True
    if m == "btm_factor":           # kgCO2e/kWh: the published central plus the modelled change
        return (P["grid_ci_rung4"] + btm_fleet(S, d, shares) - btm_fleet(P, d)) / 1000, False
    if m == "btm_reference_turbine":
        return btm_generator(S, "turbine", S["btm_calibration_hhv_efficiency"]) / 1000, False
    raise SystemExit(f"Unknown scenario measure: {m}")


# ---------------------------------------------------------------------------
# Checks

def run_checks(d, secs, rows):
    fails, warns = [], []
    P = d["P"]

    for name in TABLES:
        for r in d[name]:
            for s in row_sections(r):
                if s not in secs:
                    fails.append(f"{TABLES[name]} {row_key(name, r)}: section #{s} is not in the report")

    for r in d["parameters"]:
        first = row_sections(r)[0] if row_sections(r) else None
        if r["shown_as"] and first in secs and r["shown_as"] not in secs[first]:
            fails.append(f"{r['parameter']} = {r['value']}: §#{first} no longer shows \"{r['shown_as']}\". "
                         "Review the value and the text together")
        if r["shown_as"]:
            # The stored value must round to the number in shown_as, allowing for the text's units
            # (kgCO2e/kWh for a factor stored in g, % for a fraction).
            want, places = published_number(r["shown_as"])
            v = float(r["value"])
            if want is not None and not any(float(rnd(c, places)) == want for c in (v, v / 1000, v * 100)):
                fails.append(f"{r['parameter']} = {r['value']} does not match its shown_as \"{r['shown_as']}\"")

    for hw, key in (("gpu-served", "embodied_gco2e_per_kwh_gpu"), ("tpu-served", "embodied_gco2e_per_kwh_tpu")):
        derived = embodied_derived(P, hw)[0]
        if rnd(derived, 0) != rnd(P[key], 0):
            fails.append(f"{key} = {P[key]:g} but its inputs give {derived:.1f} gCO2e/kWh")

    gen, up = P["grid_ci_rung3_generation"], P["grid_ci_rung3_upstream"]
    delivered = (gen + up) / (1 - P.get("grid_gross_loss", 0))
    if abs(delivered - P["grid_ci_rung3"]) > 0.5:
        fails.append(f"grid_ci_rung3 = {P['grid_ci_rung3']:g} but its components give {delivered:.1f}")

    if "btm_lhv_to_hhv" in P:
        for r in d["btm"]:
            if r["key"] == "other":
                continue
            model = btm_technology(P, d, r["key"]) / 1000
            if rnd(model, 2) != rnd(float(r["factor_kgco2e_per_kwh"]), 2):
                fails.append(f"{r['technology']}: the table shows {r['factor_kgco2e_per_kwh']} but the model "
                             f"gives {model:.3f} kgCO2e/kWh")

    shares = sum(float(r["share"]) for r in d["btm"])
    blend = 1000 * sum(float(r["share"]) * float(r["factor_kgco2e_per_kwh"]) for r in d["btm"])
    if abs(shares - 1) > 0.001:
        fails.append(f"btm-technologies.csv shares sum to {shares:.3f}, not 1")
    if abs(blend - P["grid_ci_rung4"]) > BTM_TOLERANCE_G:
        fails.append(f"Technology blend is {blend:.1f} gCO2e/kWh against grid_ci_rung4 = {P['grid_ci_rung4']:g}")

    for p in d["providers"]:
        rung = int(p["grid_ci_rung"])
        if f"grid_ci_rung{rung}" not in P:
            fails.append(f"Provider {p['provider']} is at grid rung {rung}, which has no factor in parameters.csv")

    for s in d["scenarios"]:
        if s["shown_as"] and s["section"] in secs and s["shown_as"] not in secs[s["section"]]:
            fails.append(f"Scenario {s['scenario']}: §#{s['section']} no longer shows \"{s['shown_as']}\"")
        value, pct = scenario_value(d, s)
        if value is None:
            continue
        want, places = published_number(s["shown_as"])
        got = float(rnd(value, places))
        if "approximately" in s["shown_as"] or s["shown_as"].startswith("~"):
            ok = abs(abs(value) - abs(want)) <= max(1.0, 0.1 * abs(want))
        else:
            ok = abs(got - want) < 1e-9
        if not ok:
            fails.append(f"Scenario {s['scenario']}: the report shows {s['shown_as']} but the data give "
                         f"{fmt(value, places, '+' if pct and value > 0 else '', '%' if pct else '')}")

    fig = read("assets/fig-emissions-breakdown.svg") or ""
    for r in rows:
        if r["result"].startswith("worked_example_") and r["result"].endswith("_t") and r["shown"].split(" ")[0] not in fig:
            fails.append(f"Figure 2 (assets/fig-emissions-breakdown.svg) does not show {r['result']} = {r['shown']}")
    for r in rows:
        if r["in_text"] == "yes" and r["shown"] not in secs.get(r["section"], ""):
            warns.append(f"{r['result']}: §#{r['section']} does not show \"{r['shown']}\" "
                         f"(unrounded {r['value']})")
    return fails, warns


# ---------------------------------------------------------------------------
# Commands

def cmd_build(write):
    d = load()
    secs = report_sections()
    rows = results(d)
    text = results_csv(rows)
    fails, warns = run_checks(d, secs, rows)
    path = os.path.join(ROOT, RESULTS)
    if write:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    else:
        current = read(RESULTS)
        if current != text:
            fails.append(f"{RESULTS} is out of date: run `python scripts/caiec.py` and commit it")

    n = {k: len(d[k]) for k in TABLES}
    print(f"Data tables: {n['parameters']} parameters, {n['providers']} providers, {n['btm']} technologies, "
          f"{n['scenarios']} scenarios. Results: {len(rows)}.")
    for w in warns:
        print(f"WARN  {w}")
    for f in fails:
        print(f"FAIL  {f}")
    if not fails:
        print("All checks pass." + (f" {len(warns)} warning(s)." if warns else ""))
    return 1 if fails else 0


def pct(new, old):
    return fmt(100 * (new / old - 1), 2, "+" if new > old else "", "%") if old else "n/a"


def cmd_compare(ref):
    base, cur = load(ref), load()
    if base is None:
        raise SystemExit(f"{ref} has no data tables to compare with.")
    print(f"## Effect of data changes since {ref}\n")
    print("| Measure | Before | After | Change |\n| --- | ---: | ---: | ---: |")
    for ex, label in (("reference-inventory", "F.4"), ("worked-example", "§10.2")):
        b, c = example(base, ex)[0], example(cur, ex)[0]
        for k, name in (("inventory_t", "inventory"), ("inference_t", "inference"), ("development_t", "development")):
            print(f"| {label} {name} (tCO₂e) | {b[k]:.1f} | {c[k]:.1f} | {pct(c[k], b[k])} |")

    print("\n### Each change on its own (F.4)\n")
    print("| Change | Before → after | Inventory | Inference |\n| --- | --- | ---: | ---: |")
    f4b = example(base, "reference-inventory")[0]
    lines = 0
    for k in sorted(set(base["P"]) | set(cur["P"])):
        b, c = base["P"].get(k), cur["P"].get(k)
        if b == c:
            continue
        lines += 1
        if b is None or c is None:
            print(f"| {k} | {b} → {c} | parameter added or removed | |")
            continue
        P = dict(base["P"])
        P[k] = c
        try:
            f4 = example(base, "reference-inventory", P)[0]
            print(f"| {k} | {b:g} → {c:g} | {pct(f4['inventory_t'], f4b['inventory_t'])} | "
                  f"{pct(f4['inference_t'], f4b['inference_t'])} |")
        except SystemExit as e:
            print(f"| {k} | {b:g} → {c:g} | {e} | |")
    for name in sorted(set(base["prov"]) | set(cur["prov"])):
        pb, pc = base["prov"].get(name), cur["prov"].get(name)
        for field in ("hardware_class", "pue_rung", "grid_ci_rung", "dev_ratio", "dev_ratio_rel_sd", "dev_ratio_rung"):
            vb, vc = (pb or {}).get(field), (pc or {}).get(field)
            if vb == vc:
                continue
            lines += 1
            if pb is None or pc is None:
                print(f"| provider {name} | added or removed | | |")
                break
            d2 = copy.deepcopy(base)
            d2["prov"][name][field] = vc
            f4 = example(d2, "reference-inventory")[0]
            print(f"| {name} {field} | {vb} → {vc} | {pct(f4['inventory_t'], f4b['inventory_t'])} | "
                  f"{pct(f4['inference_t'], f4b['inference_t'])} |")
    if not lines:
        print("| No parameter or provider changes | | | |")
    print("\nDerivation inputs (embodied, grid components, technology mix) change F.4 only through the adopted "
          "values they feed; the checks make sure those adopted values are updated to match.")
    return 0


def cmd_review(ref):
    old_secs, new_secs = report_sections(ref), report_sections()
    changed = sorted(a for a in set(old_secs) | set(new_secs) if old_secs.get(a) != new_secs.get(a))
    cur, base = load(), load(ref)
    print(f"## Sections and values to review since {ref}\n")
    if not changed:
        print("No report sections changed.\n")
    else:
        print("Report sections changed, with the data rows that point to them:\n")
        for a in changed:
            hits = [f"{TABLES[n].split('/')[1]}: {row_key(n, r)}" for n in TABLES for r in cur[n] if a in row_sections(r)]
            state = "added" if a not in old_secs else "removed" if a not in new_secs else "edited"
            print(f"- #{a} ({state})" + (": " + "; ".join(hits) if hits else ": no data rows"))
        print()
    if base is None:
        print(f"{ref} has no data tables, so data changes are not listed.")
        return 0
    print("Data rows changed, with the sections to check:\n")
    found = False
    for n in TABLES:
        old = {row_key(n, r): r for r in base[n]}
        new = {row_key(n, r): r for r in cur[n]}
        for k in sorted(set(old) | set(new)):
            if old.get(k) != new.get(k):
                found = True
                r = new.get(k) or old.get(k)
                print(f"- {TABLES[n].split('/')[1]}: {k} → " + ", ".join(f"#{s}" for s in row_sections(r)))
    if not found:
        print("- None")
    return 0


def main(argv):
    if not argv:
        return cmd_build(write=True)
    if argv[0] == "check":
        return cmd_build(write=False)
    if argv[0] in ("compare", "review") and len(argv) == 2:
        return (cmd_compare if argv[0] == "compare" else cmd_review)(argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

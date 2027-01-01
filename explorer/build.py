"""Builds the behind-the-meter gas explorer into explorer/dist/.

    python explorer/build.py

Reads the register in data/btm/ and the region tables in data/, and stops if either fails its own check.
Standard library only, so the host needs nothing but Python.
"""
import csv
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DATA = REPO / "data"
DIST = HERE / "dist"
REGISTER = "https://github.com/sustainableaigroup/ai-emissions/blob/main/data/btm/QUARTERLY-CHECK.md"
EIP = "https://environmentalintegrity.org/wp-content/uploads/2026/12/EIP_Data_Center_Power_Plants_Update-12.16.26.pdf"

PHASE = {"operating": "operating", "construction": "building", "committed": "permitted", "permitted": "permitted",
         "applied": "proposed", "announced": "proposed"}
TECH = {"simple_cycle_gt": "sc", "recip_engine": "rc", "combined_cycle": "cc", "fuel_cell": "fc"}
ENDED = ("stalled", "cancelled", "retired")


def rows(path):
    with open(DATA / path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def warn(text):
    print("WARNING:", text)


# ---------------------------------------------------------------- held changes
# Vineland's corrections wait for the next CAIEC version, because the register feeds its published results
# (NEXT-VERSION.md). The explorer already shows them. Each one applies only while the register still has the
# old values, so it drops out by itself once the register is updated. This section can then be deleted.
def held_generation(gens):
    ids = {g["gen_id"]: g for g in gens}
    engines, cells = ids.get("g-vineland-gens"), ids.get("g-vineland-bloom")
    if engines and not engines["capacity_mw"]:
        engines.update(
            capacity_mw="115", checked="2026-12-31",
            notes="58 engines of 1,982 kW each, installed without an air permit. State inspectors found 51 of them "
                  "running on November 10, 2026. A state order requires 16 to be removed by January 1, 2027 and all "
                  "of them by April 16, 2027, as fuel cells take over.",
            evidence_source=engines["evidence_source"] + "; PhillyVoice",
            evidence_url=engines["evidence_url"] + "; https://www.phillyvoice.com/vineland-dataone-center-fined-violations-new-jersey/")
    if cells and cells["capacity_mw"] == "328" and cells["status"] == "operating":
        gens.insert(gens.index(cells) + 1, dict(
            cells, gen_id="g-vineland-bloom-2", name="Bloom fuel cells, full contract", status="construction",
            expected_online="", notes="328 MW is the whole contract, including the part already running."))
        cells.update(name="Bloom fuel cells, first units", capacity_mw="", expected_online="", in_total_below=True,
                     notes="Bloom said in October 2026 that the first block was ready for use. Its size is not published.")


def held_history(row, outcome, mw):
    if row["gen_id"] == "g-vineland-gens" and not row["capacity_mw"]:
        return outcome, 115.0
    if row["gen_id"] == "g-vineland-bloom" and outcome == "operating" and mw == 328:
        return "building", mw
    return outcome, mw


# ---------------------------------------------------------------- register to page data
def qualifies(g):
    return g["fuel"] == "natural_gas" and g["role"] != "unclear" and g["grid_connection"] != "dedicated_grid_connected"


def why_out(g):
    if g["status"] in ENDED:
        return g["status"]
    if g["grid_connection"] == "dedicated_grid_connected":
        return "grid"
    if g["role"] == "unclear":
        return "unclear"
    return None if g["fuel"] == "natural_gas" else "fuel"


def counts_for_company(g, site):
    return qualifies(g) and (g["status"] in ("committed", "permitted", "construction", "operating") or (
        g["status"] == "applied" and g["grid_connection"] == "off_grid"
        and site["site_status"] in ("construction", "operating")))


def public_note(text):
    """Leaves out working reminders in the register ("Confirm grid tie."), which are for the team."""
    text = re.sub(r"[,;:]? (?:so )?(?:confirm|check)\b[^.]*\.", ".", text)
    skip = re.compile(r"(Confirm|Check|Find)\b|Role decides|TCEQ draft permit 182126")
    return " ".join(x for x in re.split(r"(?<=\.) ", text) if not skip.match(x)).strip()


def evidence(row):
    return [[a, b] for a, b in zip(row["evidence_source"].split("; "), row["evidence_url"].split("; "))]


def projector(p):
    """Conic equal-area projection with the scale and offset saved by map/make-map.js."""
    a, b = (math.radians(x) for x in p["parallels"])
    n = (math.sin(a) + math.sin(b)) / 2
    c = 1 + math.sin(a) * (2 * n - math.sin(a))

    def place(lat, lon):
        r = math.sqrt(c - 2 * n * math.sin(math.radians(lat))) / n
        t = math.radians(lon - p["lon0"]) * n
        x, y = r * math.sin(t), math.sqrt(c) / n - r * math.cos(t)
        return [round(p["tx"] + p["k"] * x, 1), round(p["ty"] - p["k"] * y, 1)]
    return place


def build_sites(gens, labels):
    links, fleet = rows("btm/links.csv"), rows("btm/fleet.csv")
    out = []
    for s in rows("btm/sites.csv"):
        g = [x for x in gens if x["site_id"] == s["site_id"]]
        l = [x for x in links if x["site_id"] == s["site_id"]]
        plants = []
        for x in g:
            left_out = why_out(x)
            plant = dict(
                inc=bool(x.get("in_total_below")), name=x["name"], tech=x["technology"],
                k=TECH.get(x["technology"], "mix"), role=x["role"], grid=x["grid_connection"],
                mw=float(x["capacity_mw"]) if x["capacity_mw"] else None, status=x["status"],
                online=x["expected_online"], notes=public_note(x["notes"]), permit=x["permit_id"],
                pstatus=x["permit_status"], pdate=x["permit_date"],
                phase=None if left_out else PHASE.get(x["status"]), out=left_out)
            units = [[r["date"], int(r["units"]), float(r["capacity_mw"]) if r["capacity_mw"] else None, r["basis"]]
                     for r in fleet if r["gen_id"] == x["gen_id"]]
            if units:
                plant.update(fleet=units, cap=labels["fleet_notes"].get(x["gen_id"], ""))
            plants.append(plant)
        sources = []
        for r in g + l:
            sources += [y for y in evidence(r) if y not in sources]
        site = dict(
            id=s["site_id"], zone=s["grid_zone"], name=s["name"], place=s["locality"], region=s["admin1"],
            country=s["country"], approx="Map position approximate" in s["notes"], status=s["site_status"],
            phase=next((p for p in ("operating", "building", "permitted", "proposed")
                        if any(x["phase"] == p for x in plants)), "off"),
            committed=any(counts_for_company(x, s) for x in g), gens=plants,
            links=[dict(party=x["party"], role=x["role"], co=x["cleer_provider"], conf=x["confidence"]) for x in l],
            sources=sources, checked=max(x["checked"] for x in [s] + g + l))
        out.append((site, (float(s["lat"]), float(s["lon"])) if s["lat"] else None))
    return out


def build_leads(labels):
    text = (DATA / "btm/QUARTERLY-CHECK.md").read_text(encoding="utf-8")
    if "## Open Leads" not in text:
        sys.exit("QUARTERLY-CHECK.md has no '## Open Leads' section")
    out, places = [], labels["lead_positions"]
    for name, known, missing in re.findall(r"^\| (?!Lead|---|Non-US)(.+?) \| (.+?) \| (.+?) \|$",
                                           text.split("## Open Leads")[1], re.M):
        key = next((k for k in places if name.startswith(k)), None)
        if key is None:
            warn(f"lead '{name}' has no map position in labels.json, so it is listed but not mapped")
        sources = [list(x) for x in re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", known)]
        plain = re.sub(r" ?\(\[[^\]]+\]\([^)]+\)\)", "", known)
        if "(EIP)" in plain:
            sources.append(["EIP, December 2026", EIP])
        sources.append(["Open leads in the register", REGISTER])
        title, _, place = name.partition(", ")
        out.append((dict(id="lead-" + re.sub(r"\W+", "-", (key or title).lower()), name=title, place=place,
                         approx=True, phase="lead", known=plain, missing=missing, sources=sources),
                    places.get(key)))
    return out


def build_history():
    out, names = {}, {"stalled": "gone", "cancelled": "gone", "retired": "gone", "feeds_grid": "grid"}
    for r in rows("btm/history.csv"):
        outcome, mw = held_history(r, names.get(r["outcome"], r["outcome"]), float(r["capacity_mw"] or 0))
        out.setdefault(r["snapshot"], {})[r["gen_id"]] = [r["site_id"], outcome, mw]
    return out


def page_data():
    labels = json.loads((HERE / "labels.json").read_text(encoding="utf-8"))
    base = json.loads((HERE / "map.json").read_text(encoding="utf-8"))
    gens = rows("btm/generation.csv")
    held_generation(gens)
    sites, leads = build_sites(gens, labels), build_leads(labels)

    projection = base.pop("projection")
    main, inset = projector(projection["main"]), projector(projection["inset"])
    for item, at in sites + leads:
        if at and item.get("country", "US") in ("US", "CA"):
            item["xy"] = main(*at)
        elif at and item["country"] in ("IE", "GB"):
            item["ixy"] = inset(*at)

    sites, leads = [x for x, _ in sites], [x for x, _ in leads]
    zones = {x["zone"] for x in sites if x["phase"] != "off"}
    grid = {x["data_center_region"]: x for x in rows("regional-grid.csv")}
    regions, every = [], []
    for x in rows("regions/regions.csv"):
        key, gas = x["region"], grid[x["region"]]["onsite_gas_documented"] == "TRUE"
        every.append(dict(id=key, loc=x["location"], host=x["host_provider"], zone=x["grid_zone"], gas=gas,
                          ci=round(int(grid[key]["grid_ci_lb_gco2e_per_kwh"]) / 1000, 3)))
        if x["grid_zone"] in zones:
            if key not in labels["regions"]:
                warn(f"region '{key}' has no display name in labels.json")
            name, place = labels["regions"].get(key, (key, x["location"]))
            regions.append(dict(id=key, name=name, loc=place, host=x["host_provider"], zone=x["grid_zone"], gas=gas))

    return dict(
        base, hist=build_history(), sites=sites, leads=leads,
        ci={x["key"]: float(x["factor_kgco2e_per_kwh"]) for x in rows("btm-technologies.csv")},
        more=labels["regions_without_a_row"], regions=regions, allreg=every,
        updated=max(x["checked"] for x in rows("btm/sites.csv") + gens + rows("btm/links.csv") + rows("btm/fleet.csv")))


def main():
    for command in (["btm.py"], ["regions.py", "check"]):
        run = subprocess.run([sys.executable, str(REPO / "scripts" / command[0]), *command[1:]],
                             cwd=REPO, capture_output=True, text=True)
        if run.returncode:
            sys.exit(f"{' '.join(command)} failed, so nothing was built.\n{run.stdout}{run.stderr}")

    data = page_data()
    page = (HERE / "template.html").read_text(encoding="utf-8")
    for mark, value in (("/*LOGO*/", (HERE / "static/logo.svg").read_text(encoding="utf-8")),
                        ("/*DATA*/", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))):
        if page.count(mark) != 1:
            sys.exit(f"template.html should contain {mark} once")
        page = page.replace(mark, value)

    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(HERE / "static", DIST)
    (DIST / "index.html").write_text(page, encoding="utf-8")
    print(f"Built {DIST.relative_to(REPO)}: {len(data['sites'])} sites, {len(data['leads'])} leads, "
          f"updated {data['updated']}, page {len(page.encode()) // 1024} KB")


if __name__ == "__main__":
    main()

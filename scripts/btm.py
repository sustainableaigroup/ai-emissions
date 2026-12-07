"""Behind-the-meter gas evidence register (data/btm/): checks and provider summary.

    python scripts/btm.py            # check the three tables and print the provider summary
    python scripts/btm.py --region   # also list operating qualifying sites by grid zone and provider

The rules are set out in data/btm/README.md. Standard library only.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "data" / "btm"

VOCAB = {
    ("sites", "site_type"): {"ai_campus", "hyperscale_campus", "neocloud_campus", "colocation"},
    ("sites", "site_status"): {"", "planned", "construction", "operating", "stalled", "cancelled"},
    ("generation", "fuel"): {"natural_gas", "unknown"},
    ("generation", "role"): {"primary", "bridging", "firming", "backup", "unclear"},
    ("generation", "permit_status"): {"", "applied", "draft_issued", "final_issued", "withdrawn", "void"},
    ("generation", "grid_connection"): {"off_grid", "behind_meter_grid_tied", "dedicated_grid_connected", "unknown"},
    ("generation", "status"): {"announced", "applied", "committed", "permitted", "construction", "operating",
                               "stalled", "cancelled", "retired"},
    ("links", "party_type"): {"ai_lab", "hyperscaler", "neocloud", "colocation", "developer", "power_provider"},
    ("links", "role"): {"operator", "tenant", "end_user", "developer", "power_provider", "financier"},
    ("links", "confidence"): {"confirmed", "reported", "speculative"},
}
COMMITTED = {"committed", "permitted", "construction", "operating"}
USER_ROLES = {"operator", "tenant", "end_user"}


def load(name):
    with open(DIR / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def qualifies(g):
    """Gas generation that serves the site's load and is not a grid plant."""
    return (g["fuel"] == "natural_gas" and g["role"] in ("primary", "bridging", "firming")
            and g["grid_connection"] != "dedicated_grid_connected")


def committed(g, site_status):
    """Provider test. An off-grid plant at the applied stage counts once its site is being built or running,
    because the buildings it would power have no other planned supply."""
    if not qualifies(g):
        return False
    if g["status"] in COMMITTED:
        return True
    return (g["status"] == "applied" and g["grid_connection"] == "off_grid"
            and site_status.get(g["site_id"]) in ("construction", "operating"))


def operating(g):
    """Region test: only generation running today."""
    return qualifies(g) and g["status"] == "operating"


def main():
    sites, gens, links = load("sites"), load("generation"), load("links")
    fails = []

    for table, rows in (("sites", sites), ("generation", gens), ("links", links)):
        for (t, col), allowed in VOCAB.items():
            if t != table:
                continue
            for r in rows:
                if r[col] not in allowed:
                    fails.append(f"{table}: {col} '{r[col]}' not in the vocabulary")
        for r in rows:
            if not r.get("checked"):
                fails.append(f"{table}: a row has no checked date ({r.get('site_id')})")
            if table == "generation" and r["permit_status"] and not r["permit_date"]:
                fails.append(f"generation: permit_status without permit_date ({r['gen_id']})")
            if table != "sites" and len(r["evidence_url"].split("; ")) != len(r["evidence_source"].split("; ")):
                fails.append(f"{table}: evidence_source and evidence_url counts differ ({r['site_id']})")

    site_ids = [s["site_id"] for s in sites]
    if len(site_ids) != len(set(site_ids)):
        fails.append("sites: duplicate site_id")
    gen_ids = [g["gen_id"] for g in gens]
    if len(gen_ids) != len(set(gen_ids)):
        fails.append("generation: duplicate gen_id")
    for t, rows in (("generation", gens), ("links", links)):
        for r in rows:
            if r["site_id"] not in site_ids:
                fails.append(f"{t}: unknown site_id {r['site_id']}")

    status = {s["site_id"]: s["site_status"] for s in sites}
    zone = {s["site_id"]: s["grid_zone"] for s in sites}
    site_committed = {g["site_id"] for g in gens if committed(g, status)}
    site_operating = {g["site_id"] for g in gens if operating(g)}

    summary = defaultdict(lambda: [set(), set(), 0])
    for l in links:
        p = l["cleer_provider"]
        if not p:
            continue
        s = summary[p]
        if l["confidence"] == "reported":
            s[2] += 1
        if l["confidence"] == "confirmed" and l["role"] in USER_ROLES:
            if l["site_id"] in site_committed:
                s[0].add(l["site_id"])
            if l["site_id"] in site_operating:
                s[1].add(l["site_id"])

    print("| Provider | Committed sites | Operating sites | Reported-only links | Rung 4 evidence |")
    print("|---|---|---|---|---|")
    for p in sorted(summary):
        c, o, rep = summary[p]
        verdict = "Supported" if c else "Gap: no committed site cited"
        print(f"| {p} | {len(c)} | {len(o)} | {rep} | {verdict} |")

    if "--region" in sys.argv:
        print("\n| Grid zone | Provider | Operating site |")
        print("|---|---|---|")
        for l in sorted(links, key=lambda r: (zone[r["site_id"]], r["cleer_provider"])):
            if (l["cleer_provider"] and l["confidence"] == "confirmed" and l["role"] in USER_ROLES
                    and l["site_id"] in site_operating):
                print(f"| {zone[l['site_id']]} | {l['cleer_provider']} | {l['site_id']} |")

    if fails:
        print("\nFAIL\n" + "\n".join(f"- {f}" for f in fails))
        sys.exit(1)
    print(f"\nOK: {len(sites)} sites, {len(gens)} generation rows, {len(links)} links")


if __name__ == "__main__":
    main()

"""Behind-the-meter gas evidence register (data/btm/): checks and provider summary.

    python scripts/btm.py            # check the tables and print the provider summary
    python scripts/btm.py --region   # also list operating qualifying sites by grid zone and provider
    python scripts/btm.py snapshot   # record today's state of every plant in history.csv
    python scripts/btm.py history    # totals per snapshot and what changed between them

The rules are set out in data/btm/README.md. Standard library only.
"""
import csv
import datetime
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
    ("fleet", "basis"): {"record", "reported", "expected"},
}
COMMITTED = {"committed", "permitted", "construction", "operating"}
USER_ROLES = {"operator", "tenant", "end_user"}


def load(name):
    with open(DIR / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def qualifies(g):
    """On-site gas that can serve the site's load, whatever the operator calls it, and is not a grid plant."""
    return (g["fuel"] == "natural_gas" and g["role"] != "unclear"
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


PHASE = {"operating": "operating", "construction": "building", "committed": "permitted", "permitted": "permitted",
         "applied": "proposed", "announced": "proposed"}
OUTCOMES = ["operating", "building", "permitted", "proposed", "stalled", "cancelled", "retired", "feeds_grid",
            "unclear"]
HISTORY = ["snapshot", "gen_id", "site_id", "outcome", "capacity_mw", "technology", "providers"]


def outcome(g):
    """One label per plant: its phase if it counts, otherwise why it does not."""
    if g["status"] in ("stalled", "cancelled", "retired"):
        return g["status"]
    if g["grid_connection"] == "dedicated_grid_connected":
        return "feeds_grid"
    return PHASE[g["status"]] if qualifies(g) else "unclear"


def state(gens, links):
    """The register as history rows, without the date."""
    users = defaultdict(set)
    for l in links:
        if l["cleer_provider"] and l["confidence"] == "confirmed" and l["role"] in USER_ROLES:
            users[l["site_id"]].add(l["cleer_provider"])
    return [{"gen_id": g["gen_id"], "site_id": g["site_id"], "outcome": outcome(g), "capacity_mw": g["capacity_mw"],
             "technology": g["technology"], "providers": "; ".join(sorted(users[g["site_id"]]))} for g in gens]


def history_rows():
    return load("history") if (DIR / "history.csv").exists() else []


def by_date(rows):
    out = defaultdict(dict)
    for r in rows:
        out[r["snapshot"]][r["gen_id"]] = r
    return dict(sorted(out.items()))


def snapshot():
    """Add today's state. Running it again on the same day replaces that day's rows."""
    today = datetime.date.today().isoformat()
    rows = [r for r in history_rows() if r["snapshot"] != today]
    rows += [{"snapshot": today, **r} for r in state(load("generation"), load("links"))]
    with open(DIR / "history.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, HISTORY, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"Snapshot {today}: {sum(r['snapshot'] == today for r in rows)} plants")


def history():
    snaps = by_date(history_rows())
    print("| Snapshot | " + " | ".join(OUTCOMES) + " |\n|---" + "|---" * len(OUTCOMES) + "|")
    for date, plants in snaps.items():
        mw = defaultdict(float)
        for r in plants.values():
            mw[r["outcome"]] += float(r["capacity_mw"] or 0)
        print(f"| {date} | " + " | ".join(f"{mw[o]:,.0f}" for o in OUTCOMES) + " |")
    dates = list(snaps)
    for a, b in zip(dates, dates[1:]):
        print(f"\n{a} to {b}")
        for i in sorted(set(snaps[a]) | set(snaps[b])):
            old, new = snaps[a].get(i), snaps[b].get(i)
            if not old:
                print(f"- {i}: added ({new['outcome']}, {new['capacity_mw'] or 'size unknown'})")
            elif not new:
                print(f"- {i}: removed")
            else:
                for col in ("outcome", "capacity_mw", "providers"):
                    if old[col] != new[col]:
                        print(f"- {i}: {col} {old[col] or 'blank'} -> {new[col] or 'blank'}")


def main():
    if "snapshot" in sys.argv:
        return snapshot()
    if "history" in sys.argv:
        return history()
    sites, gens, links, fleet = load("sites"), load("generation"), load("links"), load("fleet")
    fails = []

    for table, rows in (("sites", sites), ("generation", gens), ("links", links), ("fleet", fleet)):
        for (t, col), allowed in VOCAB.items():
            if t != table:
                continue
            for r in rows:
                if r[col] not in allowed:
                    fails.append(f"{table}: {col} '{r[col]}' not in the vocabulary")
        for r in rows:
            if not r.get("checked"):
                fails.append(f"{table}: a row has no checked date ({r.get('site_id') or r.get('gen_id')})")
            if table == "generation" and r["permit_status"] and not r["permit_date"]:
                fails.append(f"generation: permit_status without permit_date ({r['gen_id']})")
            if table != "sites" and len(r["evidence_url"].split("; ")) != len(r["evidence_source"].split("; ")):
                fails.append(f"{table}: evidence_source and evidence_url counts differ ({r.get('site_id') or r['gen_id']})")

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

    for r in fleet:
        if r["gen_id"] not in gen_ids:
            fails.append(f"fleet: unknown gen_id {r['gen_id']}")

    snaps = by_date(history_rows())
    last = list(snaps.values())[-1] if snaps else {}
    if {i: {k: v for k, v in r.items() if k != "snapshot"} for i, r in last.items()} != {
            r["gen_id"]: r for r in state(gens, links)}:
        fails.append("history: the latest snapshot does not match the register; run python scripts/btm.py snapshot")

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

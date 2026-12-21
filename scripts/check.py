#!/usr/bin/env python3
"""Check the JSON-LD examples and print what the data implies.

Loads every .jsonld file in the repo as one graph, checks that every @id
reference points at a node defined somewhere, then recomputes the numbers the
schemas deliberately don't store (totals, scores, deadlines, limits).

Standard library only. Usage:
    python3 scripts/check.py [--as-of YYYY-MM-DD]
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
problems = []


def as_list(v):
    return v if isinstance(v, list) else ([] if v is None else [v])


def ref(v):
    return v.get("@id") if isinstance(v, dict) else None


def amount(node, key):
    v = node.get(key) if node else None
    return v.get("value") if isinstance(v, dict) else None


def day(s):
    return datetime.fromisoformat(s).date() if "T" in s else date.fromisoformat(s)


def usd(n):
    return f"${n:,.0f}"


def walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from walk(v)


PROSPECT = Path("salesforce/account-prospect.jsonld")
CUSTOMER = Path("salesforce/account-customer.jsonld")
STATES = {PROSPECT: ("Prospect", "Evaluation"), CUSTOMER: ("Customer - Direct", "Expansion")}
CHANGING_FIELDS = {
    "identifier", "contactPoint", "sf:type", "sf:rating", "sf:accountSource",
    "sf:accountTeam", "sf:keyContact", "saas:lifecycleStage",
    "agentInteractionStatistic", "saas:techStack",
}


class Graph:
    """Keep both account snapshots and validate a deterministic combined view."""

    def __init__(self, docs):
        self.nodes = defaultdict(dict)
        self.refs = []
        self.untyped = defaultdict(list)
        self.snapshots = {}
        self.conflicts = []
        owners = {}
        for file, (kind, stage) in STATES.items():
            records = [n for n in docs.get(file, {}).get("@graph", [])
                       if n.get("sf:type") == kind and n.get("@id")]
            if len(records) != 1 or records[0].get("saas:lifecycleStage") != stage:
                self.conflicts.append(f"{file}: expected one {kind} account in {stage}")
            else:
                self.snapshots[file] = records[0]
        ids = {n["@id"] for n in self.snapshots.values()}
        if len(ids) > 1:
            self.conflicts.append("Prospect and customer must use the same account ID")

        # Process both snapshots before extensions, independent of directory order.
        order = [PROSPECT, CUSTOMER] + sorted(set(docs) - set(STATES))
        for file in order:
            for n in walk(docs.get(file, {})):
                nid = n.get("@id")
                if nid is None:
                    for t in as_list(n.get("@type")):
                        self.untyped[t].append(n)
                elif len(n) == 1:
                    self.refs.append((file, nid))
                else:
                    node = self.nodes[nid]
                    for k, v in n.items():
                        if k in node and node[k] != v:
                            previous = owners[nid, k]
                            allowed = (previous == PROSPECT and file == CUSTOMER
                                       and n is self.snapshots.get(CUSTOMER)
                                       and nid in ids and len(ids) == 1
                                       and k in CHANGING_FIELDS)
                            if not allowed:
                                self.conflicts.append(f"{nid} {k} differs in {previous} and {file}")
                                continue
                        node[k] = v
                        owners[nid, k] = file

    def get(self, v):
        return self.nodes.get(ref(v) or v, {})

    def of_type(self, t):
        found = [n for n in self.nodes.values() if t in as_list(n.get("@type"))]
        return found + self.untyped[t]

    def name(self, v):
        n = self.get(v)
        return n.get("name") or n.get("jobTitle") or ref(v) or "?"


def check_references(g):
    missing = sorted({(str(f), i) for f, i in g.refs if i not in g.nodes})
    print(f"References: {len(g.refs)} checked, {len(missing)} unresolved")
    for f, i in missing:
        problems.append(f"unresolved @id {i} in {f}")
        print(f"  ! {i}  (in {f})")


def plan_arr(plan, seats):
    total = plan["priceSpecification"]["price"] * seats
    for addon in as_list(plan.get("addOn")):
        total += addon["priceSpecification"]["price"]
    return total


def check_pricing(g):
    print("\nPricing")
    for opp in g.of_type("sf:Opportunity"):
        if "saas:proposedPlan" in opp:
            calc = plan_arr(opp["saas:proposedPlan"], amount(opp, "saas:proposedSeats"))
            ok = calc == amount(opp, "sf:amount")
            print(f"  {opp['name']}: plan prices to {usd(calc)}, amount {usd(amount(opp, 'sf:amount'))} {'ok' if ok else 'MISMATCH'}")
            if not ok:
                problems.append(f"amount mismatch on {opp['name']}")
    for sub in g.of_type("saas:Subscription"):
        calc = plan_arr(sub["saas:plan"], amount(sub, "saas:seatsPurchased"))
        acct = g.get(sub["customer"])
        ok = calc == amount(acct, "saas:arr")
        print(f"  {acct.get('name')} subscription: {usd(calc)} a year, account ARR {usd(amount(acct, 'saas:arr'))} {'ok' if ok else 'MISMATCH'}")
        if not ok:
            problems.append(f"ARR mismatch on {acct.get('name')}")


ELEMENTS = ["metrics", "economicBuyer", "decisionCriteria", "decisionProcess",
            "paperProcess", "identifiedPain", "champion", "competition"]


def check_meddpicc(g):
    print("\nMEDDPICC")
    for opp in g.of_type("sf:Opportunity"):
        scored = {e: opp[f"meddpicc:{e}"]["meddpicc:score"] for e in ELEMENTS if f"meddpicc:{e}" in opp}
        if scored:
            print(f"  {opp['name']}: {sum(scored.values())}/{3 * len(scored)} across {len(scored)} of 8 elements")
        steps = opp.get("meddpicc:decisionProcess", {}).get("meddpicc:steps", {}).get("itemListElement", [])
        cycle = opp.get("meddpicc:paperProcess", {}).get("meddpicc:typicalCycle")
        if steps and cycle and "meddpicc:targetDate" in steps[-1]["item"]:
            verbal = day(steps[-1]["item"]["meddpicc:targetDate"])
            signed = verbal + timedelta(days=int(re.fullmatch(r"P(\d+)D", cycle).group(1)))
            slip = (signed - day(opp["sf:closeDate"])).days
            if slip > 0:
                print(f"    ! paper process ends {signed}, {slip} days after the {opp['sf:closeDate']} close date")
        history = opp.get("meddpicc:history", [])
        if history:
            totals = [sum(s[f"meddpicc:{e}"] for e in ELEMENTS) for s in history]
            first, last = history[-2], history[-1]
            drop = min(ELEMENTS, key=lambda e: last[f"meddpicc:{e}"] - first[f"meddpicc:{e}"])
            print(f"  {opp['name']}: score went {' -> '.join(map(str, totals))}; "
                  f"biggest late drop was {drop} ({first[f'meddpicc:{drop}']} -> {last[f'meddpicc:{drop}']})")


def check_icp(g):
    print("\nIdeal customer profile")
    for a in g.of_type("saas:IcpAssessment"):
        icp = g.get(a["saas:profile"])
        points = {c["@id"]: c["saas:points"] for c in icp["saas:criterion"]}
        score = sum(points[ref(c)] for c in as_list(a["saas:criterionMet"]))
        tiers = sorted(icp["saas:tierScheme"]["hasDefinedTerm"], key=lambda t: -t["saas:minScore"])
        tier = next(t["name"] for t in tiers if score >= t["saas:minScore"])
        acct = g.get(a["saas:account"])
        prospect = g.snapshots.get(PROSPECT)
        if prospect and prospect["@id"] == ref(a["saas:account"]):
            acct = prospect
        stored = acct.get("saas:icpFit", {})
        ok = amount(stored, "saas:score") == score and stored.get("saas:tier") == tier
        print(f"  {acct.get('name')}: {score}/{sum(points.values())} = {tier}; "
              f"account record says {amount(stored, 'saas:score')} / {stored.get('saas:tier')} {'ok' if ok else 'MISMATCH'}")
        if not ok:
            problems.append(f"ICP score mismatch on {acct.get('name')}")
        covered = len(as_list(a.get("saas:personaCoverage")))
        print(f"    buying committee covers {covered} of {len(icp['saas:persona'])} personas")


def check_advocacy(g, as_of):
    print("\nReference program")
    q_start = date(as_of.year, 3 * ((as_of.month - 1) // 3) + 1, 1)
    q_next = date(q_start.year + (q_start.month == 10), (q_start.month + 2) % 12 + 1, 1)
    at_limit = set()
    for acct in g.of_type("Organization"):
        adv = acct.get("saas:advocacy")
        if not adv:
            continue
        who = ref(adv["saas:advocate"])
        calls = [c for c in g.of_type("CommunicateAction") if ref(c.get("agent")) == who]
        for consent in as_list(adv["saas:consent"]):
            limit = consent.get("saas:limit")
            if not consent.get("saas:granted") or not limit:
                continue
            used = [c for c in calls if ref(c.get("saas:activity")) == ref(consent["saas:activity"])
                    and q_start <= day(c["startTime"]) < q_next]
            status = "AT LIMIT" if len(used) >= limit["value"] else "available"
            print(f"  {g.name(who)} ({acct['name']}): {len(used)} of {limit['value']} reference calls "
                  f"this quarter, {status}" + (f" until {q_next}" if status == "AT LIMIT" else ""))
            if len(used) >= limit["value"]:
                at_limit.add(who)
        opps = [g.get(c.get("about")) for c in calls]
        open_ = sum(amount(o, "sf:amount") or 0 for o in opps if o.get("sf:stageName") != "Closed Lost")
        lost = sum(amount(o, "sf:amount") or 0 for o in opps if o.get("sf:stageName") == "Closed Lost")
        print(f"    deals touched by reference calls: {usd(open_)} open, {usd(lost)} lost")
    return at_limit


def check_relationships(g, at_limit):
    print("\nWarm paths")
    for p in g.of_type("saas:IntroPath"):
        people = [ref(i["item"]) for i in p["itemListElement"]]
        flags = [f"{g.name(x)} is at the reference-call limit" for x in people[1:-1] if x in at_limit]
        mark = "recommended" if p.get("saas:recommended") else "backup"
        print(f"  {p['name']}: {len(people) - 1} hops, {p['saas:pathStrength']}, {mark}")
        for f in flags:
            print(f"    ! {f}")
    for s in g.of_type("saas:JobChangeSignal"):
        opp = g.get(s["saas:spawned"])
        print(f"  Job change: {g.name(s['saas:person'])} moved {g.name(s['saas:from'])} -> "
              f"{g.name(s['saas:to'])}, opening {usd(amount(opp, 'sf:amount'))} of new pipeline")


def check_feature_demand(g):
    print("\nFeature demand (weighted by priority)")
    seekers = {ref(d): n.get("name", nid) for nid, n in g.nodes.items() for d in as_list(n.get("seeks"))}
    rows = []
    for f in g.of_type("saas:Feature"):
        open_ = renewal = lost = 0.0
        demands = [d for d in g.of_type("Demand") if ref(d["itemOffered"]) == f["@id"]]
        for d in demands:
            w = g.get(d["saas:priority"])["saas:weight"]
            if "saas:linkedOpportunity" in d:
                opp = g.get(d["saas:linkedOpportunity"])
                if opp.get("sf:stageName") == "Closed Lost":
                    lost += amount(opp, "sf:amount")
                else:
                    open_ += w * amount(opp, "sf:amount")
            if "saas:linkedAccountArr" in d:
                renewal += w * amount(g.get(d["saas:linkedAccountArr"]), "saas:arr")
        accounts = sorted(seekers.get(d["@id"], "?") for d in demands)
        rows.append((open_ + renewal, f, open_, renewal, lost, accounts))
    for _, f, open_, renewal, lost, accounts in sorted(rows, key=lambda r: -r[0]):
        print(f"  {f['name']} ({f['creativeWorkStatus']}): {usd(open_)} open pipeline, "
              f"{usd(renewal)} renewal ARR, {usd(lost)} already lost")
        print(f"    wanted by {', '.join(accounts)}")
    for r in g.of_type("Review"):
        cap = ref(r.get("saas:missingCapability"))
        if cap:
            tracked = any(ref(d["itemOffered"]) == cap for d in g.of_type("Demand"))
            print(f"  Lost deal's missing capability tracked as demand: {'yes' if tracked else 'NO'}")
            if not tracked:
                problems.append(f"{cap} named in a win-loss review but not tracked as demand")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today(),
                        help="date for quarter-based limits (default: today)")
    args = parser.parse_args()

    docs = {}
    for path in sorted(ROOT.rglob("*.jsonld")):
        try:
            docs[path.relative_to(ROOT)] = json.loads(path.read_text())
        except json.JSONDecodeError as e:
            problems.append(f"{path.relative_to(ROOT)} is not valid JSON: {e}")
    print(f"Loaded {len(docs)} files (as of {args.as_of})")

    g = Graph(docs)
    problems.extend(g.conflicts)
    check_references(g)
    check_pricing(g)
    check_meddpicc(g)
    check_icp(g)
    at_limit = check_advocacy(g, args.as_of)
    check_relationships(g, at_limit)
    check_feature_demand(g)

    print(f"\n{len(problems)} problem(s)" + "".join(f"\n  - {p}" for p in problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

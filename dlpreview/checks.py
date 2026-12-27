"""The review. First, what has to be protected against what is really on: a policy in simulation protects nothing, and a rule
that stopped matching after a change does not count. Then each rule: how often it is known to be wrong, how often people go
past it, whether it still finds anything. Then what left, the alerts nobody has answered and the files with no label."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from .model import LEVEL_NAME, Data, Match, Policy, Rule, norm, parse_dt

AREAS = {"cover": "Is it protected?", "rules": "Are the rules right?", "left": "What left, and who looked at it?", "labels": "Do the files have a label?"}
SEV = {"RED": 0, "AMBER": 1}
STATE = {"covered": "covered", "weaker": "weaker than agreed", "stopped": "stopped matching", "test": "only in simulation", "nothing": "nothing"}
SAYS_NOTHING = {"ok", "n/a", "na", "none", "test", "work", "yes", "needed", "urgent", "trabajo", "si", "business", "sent", "client", "customer", "."}


@dataclass
class Finding:
    code: str
    severity: str
    area: str
    subject: str
    text: str
    owner: str = ""
    due: datetime | None = None
    action: str = ""
    decision: str = ""
    rank: int = 9


@dataclass
class Review:
    findings: list[Finding] = field(default_factory=list)
    coverage: list[dict] = field(default_factory=list)
    rules: list[dict] = field(default_factory=list)
    left: list[dict] = field(default_factory=list)
    alerts: list[dict] = field(default_factory=list)
    sites: list[dict] = field(default_factory=list)
    sample: list[dict] = field(default_factory=list)
    decisions: list[dict] = field(default_factory=list)
    score: float = 0.0
    status: str = "GREEN"


def pl(n: float, word: str, plural: str | None = None) -> str:
    return f"{n:,} {word if n == 1 else plural or word + 's'}"


def _list(xs, n: int = 5) -> str:
    xs = list(xs)
    return ", ".join(xs[:n]) + (f" and {len(xs) - n} more" if len(xs) > n else "")


def pct(a: float, b: float) -> float:
    return round(100 * a / b, 1) if b else 0.0


def says_nothing(reason: str) -> bool:
    """A reason nobody can check: empty, one word, or one of the usual ones."""
    t = norm(reason).strip(" .!-")
    return not t or t in SAYS_NOTHING or len(t.split()) < 2


def quiet(d: Data, r: Rule, p: Policy, ms: list[Match]) -> dict | None:
    """Matches each day before and after the last change, when it is inside the period with a week on each side."""
    s = d.settings
    at = max(filter(None, (r.changed, p.changed)), default=None)
    if p.mode != "on" or at is None or not s.start + timedelta(days=7) <= at <= s.review - timedelta(days=7):
        return None
    before = sum(m.time < at for m in ms)
    a, b = before / ((at - s.start).total_seconds() / 86400), (len(ms) - before) / ((s.review - at).total_seconds() / 86400)
    return {"at": at, "before": before, "after": len(ms) - before, "a": a, "b": b} if before >= s.min_matches and b <= a * s.quiet_pct / 100 else None


def spread(ms: list[Match], n: int) -> list[Match]:
    """n matches spread over the period, always the same ones."""
    return ms if len(ms) <= n else [ms[math.floor(i * len(ms) / n)] for i in range(n)]


def review(d: Data) -> Review:
    s, rv = d.settings, Review()
    policies = {norm(p.name): p for p in d.policies}
    by_rule: dict = defaultdict(list)
    for m in d.matches:
        by_rule[m.key].append(m)
    holidays = {x.date() for x in map(parse_dt, s.holidays) if x}

    def due(days: int) -> datetime:
        day = s.review.date()
        while days:
            day += timedelta(days=1)
            days -= day.weekday() < 5 and day not in holidays
        return datetime.combine(day, time(17))

    def add(code, sev, area, subject, text, owner, action, days=None, decision="", rank=9):
        rv.findings.append(Finding(code, sev, area, subject, text, s.owners.get(owner, owner), due(days or (5 if sev == "RED" else 20)), action, decision, rank))

    # --- each rule
    stopped = {}
    for r in d.rules:
        p, ms = policies[norm(r.policy)], by_rule[r.key]
        n, wrong, over = len(ms), sum(m.wrong for m in ms), sum(m.outcome == "override" for m in ms)
        seen = [m for m in ms if m.verdict]
        seen_wrong = sum(m.verdict == "wrong" for m in seen)
        on, people = p.mode == "on" and r.enabled, len({m.person for m in ms if m.person})
        q = quiet(d, r, p, ms) if r.enabled else None
        age = (s.review - p.created).days if p.created else None
        rate, verdict = pct(wrong, n), "Keep"
        name = f"{r.policy} · {r.name}"
        if p.mode == "off" or not r.enabled:
            verdict = "Off"
        elif p.mode == "test":
            enough = len(seen) >= min(s.sample, max(n, 1))
            verdict = ("Look at a sample" if not enough or not n else "Tune" if pct(seen_wrong, len(seen)) > s.sample_wrong else "Wait" if (age or 0) < s.test_min_days else "Turn on")
        elif q:
            verdict, stopped[r.key] = "Repair", q
            add("WENT-QUIET", "RED", "rules", name, f"«{name}» found {pl(q['before'], 'match', 'matches')} in the {(q['at'] - s.start).days} days before its change of {q['at']:%d %b} and "
                f"{q['after']} in the {(s.review - q['at']).days} after it. It is on, and it finds {'nothing' if not q['after'] else 'almost nothing'}.", "dlp",
                "Look at what the change did, put it back, and send a document that must match", 2, f"Put back the rule «{r.name}»", 1)
        elif n >= s.min_matches and rate >= s.wrong_amber:
            verdict = "Tune"
            add("TOO-WRONG", "RED" if rate >= s.wrong_red and r.level >= 2 else "AMBER", "rules", name, f"At least {rate:g} % of the matches of «{name}» are wrong ({wrong} of {n})"
                + (f", and it {LEVEL_NAME[r.level]}" if r.level >= 2 else "") + (f". It has stopped {pl(people, 'person', 'people')}" if people and r.level >= 2 else "") + ".", "dlp",
                "Look at what the wrong ones have in common, change a copy in simulation, and swap them when the sample is right", 10, f"Correct the rule «{r.name}» before people stop reading its message", 3)
        elif not n and age is not None and age >= s.silent_days:
            verdict = "Test it"
            add("SILENT", "AMBER", "rules", name, f"«{name}» has found nothing in {s.days} days. Either there is nothing to find or it does not work, and the figures do not say which.", "dlp",
                "Send a document that must match. If it is not needed, turn it off")
        if on and not q and n >= s.min_matches and r.level == 2 and pct(over, n) >= s.override_pct:
            add("OVERRIDE-HABIT", "AMBER", "rules", name, f"People go past «{name}» {pct(over, n):g} % of the time ({over} of {n}).", "dlp",
                "Ask three of them what they were doing. The process needs a safe way to do it, or the rule is too wide")
        top = Counter(m.item for m in ms if m.item).most_common(1)
        if on and n >= 2 * s.min_matches and top and pct(top[0][1], n) >= s.noisy_pct:
            add("ONE-ITEM", "AMBER", "rules", name, f"One item makes {pct(top[0][1], n):g} % of the matches of «{name}» ({top[0][1]} of {n}): {top[0][0]}.", "dlp", "Look at that item first: the rule may be fine")
        if on and r.level >= 2 and not r.alert:
            add("NO-ALERT", "AMBER", "left", name, f"«{name}» {LEVEL_NAME[r.level]} and tells nobody.", "desk", "Turn the alert on, with a threshold if there are many")
        if p.mode == "test" and n and verdict == "Look at a sample":
            rv.sample += [{"policy": r.policy, "rule": r.name, "match": m.id, "time": f"{m.time:%Y-%m-%d %H:%M}", "location": m.location, "information": m.information, "count": m.count, "verdict": ""}
                          for m in spread([m for m in ms if not m.verdict], s.sample - len(seen))]
        rv.rules.append({"policy": r.policy, "rule": r.name, "mode": {"on": "on", "test": "simulation", "off": "off"}[p.mode if r.enabled else "off"], "does": LEVEL_NAME[r.level], "matches": n, "people": people,
                         "wrong": wrong, "wrong_pct": rate, "looked_at": len(seen), "overrides": over, "override_pct": pct(over, n), "outside": sum(m.outside for m in ms), "verdict": verdict,
                         "days": age, "sample_wrong": seen_wrong})

    # --- the policies
    for p in d.policies:
        mine = [x for x in rv.rules if norm(x["policy"]) == norm(p.name)]
        if p.mode == "test":
            age = (s.review - p.created).days if p.created else 0
            ready = bool(mine) and all(x["verdict"] == "Turn on" for x in mine if x["mode"] != "off")
            looked, bad = sum(x["looked_at"] for x in mine), sum(x["sample_wrong"] for x in mine)
            if age > s.test_days:
                add("STUCK-IN-TEST", "AMBER", "cover", p.name, f"«{p.name}» has been in simulation for {age} days"
                    + (f". Somebody looked at {looked} of its matches and {bad or 'none'} {'was' if bad < 2 else 'were'} wrong: it is ready." if ready else ", and nobody has looked at enough of its matches to decide."), "dlp",
                    "Turn it on, with the tip first if it is going to surprise people" if ready else "Look at the matches in sample.csv, write right or wrong, and decide", 10,
                    f"Turn on «{p.name}»" if ready else "", 4)
        if p.mode != "off" and not p.owner:
            add("NO-OWNER", "AMBER", "cover", p.name, f"Nobody owns «{p.name}»" + (f" ({p.purpose})" if p.purpose else "") + ".", "privacy", "Give it a name from the business, not from IT")
    # --- what has to be protected
    worst = list(STATE)[::-1]                 # nothing, simulation, stopped, weaker, covered
    for q in d.required:
        # a group is as well protected as the worst of the types in it
        kinds = next((v for k, v in s.groups.items() if norm(k) == norm(q["information"])), None) or [q["information"]]
        parts = []
        for kind in kinds:
            hit = [(r, policies[norm(r.policy)]) for r in d.rules if r.enabled and norm(kind) in {norm(x) for x in r.information} and q["location"] in policies[norm(r.policy)].locations]
            live = [r for r, p in hit if p.mode == "on" and r.key not in stopped]
            dead = [r for r, p in hit if p.mode == "on" and r.key in stopped]
            test = [r for r, p in hit if p.mode == "test"]
            best = max(live, key=lambda r: r.level, default=None)
            state = "covered" if best and best.level >= q["level"] else "stopped" if dead else "test" if test and (not best or max(r.level for r in test) > best.level) else "weaker" if best else "nothing"
            parts.append((state, best, best if state in {"covered", "weaker"} else (dead if state == "stopped" else test or [None])[0], kind))
        state, best, by, kind = min(parts, key=lambda x: worst.index(x[0]))
        what = q["information"] + (f" ({kind})" if len(kinds) > 1 else "")
        out = [x for x in d.exclusions if by and norm(x["policy"]) == norm(by.policy)]
        rv.coverage.append({"information": q["information"], "location": q["location"], "agreed": LEVEL_NAME[q["level"]], "state": STATE[state], "ok": state == "covered",
                            "today": LEVEL_NAME[best.level] if best else "nothing", "rule": f"{by.policy} · {by.name}" if by else "", "why": q["why"], "except": _list(x["what"] for x in out), "key": state})
        if state == "nothing":
            add("NOT-COVERED", "RED", "cover", f"{q['information']} · {q['location']}", f"No policy looks for {what[0].lower() + what[1:]} in {q['location']}" + (f" ({q['why']})" if q["why"] else "") + ".", "privacy",
                "Add the location to a policy that already works, in simulation, or write down who accepts the risk", 10, f"Protect {q['information'].lower()} in {q['location']}, or accept the risk by name", 5)
        elif state == "weaker":
            add("WEAKER", "AMBER", "cover", f"{q['information']} · {q['location']}", f"{what} in {q['location']}: the agreement is that it {LEVEL_NAME[q['level']]}, and today it {LEVEL_NAME[best.level]}.", "privacy",
                "Raise the action, or change what was agreed")
    only = [c for c in rv.coverage if c["key"] == "test"]
    if only:
        add("ONLY-TEST", "RED", "cover", "Simulation", f"{pl(len(only), 'thing')} that must be protected {'is' if len(only) == 1 else 'are'} only looked at in simulation, which stops nothing: "
            + _list(f"{c['information'].lower()} in {c['location']}" for c in only) + ".", "dlp", "Turn on what is ready, and put a date on the rest", 10)
    for x in d.exclusions:
        late = x["until"] and x["until"] < s.review
        if late or not x["until"]:
            add("EXCLUSION-EXPIRED" if late else "EXCLUSION-NO-DATE", "RED" if late and x["people"] >= s.exclusion_people else "AMBER", "cover", x["what"],
                f"«{x['what']}»" + (f" ({pl(x['people'], 'person', 'people')})" if x["people"] else "") + f" is left out of «{x['policy']}»"
                + (f" until {x['until']:%d %b}, and it still is." if late else " with no end date.") + (f" Reason: {x['reason'][0].lower() + x['reason'][1:]}." if x["reason"] else " There is no reason written."), "privacy",
                "Take it out of the exclusions" if late else "Give it a reason, a name and a date", 5 if late else 20, f"End the exclusion of «{x['what']}»" if late else "", 6)

    # --- what left
    alert_of = {norm(a["match"]): a for a in d.alerts if a["match"]}
    overs = [m for m in d.matches if m.outcome == "override" and policies[norm(m.policy)].mode == "on"]
    for m in sorted((m for m in overs if m.outside and m.count >= s.big and m.verdict != "wrong"), key=lambda m: (-m.count, m.time)):
        a = alert_of.get(norm(m.id))
        looked = m.verdict == "right" or bool(a and a["closed"])
        rv.left.append({"match": m.id, "time": f"{m.time:%Y-%m-%d %H:%M}", "location": m.location, "department": m.department, "information": m.information, "records": m.count, "reason": m.reason,
                        "alert": a["alert"] if a else "", "looked_at": "yes" if looked else "no", "days": (s.review - m.time).days})
    pending = [x for x in rv.left if x["looked_at"] == "no"]
    if pending:
        x = pending[0]
        add("LEFT-UNSEEN", "RED", "left", x["match"], f"{pl(len(pending), 'item')} with {s.big:,} records or more left the organisation with an override and nobody has looked at "
            + ("it" if len(pending) == 1 else "them") + f". The largest: {x['records']:,} records of {x['information']} from {x['department'] or x['location']}, {x['days']} days ago, with the reason «{x['reason'] or 'none'}».", "privacy",
            "Find out today who received them. If it should not have left, the 72 hours of GDPR to tell the authority count from when you know", 1, f"Ask about the {pl(len(pending), 'item')} in left-with-override.csv", 0)
    weak = [m for m in overs if says_nothing(m.reason)]
    if len(overs) >= s.min_matches and pct(len(weak), len(overs)) >= s.weak_pct:
        common = Counter(norm(m.reason) or "(empty)" for m in weak).most_common(3)
        add("EMPTY-REASONS", "AMBER", "left", "Overrides", f"{pct(len(weak), len(overs)):g} % of the overrides ({len(weak)} of {len(overs)}) have a reason nobody can check. The usual ones: " + ", ".join(f"«{k}» ({v})" for k, v in common) + ".", "dlp",
            "Offer three or four reasons to choose from, and one free text")
    # --- the alerts
    live = [a for a in d.alerts if not a["closed"]]
    for sev in ("High", "Medium", "Low"):
        lim = s.alert_days.get(sev, 30)
        late = sorted((a for a in live if a["severity"] == sev and (s.review - a["opened"]).days > lim), key=lambda a: a["opened"])
        if late:
            add("OLD-ALERTS", "RED" if sev == "High" else "AMBER", "left", f"{sev} alerts", f"{pl(len(late), sev.lower() + ' alert')} {'has' if len(late) == 1 else 'have'} waited more than {pl(lim, 'day')}. "
                f"The oldest, {late[0]['alert']}, {(s.review - late[0]['opened']).days}.", "desk", "Answer from the oldest, and close each with right or wrong: that is what corrects the rules")
        rv.alerts.append({"severity": sev, "all": sum(a["severity"] == sev for a in d.alerts), "open": sum(a["severity"] == sev for a in live), "late": len(late), "limit": lim,
                          "nobody": sum(a["severity"] == sev and not a["assigned"] for a in live)})
    nobody = [a for a in live if not a["assigned"]]
    if nobody:
        add("NOT-ASSIGNED", "AMBER", "left", "Alerts", f"{pl(len(nobody), 'open alert')} {'has' if len(nobody) == 1 else 'have'} nobody's name on {'it' if len(nobody) == 1 else 'them'}.", "desk", "Give each one a name")
    # --- the labels
    for x in sorted(d.sites, key=lambda x: (-(x["exposed"] if x["outside"] else 0), -x["exposed"])):
        share = pct(x["labelled"], x["files"])
        rv.sites.append(x | {"pct": share, "shared": "yes" if x["outside"] else "no"})
        if x["exposed"] >= s.exposed:
            add("NO-LABEL", "RED" if x["outside"] else "AMBER", "labels", x["site"], f"{x['site']}: {x['exposed']:,} files with sensitive information and no label ({share:g} % of the site has one)"
                + (", and the site is shared outside." if x["outside"] else "."), x["owner"] or "sites",
                "Label what is already there with an auto-labelling policy. A default label on the library only reaches new and edited files", 10 if x["outside"] else 20)
    low = [x for x in rv.sites if x["pct"] < s.label_target and x["exposed"] < s.exposed]
    if low:
        add("FEW-LABELS", "AMBER", "labels", "Sites", f"{pl(len(low), 'more site')} {'is' if len(low) == 1 else 'are'} under {s.label_target:g} %: " + _list(f"{x['site']} ({x['pct']:g} %)" for x in low) + ".", "sites", "A default label for the library")
    alone = [x["site"] for x in rv.sites if not x["owner"]]
    if alone:
        add("SITE-NO-OWNER", "AMBER", "labels", "Sites", f"{pl(len(alone), 'site')} with nobody to ask: {_list(alone)}.", "sites", "Find an owner before labelling anything")

    order = list(AREAS)
    rv.findings.sort(key=lambda f: (SEV[f.severity], f.rank, order.index(f.area)))
    rv.decisions = [{"decision": f.decision, "detail": f.text, "owner": f.owner, "due": f.due} for f in sorted((f for f in rv.findings if f.decision), key=lambda f: (f.rank, SEV[f.severity]))][:6]
    rv.score = pct(sum(c["ok"] for c in rv.coverage), len(rv.coverage))
    rv.status = "RED" if any(f.severity == "RED" for f in rv.findings) else "AMBER" if rv.findings else "GREEN"
    return rv


def agreed(rv: Review) -> str:
    n = len(rv.coverage)
    return f"{sum(c['ok'] for c in rv.coverage)} of {n} protected as agreed" if n else "nothing agreed yet, see required.csv"


def summary(d: Data, rv: Review) -> dict:
    on = [x for x in rv.rules if x["mode"] == "on"]
    return {"status": rv.status, "agreed": agreed(rv), "score": rv.score, "covered": sum(c["ok"] for c in rv.coverage), "required": len(rv.coverage), "matches": len(d.matches), "policies": len(d.policies),
            "test": sum(p.mode == "test" for p in d.policies), "on": sum(p.mode == "on" for p in d.policies), "rules": len(d.rules), "wrong": sum(x["wrong"] for x in on), "on_matches": sum(x["matches"] for x in on),
            "overrides": sum(x["overrides"] for x in on), "unseen": sum(x["looked_at"] == "no" for x in rv.left), "open": sum(a["open"] for a in rv.alerts), "late": sum(a["late"] for a in rv.alerts),
            "exposed": sum(x["exposed"] for x in rv.sites), "red": sum(f.severity == "RED" for f in rv.findings), "amber": sum(f.severity == "AMBER" for f in rv.findings), "decisions": len(rv.decisions)}

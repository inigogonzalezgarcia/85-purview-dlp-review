"""Outputs: report.html, dlp-pack.md (one page for the meeting) and the CSVs. Matches are named by their reference: no
person, no file name and no value that was found."""
from __future__ import annotations

import csv
import html
from pathlib import Path

from .checks import AREAS, Review, pl, summary
from .model import FILES, Data

e = html.escape


def write_csv(path: Path, rows: list[dict], header: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows([{k: ("" if r.get(k) is None else r.get(k)) for k in header} for r in rows])


def _when(x) -> str:
    return "" if not x else f"{x:%a %d %b %Y}"


def write_findings(rv: Review, path: Path) -> None:
    write_csv(path, [{"severity": f.severity, "area": AREAS[f.area], "code": f.code, "subject": f.subject, "finding": f.text, "owner": f.owner,
                      "due": f"{f.due:%Y-%m-%d}" if f.due else "", "action": f.action} for f in rv.findings],
              ["severity", "area", "code", "subject", "finding", "owner", "due", "action"])


def write_actions(rv: Review, path: Path) -> None:
    write_csv(path, [{"ref": f"A{n:03d}", "severity": f.severity, "action": f.action, "subject": f.subject, "owner": f.owner,
                      "due": f"{f.due:%Y-%m-%d}" if f.due else "", "done": ""} for n, f in enumerate(rv.findings, 1)],
              ["ref", "severity", "action", "subject", "owner", "due", "done"])


def _source(d: Data) -> list[str]:
    out = [f"{FILES[k]} ({k}): {pl(v, 'row')}" for k, v in d.files.items()]
    if d.outside_period:
        out.append(f"{pl(d.outside_period, 'match', 'matches')} outside the period or with no date, not counted")
    if d.unknown:
        out.append(f"{pl(d.unknown, 'match', 'matches')} of rules that are not in rules.csv, not counted")
    return out


def pack_md(d: Data, rv: Review, title: str) -> str:
    s, sm = d.settings, summary(d, rv)
    out = [f"# {title}", "", f"{s.days} days up to {s.review:%a %d %b %Y %H:%M} · {pl(sm['policies'], 'policy', 'policies')} · {pl(sm['rules'], 'rule')} · {pl(sm['matches'], 'match', 'matches')}", "",
           f"**Result: {rv.status}** · **{sm['agreed']}**", "", "## Decisions", ""]
    out += [f"{n}. **{x['decision']}** — {x['detail']} · {x['owner']} · by {_when(x['due'])}" for n, x in enumerate(rv.decisions, 1)] or ["None."]
    out += ["", "## What was agreed, and what is on", "", "| Information | Where | Agreed | Today | Rule | Left out |", "|---|---|---|---|---|---|"]
    out += [f"| {x['information']} | {x['location']} | {x['agreed']} | {'as agreed' if x['ok'] else '**' + x['state'] + '**'} | {x['rule']} | {x['except']} |" for x in rv.coverage]
    out += ["", "## The rules", "", "| Rule | Mode | Matches | Known to be wrong | Overrides | What to do |", "|---|---|---:|---:|---:|---|"]
    out += [f"| {x['policy']} · {x['rule']} | {x['mode']} | {x['matches']} | {x['wrong']} ({x['wrong_pct']:g} %) | {x['overrides']} | {x['verdict']} |" for x in rv.rules]
    for sev in ("RED", "AMBER"):
        out += ["", f"## {sev.capitalize()} findings", ""]
        out += [f"- **{f.code}** · {f.text}" + (f" → {f.action} · {f.owner} · by {_when(f.due)}" if sev == "RED" else "") for f in rv.findings if f.severity == sev] or ["None."]
    out += ["", "## Alerts", "", "| Severity | All | Open | Late | Limit |", "|---|---:|---:|---:|---:|"]
    out += [f"| {x['severity']} | {x['all']} | {x['open']} | {x['late']} | {x['limit']} days |" for x in rv.alerts]
    out += ["", "## Sources", ""] + [f"- {x}" for x in _source(d)]
    out += ["", "## Notes", "", "- «Known to be wrong» is a minimum: what a reviewer marked as wrong, and what people reported and no reviewer has denied. Nobody has looked at the rest.",
            "- A policy in simulation does not count as protection, and a rule that stopped matching does not either.", "- Each match is named by its reference. To see the person or the file, look for it in Purview, with the permission that needs.", ""]
    return "\n".join(out)


CSS = """
:root{--bg:#f2eee6;--card:#fbf8f3;--ink:#0e1a24;--muted:#5d6670;--line:#e2dccf;--ok:#1e7a4c;--warn:#a46200;--bad:#b42318;--track:#e8e2d6;--c1:#1f4e79}
@media (prefers-color-scheme:dark){:root{--bg:#0e1a24;--card:#142331;--ink:#f2eee6;--muted:#a9b3bb;--line:#24364a;--ok:#4cc38a;
--warn:#f0a83a;--bad:#f2685c;--track:#2b333b;--c1:#5b9bd5}}
*{box-sizing:border-box}body{border-top:4px solid #c4672b}h1{font-weight:800;letter-spacing:-.025em;text-transform:uppercase;line-height:1.05}h1::before{content:"IGG · IT Ops toolkit";display:block;font:600 11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.14em;text-transform:uppercase;color:#c4672b;margin-bottom:10px}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:28px 18px 60px}h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:34px 0 12px}
.muted{color:var(--muted)}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-top:20px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}.tile b{display:block;font-size:24px;white-space:nowrap}
.overall{display:inline-block;margin-top:14px;padding:6px 14px;border-radius:99px;font-weight:700;border:2px solid currentColor}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}tr:last-child td{border-bottom:0}.wrap{overflow-x:auto}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.pill{display:inline-block;white-space:nowrap;padding:1px 8px;border-radius:99px;font-size:12px;font-weight:600;border:1px solid currentColor}
.red{color:var(--bad)}.amber{color:var(--warn)}.green{color:var(--ok)}.grey{color:var(--muted)}td.fix{font-size:13px;color:var(--muted);min-width:200px;max-width:340px}
.bar{display:inline-block;width:90px;height:8px;border-radius:4px;background:var(--track);vertical-align:middle;margin-right:8px;overflow:hidden}
.code{white-space:nowrap;font-size:13px}.subj{min-width:110px;overflow-wrap:normal;white-space:nowrap}.bar i{display:block;height:100%}.brk{overflow-wrap:anywhere;word-break:break-word}footer{margin-top:40px;font-size:13px}.small{font-size:12px}
"""


COLOUR = {"RED": "red", "AMBER": "amber", "covered": "green", "Keep": "green", "Turn on": "green", "Repair": "red", "Tune": "amber", "Test it": "amber", "Look at a sample": "amber", "yes": "green", "no": "red",
          "nothing": "red", "stopped matching": "red", "only in simulation": "amber", "weaker than agreed": "amber"}


def _pill(x: str) -> str:
    return f"<span class='pill {COLOUR.get(x, 'grey')}'>{e(x)}</span>"


def _table(head: list[str], rows: list[str], empty: str = "Nothing to show.") -> str:
    if not rows:
        rows = [f"<tr><td colspan='{len(head)}'>{e(empty)}</td></tr>"]
    return "<div class='wrap'><table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join(rows) + "</table></div>"


def _bar(p: float, colour: str) -> str:
    return f"<span class='bar'><i style='width:{min(p, 100):g}%;background:var(--{colour})'></i></span>"


def _grid(rv: Review) -> str:
    """Information by location: what was agreed against what is on."""
    infos, places = list(dict.fromkeys(x["information"] for x in rv.coverage)), list(dict.fromkeys(x["location"] for x in rv.coverage))
    at = {(x["information"], x["location"]): x for x in rv.coverage}

    def cell(i, p):
        x = at.get((i, p))
        return "<td class='muted'>–</td>" if not x else (f"<td>{_pill(x['state'])}<br><span class='muted small'>agreed: {e(x['agreed'])}"
                                                        + (f"<br>left out: {e(x['except'])}" if x["except"] else "") + "</span></td>")
    return _table(["Information", *places], [f"<tr><td class='subj'><b>{e(i)}</b></td>" + "".join(cell(i, p) for p in places) + "</tr>" for i in infos], "Add required.csv to compare what is on with what was agreed.")


def render_html(d: Data, rv: Review, title: str) -> str:
    s, sm = d.settings, summary(d, rv)
    h = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>{e(title)}</title><style>{CSS}</style></head><body><main>",
         f"<h1>{e(title)}</h1><p class='muted'>{s.days} days up to {s.review:%a %d %b %Y %H:%M} · {pl(sm['policies'], 'policy', 'policies')} ({sm['on']} on, {sm['test']} in simulation) · {pl(sm['rules'], 'rule')}</p>",
         f"<span class='overall {rv.status.lower()}'>{rv.status} · {sm['agreed']}</span>", "<div class='tiles'>"]
    tiles = [("Protected as agreed", f"{rv.score:g} %" if sm["required"] else "–"), ("Matches", f"{sm['matches']:,}"), ("Known to be wrong", f"{sm['wrong']:,}"), ("Overrides", f"{sm['overrides']:,}"), ("Large, not looked at", sm["unseen"]),
             ("Alerts open / late", f"{sm['open']} / {sm['late']}"), ("Sensitive files, no label", f"{sm['exposed']:,}"), ("Red / amber", f"{sm['red']} / {sm['amber']}")]
    h += [f"<div class='tile'><span class='muted'>{e(k)}</span><b>{e(str(v))}</b></div>" for k, v in tiles] + ["</div>"]
    h.append("<h2>What was agreed, and what is on</h2>" + _grid(rv))
    h.append("<h2>Decisions</h2>")
    h.append(_table(["Decision", "Detail", "Owner", "Due"], [f"<tr><td><b>{e(x['decision'])}</b></td><td class='brk'>{e(x['detail'])}</td><td>{e(x['owner'])}</td><td class='num'>{e(_when(x['due']))}</td></tr>" for x in rv.decisions]))
    h.append("<h2>The rules</h2>")
    h.append(_table(["Rule", "Mode", "Matches", "Known to be wrong", "Overrides", "What to do"],
                    [f"<tr><td class='brk'><b>{e(x['rule'])}</b><br><span class='muted'>{e(x['policy'])} · {e(x['does'])}</span></td><td>{e(x['mode'])}</td><td class='num'>{x['matches']}</td>"
                     f"<td class='num'>{_bar(x['wrong_pct'], 'bad')}{x['wrong_pct']:g} %</td><td class='num'>{_bar(x['override_pct'], 'warn')}{x['override_pct']:g} %</td><td>{_pill(x['verdict'])}</td></tr>" for x in rv.rules]))
    for area, label in AREAS.items():
        fs = [f for f in rv.findings if f.area == area]
        h.append(f"<h2>{e(label)} <span class='muted'>({len(fs)})</span></h2>")
        h.append(_table(["", "Code", "Finding", "Action", "Owner", "Due"], [f"<tr><td>{_pill(f.severity)}</td><td class='code'>{e(f.code)}</td><td class='brk'>{e(f.text)}</td><td class='fix'>{e(f.action)}</td><td>{e(f.owner)}</td>"
                        f"<td class='num'>{e(_when(f.due))}</td></tr>" for f in fs], "Nothing to report."))
    h.append("<h2>Large items that left with an override</h2>")
    h.append(_table(["Match", "When", "From", "Records", "Reason given", "Alert", "Looked at"], [f"<tr><td class='code'>{e(x['match'])}</td><td class='num'>{e(x['time'])}</td><td>{e(x['department'])}</td><td class='num'><b>{x['records']:,}</b></td>"
                    f"<td class='brk'>{e(x['reason']) or '<i>none</i>'}</td><td class='code'>{e(x['alert'])}</td><td>{_pill(x['looked_at'])}</td></tr>" for x in rv.left], "None."))
    h.append("<h2>Alerts</h2>")
    h.append(_table(["Severity", "All", "Open", "Late", "Limit", "With no name"], [f"<tr><td><b>{x['severity']}</b></td><td class='num'>{x['all']}</td><td class='num'>{x['open']}</td><td class='num {'red' if x['late'] else ''}'>{x['late']}</td>"
                    f"<td class='num'>{x['limit']} days</td><td class='num'>{x['nobody']}</td></tr>" for x in rv.alerts]))
    h.append("<h2>Labels by site</h2>")
    h.append(_table(["Site", "Files", "With a label", "Sensitive, no label", "Shared outside", "Owner"], [f"<tr><td class='subj'><b>{e(x['site'])}</b></td><td class='num'>{x['files']:,}</td><td class='num'>{_bar(x['pct'], 'ok')}{x['pct']:g} %</td>"
                    f"<td class='num'>{x['exposed']:,}</td><td>{x['shared']}</td><td>{e(x['owner']) or '<span class=red>nobody</span>'}</td></tr>" for x in rv.sites], "Add sites.csv to see the labels."))
    h.append("<footer class='muted'>«Known to be wrong» is a minimum: what a reviewer marked as wrong, and what people reported and no reviewer has denied. A policy in simulation does not count as protection. "
             "Matches are named by their reference, with no person, file name or value. The limits and the owners are this organisation's own (settings.json).<br>" + e(" · ".join(_source(d))) + "</footer></main></body></html>")
    return "\n".join(h)

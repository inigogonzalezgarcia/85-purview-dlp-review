"""Command line: `demo` writes the fictional Humongous Insurance data to sample_data/ and builds the outputs; `review` runs on
your own files."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import report, simulate
from .checks import pl, review, summary
from .model import load

OUTPUTS = {"coverage.csv": ("coverage", ["information", "location", "agreed", "today", "state", "rule", "except", "why"]),
           "rules-review.csv": ("rules", ["policy", "rule", "mode", "does", "matches", "people", "wrong", "wrong_pct", "looked_at", "overrides", "override_pct", "outside", "verdict"]),
           "left-with-override.csv": ("left", ["match", "time", "location", "department", "information", "records", "reason", "alert", "looked_at", "days"]),
           "sample.csv": ("sample", ["policy", "rule", "match", "time", "location", "information", "count", "verdict"]),
           "labels.csv": ("sites", ["site", "owner", "files", "labelled", "pct", "exposed", "shared"])}


def run(data: Path, out: Path, title: str | None = None) -> dict:
    d = load(data)
    rv = review(d)
    title = title or f"{d.settings.organisation} · DLP and label review"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(report.render_html(d, rv, title), encoding="utf-8")
    (out / "dlp-pack.md").write_text(report.pack_md(d, rv, title), encoding="utf-8")
    for name, (attr, head) in OUTPUTS.items():
        report.write_csv(out / name, getattr(rv, attr), head)
    report.write_findings(rv, out / "findings.csv")
    report.write_actions(rv, out / "actions.csv")
    return summary(d, rv)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dlpreview", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    dm = sub.add_parser("demo", help="write the fictional data to sample_data/ and build the outputs")
    dm.add_argument("--data", type=Path, default=Path("sample_data"))
    dm.add_argument("--out", type=Path, default=Path("output"))
    rv = sub.add_parser("review", help="build the outputs from your own files")
    rv.add_argument("data", type=Path, help="folder with policies.csv, rules.csv and matches.csv, and optionally alerts.csv, required.csv, exclusions.csv, sites.csv and settings.json")
    rv.add_argument("--out", type=Path, default=Path("output"))
    rv.add_argument("--title", help="title of the report and the pack")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            simulate.write(a.data)
        sm = run(a.data, a.out, getattr(a, "title", None))
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    share = f" ({sm['score']:g} %)" if sm["required"] else ""
    print(f"{sm['status']}: {sm['agreed']}{share}, {pl(sm['policies'], 'policy', 'policies')} ({sm['test']} in simulation), {pl(sm['matches'], 'match', 'matches')}, "
          f"{pl(sm['unseen'], 'large item')} out with nobody looking, {pl(sm['late'], 'late alert')}, {sm['red']} red and {sm['amber']} amber findings, {pl(sm['decisions'], 'decision')}")
    print(f"outputs in {a.out}/: report.html, dlp-pack.md, {', '.join(OUTPUTS)}, findings.csv, actions.csv")
    return 0

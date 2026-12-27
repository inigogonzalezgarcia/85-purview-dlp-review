"""Turns an export of the Purview audit log into matches.csv. It reads files you have already downloaded and connects to nothing.

    python scripts/audit_to_matches.py audit*.csv --domain example.com --out data/matches.csv

It takes the CSV of an audit search or of Search-UnifiedAuditLog (the AuditData column), or a file with one JSON record in each
line. It keeps DlpRuleMatch, and uses DlpRuleUndo and DlpInfo to know which matches were overridden or reported as a mistake.

What is NOT written: the values that were found, the subject, the file name, the addresses and the names. Each person and each
item gets a number that only means something inside this file. Fields: Office 365 Management Activity API schema, DLP schema."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

HEAD = ["Match", "Time", "Policy", "Rule", "Location", "Department", "Person", "Item", "Information", "Count", "Outside", "Outcome", "Justification", "Verdict"]
csv.field_size_limit(2 ** 31 - 1)


def records(path: Path):
    text = path.read_text(encoding="utf-8-sig")
    if text.lstrip().startswith("{"):
        yield from (json.loads(x) for x in text.splitlines() if x.strip())
        return
    if text.lstrip().startswith("["):
        yield from json.loads(text)
        return
    for row in csv.DictReader(text.splitlines(keepends=True)):
        raw = next((v for k, v in row.items() if (k or "").replace(" ", "").lower() == "auditdata"), None)
        if raw is None:
            raise ValueError(f"{path.name}: there is no AuditData column")
        yield json.loads(raw)


def exception(r: dict) -> dict:
    """ExceptionInfo comes as an object or as text with JSON inside."""
    x = r.get("ExceptionInfo") or {}
    if isinstance(x, str):
        try:
            x = json.loads(x)
        except ValueError:
            return {"Reason": x}
    x = x[0] if isinstance(x, list) and x else x
    return x if isinstance(x, dict) else {}


def outcome(x: dict) -> str:
    if x.get("FalsePositive") in (True, "true", "True"):
        return "Reported as a mistake"
    return "Override" if "override" in str(x.get("Reason") or "").lower() or x.get("Justification") else ""


def convert(files: list[Path], domains: list[str], departments: dict | None = None) -> list[dict]:
    people, items, seen, found, later = {}, {}, set(), [], []

    def ref(table, prefix, key):
        return f"{prefix}-{table.setdefault(key, len(table) + 1):05d}" if key else ""
    for r in sorted((r for f in files for r in records(f)), key=lambda r: str(r.get("CreationTime"))):
        op = str(r.get("Operation") or "").lower()
        if op not in {"dlprulematch", "dlpruleundo", "dlpinfo"} or r.get("Id") in seen:
            continue
        seen.add(r.get("Id"))
        mail, file, x = r.get("ExchangeMetaData") or {}, r.get("SharePointMetaData") or {}, exception(r)
        who = str(mail.get("From") or file.get("DocumentLastModifier") or file.get("From") or r.get("UserId") or "").lower()
        key = str(file.get("UniqueId") or file.get("FilePathUrl") or mail.get("MessageID") or r.get("ObjectId") or r.get("Id") or "")
        to = [str(a).lower() for k in ("To", "CC", "BCC") for a in (mail.get(k) or [])]
        outside = any(a.rsplit("@", 1)[-1] not in domains for a in to) if mail else file.get("IsViewableByExternalUsers") in (True, "true", "True")
        if op != "dlprulematch":
            later.append((key, {str(g).lower() for g in x.get("Rules") or []}, outcome(x), str(x.get("Justification") or "")))
            continue
        for p in r.get("PolicyDetails") or []:
            for rule in p.get("Rules") or []:
                kinds = (rule.get("ConditionsMatched") or {}).get("SensitiveInformation") or []
                top = max(kinds, key=lambda k: int(k.get("UniqueCount") or k.get("Count") or 0), default={})      # the values inside are not read
                mine = not x.get("Rules") or str(rule.get("RuleId")).lower() in {str(g).lower() for g in x["Rules"]}
                found.append({"key": key, "rule_id": str(rule.get("RuleId") or "").lower(), "Time": str(r.get("CreationTime") or ""), "Policy": p.get("PolicyName") or "", "Rule": rule.get("RuleName") or "",
                              "Location": r.get("Workload") or "", "Department": (departments or {}).get(who, ""), "Person": ref(people, "P", who), "Item": ref(items, "item", key),
                              "Information": top.get("SensitiveInformationTypeName") or "", "Count": top.get("UniqueCount") or top.get("Count") or 1, "Outside": "Yes" if outside else "No",
                              "Outcome": outcome(x) if mine else "", "Justification": str(x.get("Justification") or "") if mine else "", "Verdict": ""})
    for key, rules, what, why in later:       # SharePoint and OneDrive write the override in an event of its own
        last = next((m for m in reversed(found) if m["key"] == key and (not rules or m["rule_id"] in rules)), None)
        if last and what:
            last["Outcome"], last["Justification"] = what, why
    for i, m in enumerate(found, 1):
        m["Match"] = f"M-{i:05d}"
    return found


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--domain", action="append", required=True, help="a domain of yours; repeat it for each one. Any other is outside")
    p.add_argument("--departments", type=Path, help="CSV with Address and Department, to know which area and not which person")
    p.add_argument("--out", type=Path, default=Path("data/matches.csv"))
    a = p.parse_args(argv)
    try:
        deps = {r["Address"].strip().lower(): r["Department"].strip() for r in csv.DictReader(a.departments.open(encoding="utf-8-sig"))} if a.departments else {}
        rows = convert(a.files, [x.lower().lstrip("@") for x in a.domain], deps)
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, HEAD, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} matches in {a.out}. The key between the numbers and the people is not saved: to see who or what, look for the time and the rule in Purview.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

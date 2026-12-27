import csv
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from dlpreview import simulate
from dlpreview.checks import review, says_nothing
from dlpreview.cli import OUTPUTS, main, run
from dlpreview.model import level, load, location, mode, parse_dt

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("audit_to_matches", ROOT / "scripts" / "audit_to_matches.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
REVIEW = datetime(2026, 12, 22, 9)
HEADS = {"policies": ["Policy", "Mode", "Created", "Changed", "Locations", "Owner"], "rules": ["Policy", "Rule", "Information", "Action", "Severity", "Alert"],
         "matches": ["Match", "Time", "Policy", "Rule", "Person", "Item", "Count", "Outside", "Outcome", "Justification", "Verdict"],
         "alerts": ["Alert", "Opened", "Policy", "Rule", "Match", "Severity", "Status", "AssignedTo"], "required": ["Information", "Location", "Action"],
         "exclusions": ["Policy", "Excluded", "People", "Reason", "Until"], "sites": ["Site", "Owner", "Files", "Labelled", "SensitiveNoLabel", "SharedOutside"]}
P = ("P", "Enable", "2025-01-01", "2025-01-01", "Exchange;SharePoint", "Ana")
R = ("P", "R", "Card", "Block with override", "High", "Yes")


def m(i, day=1.0, outcome="", verdict="", outside="No", count=1, reason="", item="", rule="R", policy="P"):
    return (f"M{i}", f"{REVIEW - timedelta(days=day):%Y-%m-%d %H:%M}", policy, rule, f"p{i}", item or f"i{i}", count, outside, outcome, reason, verdict)


def build(folder: Path, settings=None, **files):
    for k, rows in ({"policies": [P], "rules": [R], "matches": [m(1, verdict="Right")]} | files).items():
        with open(folder / f"{k}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(HEADS[k])
            w.writerows(rows)
    (folder / "settings.json").write_text(json.dumps({"review": "2026-12-22 09:00"} | (settings or {})), encoding="utf-8")
    d = load(folder)
    return d, review(d)


def codes(rv):
    return {f.code: f for f in rv.findings}


def test_parsing():
    assert [mode(x) for x in ("Enable", "TestWithNotifications", "TestWithoutNotifications", "In simulation", "Disable", "PendingDeletion")] == ["on", "test", "test", "test", "off", "off"]
    assert [level(x) for x in ("Audit", "Policy tip", "Block with override", "Block")] == [0, 1, 2, 3]
    assert [location(x) for x in ("Exchange", "Endpoint", "OneDrive", "MicrosoftTeams")] == ["Mail", "Devices", "OneDrive", "Teams"]
    assert parse_dt("2026-12-01T10:00:00.123Z") == parse_dt("2026-12-01T10:00:00") == datetime(2026, 12, 1, 10)


def test_a_clean_period_is_green(tmp_path):
    d, rv = build(tmp_path, required=[("Card", "Exchange", "Block with override")], sites=[("Finance", "Ana", 100, 95, 2, "Yes")])
    assert rv.status == "GREEN" and rv.score == 100 and rv.findings == [] and rv.decisions == []


def test_what_is_protected(tmp_path):
    ps = [P, ("T", "TestWithoutNotifications", "2026-12-10", "", "OneDrive", "Ana")]
    rs = [R, ("P", "Tip", "Passport", "Policy tip", "Low", "No"), ("T", "Sim", "Card", "Block", "High", "Yes")]
    d, rv = build(tmp_path, policies=ps, rules=rs, required=[("Card", "Mail", "Block with override"), ("Card", "Mail", "Block"), ("Card", "OneDrive", "Audit"), ("Card", "Teams", "Audit"), ("ID", "Mail", "Policy tip")],
                  settings={"groups": {"ID": ["Passport", "ID card"]}})
    assert [c["key"] for c in rv.coverage] == ["covered", "weaker", "test", "nothing", "nothing"]      # a group is as good as its worst type
    assert rv.score == 20 and codes(rv)["ONLY-TEST"].severity == "RED" and "OneDrive" in codes(rv)["ONLY-TEST"].text


def test_a_rule_that_stops_after_a_change(tmp_path):
    p = P[:3] + ("2026-12-05",) + P[4:]
    before = [m(i, day=18 + i % 9) for i in range(20)]
    d, rv = build(tmp_path, policies=[p], matches=before, required=[("Card", "Mail", "Audit")])
    f = codes(rv)["WENT-QUIET"]
    assert f.severity == "RED" and rv.rules[0]["verdict"] == "Repair" and rv.coverage[0]["key"] == "stopped" and rv.decisions[0]["decision"].startswith("Put back")
    d, rv = build(tmp_path, policies=[p], matches=before + [m(50 + i, day=1 + i) for i in range(12)])
    assert "WENT-QUIET" not in codes(rv)
    d, rv = build(tmp_path, matches=before)                                                           # with no change, silence is not a verdict
    assert "WENT-QUIET" not in codes(rv)


def test_known_to_be_wrong_is_a_minimum(tmp_path):
    ms = [m(i, verdict="Wrong") for i in range(3)] + [m(3 + i, outcome="Reported as a mistake") for i in range(3)] + [m(6, outcome="Reported as a mistake", verdict="Right")] + [m(7 + i) for i in range(5)]
    d, rv = build(tmp_path, matches=ms)
    x = rv.rules[0]
    assert (x["wrong"], x["wrong_pct"], x["looked_at"], x["verdict"]) == (6, 50.0, 4, "Tune") and codes(rv)["TOO-WRONG"].severity == "RED"      # the reviewer goes before the person
    d, rv = build(tmp_path, matches=ms[:5])
    assert "TOO-WRONG" not in codes(rv)                                                               # five matches are not enough to judge


@pytest.mark.parametrize("age,right,wrong,verdict", [(60, 19, 1, "Turn on"), (60, 15, 5, "Tune"), (60, 5, 0, "Look at a sample"), (5, 20, 0, "Wait")])
def test_simulation(tmp_path, age, right, wrong, verdict):
    ms = [m(i, day=1 + i / 3, verdict="Right" if i < right else "Wrong" if i < right + wrong else "") for i in range(40)]
    d, rv = build(tmp_path, policies=[("P", "TestWithNotifications", f"{REVIEW - timedelta(days=age):%Y-%m-%d}", "", "Exchange", "Ana")], matches=ms)
    assert rv.rules[0]["verdict"] == verdict and ("STUCK-IN-TEST" in codes(rv)) == (age > 30)
    assert bool(rv.decisions) == (verdict == "Turn on") and len(rv.sample) == (15 if verdict == "Look at a sample" else 0)


def test_silent_one_item_and_overrides(tmp_path):
    d, rv = build(tmp_path, rules=[R, ("P", "Mute", "IBAN", "Audit", "Low", "No")], matches=[m(i, item="same" if i < 10 else "", outcome="Override" if i < 15 else "", reason="ok") for i in range(24)])
    assert {"SILENT", "ONE-ITEM", "OVERRIDE-HABIT", "EMPTY-REASONS"} <= set(codes(rv)) and "«ok» (15)" in codes(rv)["EMPTY-REASONS"].text
    assert [says_nothing(x) for x in ("", ".", "OK", "urgent", "Sent to the lawyer")] == [True, True, True, True, False]


def test_large_items_that_left(tmp_path):
    big = m(1, day=9, outcome="Override", outside="Yes", count=900, reason="ok")
    d, rv = build(tmp_path, matches=[big, m(2, outcome="Override", outside="Yes", count=99), m(3, outcome="Override", count=900)])
    assert [x["match"] for x in rv.left] == ["M1"] and codes(rv)["LEFT-UNSEEN"].due == datetime(2026, 12, 23, 17)
    d, rv = build(tmp_path, matches=[big], alerts=[("A1", "2026-12-13", "P", "R", "M1", "High", "Resolved", "Luis")])
    assert rv.left[0]["looked_at"] == "yes" and "LEFT-UNSEEN" not in codes(rv)
    d, rv = build(tmp_path, policies=[("P", "TestWithNotifications", "2026-12-20", "", "Exchange", "Ana")], matches=[big])
    assert rv.left == []                                                                               # in simulation nobody has to go past anything


def test_alerts_exclusions_and_owners(tmp_path):
    d, rv = build(tmp_path, policies=[P[:5] + ("",)], rules=[R[:5] + ("No",)], alerts=[("A1", "2026-12-18", "P", "R", "", "High", "New", ""), ("A2", "2026-12-20", "P", "R", "", "High", "New", "Luis"), ("A3", "2026-12-01", "P", "R", "", "Medium", "New", "Luis")],
                  exclusions=[("P", "Seville", 140, "Migration", "2026-09-30"), ("P", "Robot", "", "", ""), ("P", "Auditors", 6, "Audit", "2027-02-28")])
    old = [f for f in rv.findings if f.code == "OLD-ALERTS"]
    assert [(f.severity, f.text.split()[0]) for f in old] == [("RED", "1"), ("AMBER", "1")] and {"NO-OWNER", "NO-ALERT", "NOT-ASSIGNED", "EXCLUSION-NO-DATE"} <= set(codes(rv))
    assert codes(rv)["EXCLUSION-EXPIRED"].severity == "RED" and not any("Auditors" in f.text for f in rv.findings)


def test_labels(tmp_path):
    d, rv = build(tmp_path, sites=[("Medical", "Ana", 1000, 200, 700, "Yes"), ("Brokers", "", 1000, 900, 600, "No"), ("Marketing", "Luis", 100, 50, 1, "No")])
    assert [(f.subject, f.severity) for f in rv.findings if f.code == "NO-LABEL"] == [("Medical", "RED"), ("Brokers", "AMBER")] and "Marketing (50 %)" in codes(rv)["FEW-LABELS"].text and "Brokers" in codes(rv)["SITE-NO-OWNER"].text


def test_what_is_left_out_of_the_count(tmp_path):
    d, rv = build(tmp_path, matches=[m(1), m(2, day=45), m(3, rule="Deleted")])
    assert (len(d.matches), d.outside_period, d.unknown) == (1, 1, 1)
    with pytest.raises(ValueError, match="CHECK"):
        build(tmp_path, rules=[("P", "R", "CHECK", "Block", "High", "Yes")])
    with pytest.raises(ValueError, match="not in policies.csv"):
        build(tmp_path, rules=[("Other", "R", "Card", "Block", "High", "Yes")])


def _event(i, op, **kw):
    return {"Id": f"id{i}", "CreationTime": f"2026-12-0{i}T10:00:00", "Operation": op, "UserId": "ana@example.com"} | kw


def test_the_audit_converter_keeps_no_personal_data(tmp_path):
    def policy(rid="AA"):
        info = {"SensitiveInformationTypeName": "Credit Card Number", "Count": 9, "UniqueCount": 7, "SensitiveInformationDetections": {"DetectedValues": [{"Name": "4111111111111111", "Value": "card 4111111111111111"}]}}
        return [{"PolicyName": "P", "Rules": [{"RuleId": rid, "RuleName": "R", "RuleMode": "Enable", "ConditionsMatched": {"SensitiveInformation": [info]}}]}]
    file = {"FilePathUrl": "https://x/Report Maria Lopez.docx", "UniqueId": "u1", "DocumentLastModifier": "maria@example.com", "IsViewableByExternalUsers": True}
    rows = [_event(1, "DlpRuleMatch", Workload="SharePoint", SharePointMetaData=file, PolicyDetails=policy()),
            _event(2, "DlpRuleMatch", Workload="Exchange", ExchangeMetaData={"From": "ana@example.com", "To": ["x@other.org"], "Subject": "Private", "MessageID": "m1"}, PolicyDetails=policy(),
                   ExceptionInfo=json.dumps({"FalsePositive": True, "Rules": ["aa"]})),
            _event(3, "DlpRuleUndo", Workload="SharePoint", SharePointMetaData=file, PolicyDetails=policy(), ExceptionInfo={"Reason": "Override", "Justification": "Sent to the lawyer", "Rules": ["AA"]}),
            _event(4, "DlpRuleMatch", Workload="Exchange", ExchangeMetaData={"From": "ana@example.com", "To": ["b@example.com"], "MessageID": "m2"}, PolicyDetails=policy()),
            _event(5, "DlpRuleUndo", Workload="SharePoint", SharePointMetaData=file, PolicyDetails=policy(), ExceptionInfo={"Reason": "Document Change", "Rules": ["AA"]}), _event(6, "FileAccessed")]
    src = tmp_path / "audit.csv"
    with open(src, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["CreationDate", "UserIds", "AuditData"])
        w.writerows([r["CreationTime"], r["UserId"], json.dumps(r)] for r in rows + rows[:1])          # the same record twice
    (tmp_path / "people.csv").write_text("Address,Department\nmaria@example.com,Claims\n", encoding="utf-8")
    assert audit.main([str(src), "--domain", "example.com", "--departments", str(tmp_path / "people.csv"), "--out", str(tmp_path / "matches.csv")]) == 0
    text = (tmp_path / "matches.csv").read_text(encoding="utf-8")
    assert not any(x in text.lower() for x in ("4111", "maria", "ana@", "private", "example.com", "other.org", "lopez"))
    got = list(csv.DictReader(text.splitlines()))
    assert [(r["Location"], r["Department"], r["Outside"], r["Outcome"], r["Count"]) for r in got] == [("SharePoint", "Claims", "Yes", "Override", "7"), ("Exchange", "", "Yes", "Reported as a mistake", "7"), ("Exchange", "", "No", "", "7")]
    assert got[0]["Justification"] == "Sent to the lawyer" and got[1]["Person"] == got[2]["Person"] != got[0]["Person"]


def test_the_demo(tmp_path, capsys):
    assert main(["demo", "--data", str(tmp_path / "d"), "--out", str(tmp_path / "o")]) == 0
    assert "RED: 6 of 15 protected as agreed (40 %), 7 policies (2 in simulation), 930 matches, 3 large items" in capsys.readouterr().out
    assert {p.name for p in (tmp_path / "o").iterdir()} == {"report.html", "dlp-pack.md", "findings.csv", "actions.csv", *OUTPUTS}
    page = (tmp_path / "o" / "report.html").read_text(encoding="utf-8")
    assert "http" not in page and ">P-0" not in page and " P-0" not in page                                                    # nothing from outside, and nobody
    first = {p.name: p.read_bytes() for p in (tmp_path / "o").iterdir()}
    run(tmp_path / "d", tmp_path / "o")
    assert first == {p.name: p.read_bytes() for p in (tmp_path / "o").iterdir()}
    for p in (tmp_path / "d").iterdir():
        assert p.read_bytes() == (ROOT / "sample_data" / p.name).read_bytes()


def test_errors(tmp_path, capsys):
    assert main(["review", str(tmp_path)]) == 2 and "policies.csv not found" in capsys.readouterr().err
    simulate.write(tmp_path)
    assert main(["review", str(tmp_path), "--out", str(tmp_path / "o"), "--title", "A <b> title"]) == 0 and "A &lt;b&gt; title" in (tmp_path / "o" / "report.html").read_text(encoding="utf-8")

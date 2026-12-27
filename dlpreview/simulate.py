"""The fictional demo: Humongous Insurance, an insurer that sells health, home and travel cover. Everything is made up, and the
problems are placed on purpose. Always the same data."""
from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

REVIEW = datetime(2026, 12, 22, 9, 0)
START = datetime(2026, 11, 22)
ICD, IBAN, CARD = "International Classification of Diseases (ICD-10-CM)", "International Banking Account Number (IBAN)", "Credit Card Number"
PASS, DNI = "Spain Passport Number", "Spain DNI"

POLICIES = [("Health data by mail", "Enable", "2025-03-10", "2026-05-18", "Exchange", "Head of claims", "Medical reports of the claims"),
            ("Health data in files", "TestWithoutNotifications", "2026-08-04", "2026-08-04", "SharePoint;OneDrive", "Head of claims", "The same, in SharePoint and OneDrive"),
            ("Identity documents", "Enable", "2025-06-02", "2026-02-11", "Exchange;Teams", "Head of travel", "Passports and ID cards"),
            ("Bank and card data", "Enable", "2025-01-20", "2026-12-04", "Exchange;SharePoint", "Finance director", "Accounts and cards of the customers"),
            ("Copies to USB", "TestWithNotifications", "2026-12-09", "2026-12-09", "Devices", "Purview administrator", "Files copied from laptops"),
            ("Confidential label", "Enable", "2025-09-15", "2025-09-15", "Exchange;SharePoint;OneDrive", "Legal director", "What has the label does not go out"),
            ("GDPR template 2023", "Enable", "2023-11-06", "2023-11-06", "Exchange;SharePoint", "", "Made from a template, before the others")]
RULES = [("Health data by mail", "Many records", ICD, "Block with override", "High", "Yes", "2026-05-18", "True"),
         ("Health data by mail", "A few records", ICD, "Policy tip", "Low", "No", "2025-03-10", "True"),
         ("Health data in files", "Shared outside", ICD, "Block", "High", "Yes", "2026-08-04", "True"),
         ("Identity documents", "Passport number", PASS, "Block with override", "Medium", "Yes", "2026-02-11", "True"),
         ("Identity documents", "ID card number", DNI, "Policy tip", "Low", "No", "2025-06-02", "True"),
         ("Bank and card data", "Card number", CARD, "Block", "High", "Yes", "2026-12-04", "True"),
         ("Bank and card data", "Bank account", IBAN, "Block with override", "Medium", "Yes", "2025-01-20", "True"),
         ("Copies to USB", "Health data to USB", ICD, "Block with override", "High", "Yes", "2026-12-09", "True"),
         ("Copies to USB", "Card number to USB", CARD, "Block", "High", "Yes", "2026-12-09", "True"),
         ("Confidential label", "Confidential to the outside", "Confidential", "Block", "Medium", "No", "2025-09-15", "True"),
         ("GDPR template 2023", "EU personal data", "EU National Identification Number", "Audit", "Low", "No", "2023-11-06", "True")]
REQUIRED = [("Health data", "Mail", "Block with override", "Article 9 of GDPR"), ("Health data", "SharePoint", "Block", "Article 9 of GDPR"), ("Health data", "OneDrive", "Block", "Article 9 of GDPR"),
            ("Health data", "Devices", "Block with override", "Article 9 of GDPR"), ("Health data", "Teams", "Block with override", "the claims team works in Teams since June"),
            ("Card number", "Mail", "Block", "PCI DSS"), ("Card number", "SharePoint", "Block", "PCI DSS"), ("Card number", "Devices", "Block", "PCI DSS"),
            ("Bank account", "Mail", "Block with override", ""), ("Bank account", "SharePoint", "Block with override", ""),
            ("Identity documents", "Mail", "Block with override", ""), ("Identity documents", "Teams", "Block with override", ""),
            ("Confidential label", "Mail", "Block", ""), ("Confidential label", "SharePoint", "Block", ""), ("Confidential label", "OneDrive", "Block", "")]
EXCLUSIONS = [("Health data by mail", "Claims centre in Seville", 140, "Migration of the claims application", "2026-09-30"),
              ("Bank and card data", "Payments robot account", 0, "Sends the refund file to the bank every night", ""),
              ("Confidential label", "External auditors", 6, "Audit of 2026", "2027-02-28")]
SITES = [("Medical reports", "Head of claims", 18400, 4120, 6310, "Yes"), ("Travel claims", "Head of travel", 22700, 19850, 410, "No"), ("Finance", "Finance director", 9600, 8930, 85, "No"),
         ("Brokers portal", "", 5200, 2650, 940, "No"), ("Human resources", "HR director", 7100, 6480, 60, "No"), ("Marketing", "Head of marketing", 13900, 9310, 12, "Yes"),
         ("Actuarial", "Head of actuarial", 3300, 2870, 140, "No")]
AREAS = {"Claims": 6, "Travel": 5, "Customer service": 4, "Finance": 2, "Brokers": 2}
GOOD = ["Asked for by the customer", "Report for the hospital", "Sent to the assigned lawyer", "Answer to the claim, by phone agreed", "Second opinion for the doctor", "File for the repair company"]
BAD = ["ok", "ok", "ok", "urgent", "customer", ".", "work", ""]


def _work(rnd, a: datetime, b: datetime) -> datetime:
    while True:
        t = a + timedelta(minutes=rnd.randrange(int((b - a).total_seconds() // 60)))
        if t.weekday() < 5 and 8 <= t.hour < 19 and not (t.month == 12 and t.day in (7, 8)):
            return t


def build() -> dict:
    rnd = random.Random(85)
    out, n = [], 0

    def make(policy, rule, info, where, k, a=START, b=REVIEW, over=0.0, false=0.0, wrong=0, right=0, outside=0.7, counts=(1, 9), people=40, area=None, item=None, weak=0.4):
        nonlocal n
        new = []
        for i in range(k):
            n += 1
            dep = area or rnd.choices(list(AREAS), AREAS.values())[0]
            x = rnd.random()
            what = "Override" if x < over else "Reported as a mistake" if x < over + false else ""
            new.append({"Match": n, "Time": _work(rnd, a, b), "Policy": policy, "Rule": rule, "Location": rnd.choice(where), "Department": dep, "Person": f"P-{rnd.randrange(people) + 1 + 60 * list(AREAS).index(dep):03d}",
                        "Item": item or f"item-{rnd.randrange(16 ** 6):06x}", "Information": info, "Count": rnd.randint(*counts), "Outside": "Yes" if rnd.random() < outside else "No", "Outcome": what,
                        "Justification": (rnd.choice(BAD) if rnd.random() < weak else rnd.choice(GOOD)) if what == "Override" else "", "Verdict": ""})
        for i, r in enumerate(rnd.sample(new, wrong + right)):
            r["Verdict"] = "Wrong" if i < wrong else "Right"
        out.extend(new)
        return new
    make("Health data by mail", "Many records", ICD, ["Exchange"], 58, over=0.42, false=0.03, right=14, wrong=1, counts=(10, 80), weak=0.35)
    make("Health data by mail", "A few records", ICD, ["Exchange"], 163, false=0.02, right=8)
    make("Health data in files", "Shared outside", ICD, ["SharePoint", "SharePoint", "OneDrive"], 121, right=23, wrong=1, outside=1, counts=(1, 60))
    # the claim references of the company are three letters and six digits, like a passport, and the form has a line for the passport number
    make("Identity documents", "Passport number", PASS, ["Exchange", "Exchange", "Exchange", "Teams"], 214, over=0.55, false=0.27, wrong=71, right=11, people=30, area="Travel", weak=0.6)
    make("Identity documents", "ID card number", DNI, ["Exchange", "Teams"], 187, false=0.03, right=9, wrong=1)
    # the rule was changed on 4 December, and since then it finds nothing
    make("Bank and card data", "Card number", CARD, ["Exchange", "SharePoint"], 37, b=datetime(2026, 12, 4), false=0.05, right=6, counts=(1, 4))
    make("Bank and card data", "Bank account", IBAN, ["Exchange", "SharePoint"], 64, over=0.25, false=0.04, right=7, weak=0.2)
    make("Bank and card data", "Bank account", IBAN, ["SharePoint"], 31, right=1, outside=0, item="item-7c04e1", area="Finance", people=2)
    make("Copies to USB", "Health data to USB", ICD, ["Endpoint"], 26, a=datetime(2026, 12, 9), outside=0)
    make("Copies to USB", "Card number to USB", CARD, ["Endpoint"], 3, a=datetime(2026, 12, 9), outside=0)
    make("Confidential label", "Confidential to the outside", "Confidential", ["Exchange", "SharePoint"], 22, right=4, outside=1, counts=(1, 1))
    big = [("2026-11-26 17:52", "Claims", 2340, "ok", ""), ("2026-12-03 09:14", "Brokers", 610, "customer", ""), ("2026-12-10 12:40", "Claims", 180, "Report for the hospital", "Right"), ("2026-12-16 18:21", "Customer service", 145, "", "")]
    left = []
    for t, dep, k, why, v in big:
        n += 1
        left.append({"Match": n, "Time": datetime.fromisoformat(t), "Policy": "Health data by mail", "Rule": "Many records", "Location": "Exchange", "Department": dep, "Person": f"P-{n:03d}", "Item": f"item-{n:06x}",
                     "Information": ICD, "Count": k, "Outside": "Yes", "Outcome": "Override", "Justification": why, "Verdict": v})
    out += left
    out.sort(key=lambda r: (r["Time"], r["Match"]))
    ref = {}
    for i, r in enumerate(out, 1):
        ref[r["Match"]] = r["Match"] = f"M-{i:04d}"
    alerts = []

    def alert(r, sev, status, who):
        alerts.append({"Alert": "", "Opened": r["Time"] + timedelta(minutes=4), "Policy": r["Policy"], "Rule": r["Rule"], "Match": r["Match"], "Severity": sev, "Status": status, "AssignedTo": who})
    for r in out:
        old = (REVIEW - r["Time"]).days
        if r in left:
            alert(r, "High", "Resolved" if r["Verdict"] else "New", "Analyst 1" if r["Verdict"] else "")
        elif r["Rule"] in {"Many records", "Card number"}:
            done = bool(r["Verdict"]) or rnd.random() < (0.9 if old > 3 else 0.3)
            alert(r, "High", "Resolved" if done else "In progress", rnd.choice(["Analyst 1", "Analyst 2"]))
        elif r["Rule"] in {"Passport number", "Bank account"} and r["Item"] != "item-7c04e1" and (r["Verdict"] or rnd.random() < 0.35):
            done = bool(r["Verdict"]) or rnd.random() < 0.45
            alert(r, "Medium", "Resolved" if done else "New", "Analyst 2" if done or rnd.random() < 0.4 else "")
    for i, a in enumerate(alerts, 1):
        a["Alert"] = f"DLP-{i:04d}"
    return {"matches": out, "alerts": alerts}


def _csv(path: Path, head: list[str], rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows([f"{v:%Y-%m-%d %H:%M}" if isinstance(v, datetime) else v for v in r] for r in rows)


def write(folder: Path) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    x = build()
    _csv(folder / "policies.csv", ["Policy", "Mode", "Created", "Changed", "Locations", "Owner", "Purpose"], POLICIES)
    _csv(folder / "rules.csv", ["Policy", "Rule", "Information", "Action", "Severity", "Alert", "Changed", "Enabled"], RULES)
    for name in ("matches", "alerts"):
        _csv(folder / f"{name}.csv", list(x[name][0]), [r.values() for r in x[name]])
    _csv(folder / "required.csv", ["Information", "Location", "Action", "Why"], REQUIRED)
    _csv(folder / "exclusions.csv", ["Policy", "Excluded", "People", "Reason", "Until"], EXCLUSIONS)
    _csv(folder / "sites.csv", ["Site", "Owner", "Files", "Labelled", "SensitiveNoLabel", "SharedOutside"], SITES)
    (folder / "settings.json").write_text(json.dumps({
        "organisation": "Humongous Insurance", "review": f"{REVIEW:%Y-%m-%d %H:%M}", "days": 30, "test_days": 30, "wrong_red": 40, "big": 100, "label_target": 80, "exposed": 500,
        "alert_days": {"High": 3, "Medium": 10, "Low": 30},
        "groups": {"Health data": [ICD], "Card number": [CARD], "Bank account": [IBAN], "Identity documents": [PASS, DNI], "Confidential label": ["Confidential"]},
        "holidays": ["2026-12-25", "2027-01-01", "2027-01-06"],
        "owners": {"dlp": "Purview administrator", "privacy": "Data protection officer", "desk": "Security operations", "sites": "SharePoint team"}}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

"""Loading: the policies (policies.csv), their rules (rules.csv), the matches of the period (matches.csv, from the audit log),
the alerts (alerts.csv), what has to be protected and where (required.csv), the exclusions (exclusions.csv) and the labels by
site (sites.csv). Forgiving column names. policies.csv, rules.csv and matches.csv are required. No file has to carry the
name of a person or the value that was found, and nothing here reads them if it does."""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

POLICY = {"policy": ["Policy", "Name", "PolicyName"], "mode": ["Mode", "State", "Status"], "created": ["Created", "WhenCreatedUTC", "WhenCreated"],
          "changed": ["Changed", "WhenChangedUTC", "WhenChanged", "LastModified"], "locations": ["Locations", "Workload", "Location"],
          "owner": ["Owner", "Responsible"], "purpose": ["Purpose", "Comment", "Description"]}
RULE = {"policy": ["Policy", "ParentPolicyName", "PolicyName"], "rule": ["Rule", "Name", "RuleName"], "information": ["Information", "SensitiveInfo", "InfoType"],
        "action": ["Action"], "severity": ["Severity", "ReportSeverityLevel"], "alert": ["Alert", "GenerateAlert"], "changed": ["Changed", "WhenChangedUTC", "WhenChanged"],
        "enabled": ["Enabled"]}
MATCH = {"id": ["Match", "Id", "MatchId", "RecordId"], "time": ["Time", "CreationTime", "Happened", "Date"], "policy": ["Policy", "PolicyName"], "rule": ["Rule", "RuleName"],
         "location": ["Location", "Workload"], "department": ["Department", "Area"], "person": ["Person", "PersonRef"], "item": ["Item", "ItemRef"],
         "information": ["Information", "InfoType", "SensitiveInformationTypeName"], "count": ["Count", "UniqueCount", "Instances"], "outside": ["Outside", "External"],
         "outcome": ["Outcome", "UserAction"], "reason": ["Reason", "Justification"], "verdict": ["Verdict", "Classification"]}
ALERT = {"alert": ["Alert", "AlertId", "Id"], "opened": ["Opened", "Created", "Time"], "policy": ["Policy", "PolicyName"], "rule": ["Rule", "RuleName"], "match": ["Match", "MatchId"],
         "severity": ["Severity"], "status": ["Status", "State"], "assigned": ["Assigned", "AssignedTo", "Owner"]}
REQUIRED = {"information": ["Information", "Data", "InfoType"], "location": ["Location", "Where"], "action": ["Action", "Minimum", "MinimumAction"], "why": ["Why", "Reason"]}
EXCLUSION = {"policy": ["Policy", "PolicyName"], "what": ["What", "Excluded", "Exclusion"], "people": ["People", "Users", "Members"], "reason": ["Reason", "Why"],
             "until": ["Until", "Expires", "Review"]}
SITE = {"site": ["Site", "Name", "Url"], "owner": ["Owner"], "files": ["Files", "Total"], "labelled": ["Labelled", "Labeled", "WithLabel"],
        "exposed": ["SensitiveNoLabel", "Sensitive without label", "SensitiveUnlabelled"], "outside": ["Outside", "SharedOutside", "External"]}
FILES = {"policies.csv": "Policies", "rules.csv": "Rules", "matches.csv": "Matches", "alerts.csv": "Alerts", "required.csv": "What has to be protected",
         "exclusions.csv": "Exclusions", "sites.csv": "Sites"}

# from the weakest to the strongest
LEVELS = {"audit": 0, "tip": 1, "override": 2, "block": 3}
LEVEL_NAME = {0: "only records it", 1: "shows a tip", 2: "blocks, with override", 3: "blocks"}


def norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def parse_dt(v) -> datetime | None:
    s = str(v or "").strip().replace("Z", "")
    if "." in s and ":" in s:
        s = s.split(".")[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def num(v) -> int:
    s = re.sub(r"[^\d-]", "", str(v or ""))
    return int(s) if s not in ("", "-") else 0


def yes(v) -> bool:
    return norm(v) in {"yes", "y", "true", "1", "si", "x"}


def mode(v) -> str:
    """on, test or off, from what the portal or PowerShell says."""
    t = norm(v).replace(" ", "")
    if "test" in t or "simul" in t:
        return "test"
    return "off" if any(w in t for w in ("disable", "off", "pending")) else "on"


def level(v) -> int:
    t = norm(v)
    if "overr" in t:
        return 2
    if "block" in t:
        return 3
    return 1 if any(w in t for w in ("tip", "warn", "notif")) else 0


def location(v) -> str:
    t = norm(v)
    for name, words in {"Mail": ("mail", "exchange"), "SharePoint": ("sharepoint",), "OneDrive": ("onedrive",), "Teams": ("teams",), "Devices": ("device", "endpoint")}.items():
        if any(w in t for w in words):
            return name
    return str(v or "").strip()


def many(v) -> list[str]:
    return [x.strip() for x in re.split(r"[;|]", str(v or "")) if x.strip()]


@dataclass
class Policy:
    name: str
    mode: str = "on"
    created: datetime | None = None
    changed: datetime | None = None
    locations: list = field(default_factory=list)
    owner: str = ""
    purpose: str = ""


@dataclass
class Rule:
    policy: str
    name: str
    information: list = field(default_factory=list)
    level: int = 0
    severity: str = "Low"
    alert: bool = False
    changed: datetime | None = None
    enabled: bool = True

    @property
    def key(self) -> tuple:
        return norm(self.policy), norm(self.name)


@dataclass
class Match:
    id: str
    time: datetime
    policy: str
    rule: str
    location: str = ""
    department: str = ""
    person: str = ""
    item: str = ""
    information: str = ""
    count: int = 1
    outside: bool = False
    outcome: str = ""                         # override, false (reported as a mistake) or nothing
    reason: str = ""
    verdict: str = ""                         # right or wrong, when somebody has looked at it

    @property
    def key(self) -> tuple:
        return norm(self.policy), norm(self.rule)

    @property
    def wrong(self) -> bool:
        """What the reviewer says goes before what the person says."""
        return self.verdict == "wrong" or (self.outcome == "false" and self.verdict != "right")


@dataclass
class Settings:
    organisation: str = "Our organisation"
    review: datetime = field(default_factory=lambda: datetime.now().replace(second=0, microsecond=0))
    days: int = 30                            # the period
    test_days: int = 30                       # longest time for a policy in simulation
    test_min_days: int = 14                   # shortest one before turning it on
    sample: int = 20                          # matches somebody has to look at before turning it on
    sample_wrong: float = 10.0                # % wrong allowed in that sample
    wrong_red: float = 40.0                   # % of the matches of a rule known to be wrong
    wrong_amber: float = 20.0
    min_matches: int = 10                     # below this a rule is not judged
    override_pct: float = 50.0
    weak_pct: float = 30.0                    # overrides with a reason that says nothing
    big: int = 100                            # records in one item that leaves
    quiet_pct: float = 20.0                   # daily matches left after a change
    silent_days: int = 60
    noisy_pct: float = 25.0                   # of the matches of a rule, from one item
    alert_days: dict = field(default_factory=lambda: {"High": 3, "Medium": 10, "Low": 30})
    label_target: float = 80.0
    exposed: int = 500                        # sensitive files with no label in one site
    exclusion_people: int = 100
    groups: dict = field(default_factory=dict)   # the name the organisation uses: the sensitive information types in it
    holidays: list = field(default_factory=list)
    owners: dict = field(default_factory=lambda: {"dlp": "Purview administrator", "privacy": "Data protection officer", "desk": "Security operations", "sites": "SharePoint team"})

    @property
    def start(self) -> datetime:
        return self.review.replace(hour=0, minute=0, second=0) - timedelta(days=self.days)


@dataclass
class Data:
    policies: list[Policy]
    rules: list[Rule]
    matches: list[Match]
    alerts: list[dict] = field(default_factory=list)
    required: list[dict] = field(default_factory=list)
    exclusions: list[dict] = field(default_factory=list)
    sites: list[dict] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    files: dict = field(default_factory=dict)
    outside_period: int = 0
    unknown: int = 0


def _rows(path: Path, aliases: dict) -> list[dict]:
    """The rows with our own column names; any other column is not read."""
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8-sig")
    head = text.split("\n", 1)[0]
    rows = list(csv.DictReader(text.splitlines(keepends=True), delimiter="," if head.count(",") >= head.count(";") else ";"))
    lower = {norm(f): f for f in (rows[0] if rows else {}) if f}
    pick = {k: next((lower[norm(n)] for n in names if norm(n) in lower), None) for k, names in aliases.items()}
    return [{k: str(r.get(col) or "").strip() if col else "" for k, col in pick.items()} for r in rows]


def _settings(path: Path) -> Settings:
    s = Settings()
    if path.exists():
        for k, v in json.loads(path.read_text(encoding="utf-8")).items():
            if k == "review":
                s.review = parse_dt(v) or s.review
            elif k in {"owners", "alert_days"} and isinstance(v, dict):
                getattr(s, k).update(v)
            elif hasattr(Settings(), k) and k != "start":
                setattr(s, k, v)
    return s


def _outcome(v) -> str:
    t = norm(v)
    return "override" if "overr" in t else "false" if "false" in t or "mistake" in t or "wrong" in t else ""


def _verdict(v) -> str:
    t = norm(v)
    return "wrong" if "wrong" in t or "false" in t else "right" if "right" in t or "true" in t else ""


def load(folder: Path) -> Data:
    folder = Path(folder)
    for need in ("policies.csv", "rules.csv", "matches.csv"):
        if not (folder / need).exists():
            raise FileNotFoundError(f"{folder / need} not found: see docs/data-format.md")
    d = Data([], [], [], settings=_settings(folder / "settings.json"))
    s = d.settings

    def read(name, aliases, *need):
        if not (folder / name).exists():
            return []
        rows = [r for r in _rows(folder / name, aliases) if all(r[k] for k in need)]
        d.files[name] = len(rows)
        return rows
    d.policies = [Policy(r["policy"], mode(r["mode"]), parse_dt(r["created"]), parse_dt(r["changed"]), [location(x) for x in many(r["locations"].replace(",", ";"))], r["owner"], r["purpose"])
                  for r in read("policies.csv", POLICY, "policy")]
    known = {norm(p.name) for p in d.policies}
    for r in read("rules.csv", RULE, "policy", "rule"):
        if norm(r["policy"]) not in known:
            raise ValueError(f"rules.csv: the policy «{r['policy']}» of «{r['rule']}» is not in policies.csv")
        if "CHECK" in (r["action"], r["information"]):
            raise ValueError(f"rules.csv: write the action and the information of «{r['rule']}», which say CHECK")
        d.rules.append(Rule(r["policy"], r["rule"], many(r["information"]), level(r["action"]), r["severity"].capitalize() or "Low", yes(r["alert"]), parse_dt(r["changed"]),
                            not r["enabled"] or yes(r["enabled"])))
    keys = {r.key for r in d.rules}
    for n, r in enumerate(read("matches.csv", MATCH, "time", "policy", "rule"), 1):
        t = parse_dt(r["time"])
        if t is None or not s.start <= t <= s.review:
            d.outside_period += 1
            continue
        m = Match(r["id"] or f"row {n}", t, r["policy"], r["rule"], location(r["location"]), r["department"], r["person"], r["item"], r["information"], max(num(r["count"]), 1),
                  yes(r["outside"]), _outcome(r["outcome"]), r["reason"], _verdict(r["verdict"]))
        if m.key not in keys:                 # a rule deleted or renamed since then
            d.unknown += 1
            continue
        d.matches.append(m)
    d.matches.sort(key=lambda m: (m.time, m.id))
    d.alerts = [{"alert": r["alert"], "opened": parse_dt(r["opened"]), "policy": r["policy"], "rule": r["rule"], "match": r["match"], "severity": r["severity"].capitalize() or "Low",
                 "closed": any(w in norm(r["status"]) for w in ("resolved", "closed", "dismissed")), "assigned": r["assigned"]}
                for r in read("alerts.csv", ALERT, "alert", "opened") if parse_dt(r["opened"])]
    d.required = [{"information": r["information"], "location": location(r["location"]), "level": level(r["action"]), "why": r["why"]}
                  for r in read("required.csv", REQUIRED, "information", "location")]
    d.exclusions = [{"policy": r["policy"], "what": r["what"], "people": num(r["people"]), "reason": r["reason"], "until": parse_dt(r["until"])}
                    for r in read("exclusions.csv", EXCLUSION, "policy", "what")]
    d.sites = [{"site": r["site"], "owner": r["owner"], "files": num(r["files"]), "labelled": min(num(r["labelled"]), num(r["files"])), "exposed": num(r["exposed"]), "outside": yes(r["outside"])}
               for r in read("sites.csv", SITE, "site")]
    return d


def today(d: Data) -> date:
    return d.settings.review.date()

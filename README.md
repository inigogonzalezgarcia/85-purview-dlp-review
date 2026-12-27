# Purview DLP Review

Most companies with Microsoft 365 have DLP policies, and very few can say what they protect today. Some are still in
simulation, one stopped working after a change, and people have learnt to press the button that sends it anyway. This tool
reads a month of matches and compares what is on with what was agreed. It answers:

- **Is it protected?** What the business said has to be protected, place by place, against the rules that are really on. A policy in simulation stops nothing, so it does not count.
- **Are the rules right?** How often each one is known to be wrong, which ones people go past every time, and which one **stopped finding anything after a change** with nobody noticing.
- **What left, and who looked at it?** The large items that went out with an override, the reasons nobody can check and the alerts nobody has answered.
- **Do the files have a label?** The sites with sensitive files, no label and people from outside.

Each rule gets one word: keep, tune, repair, turn on, wait, test it, or look at a sample. For the last one, it writes the
list of matches to look at.

Python 3.10+, standard library only. It runs with fictional demo data out of the box. A converter turns the export of the
Purview audit log into the matches and leaves out names, addresses, subjects, file names and the values that were found
([docs/audit-export.md](docs/audit-export.md)).

It sits next to [44-m365-copilot-readiness](https://github.com/inigogonzalezgarcia/44-m365-copilot-readiness), which looks at
the labels before turning Copilot on, [27-m365-tenant-governance-review](https://github.com/inigogonzalezgarcia/27-m365-tenant-governance-review),
for the tenant, and [74-exchange-online-mail-flow-review](https://github.com/inigogonzalezgarcia/74-exchange-online-mail-flow-review),
for the other ways a mail leaves.

![Report generated from the demo data](docs/report.webp)

## Why

A DLP policy does not break with an error. It breaks in silence, and in one of these ways:

- somebody raises a minimum to quieten a rule, and the rule goes quiet for ever;
- it was put in simulation in August "for a couple of weeks";
- a reference of the company looks like a passport number, and half the travel department gets a warning every day;
- the button to send it anyway asks for a reason, and the reason is "ok";
- a migration needed an exclusion until September, and it is December.

The portal shows each of these, on a different page. The review puts them next to what was agreed.

The rules are in `dlpreview/checks.py`, and the limits in `settings.json`.

## What it checks

| Area | Code | Finding | Severity |
|---|---|---|---|
| Is it protected? | NOT-COVERED | Something that was agreed and no policy looks for | RED |
| Is it protected? | ONLY-TEST | What is only looked at in simulation | RED |
| Is it protected? | WEAKER | It does less than was agreed | AMBER |
| Is it protected? | EXCLUSION-EXPIRED | An exclusion that should have ended | RED from 100 people |
| Is it protected? | EXCLUSION-NO-DATE | An exclusion with no end | AMBER |
| Is it protected? | STUCK-IN-TEST | More than 30 days in simulation, and whether it is ready | AMBER |
| Is it protected? | NO-OWNER | A policy nobody answers for | AMBER |
| Are the rules right? | WENT-QUIET | 20 % or less of its daily matches after a change | RED |
| Are the rules right? | TOO-WRONG | 20 % or more of its matches are known to be wrong | RED from 40 % if it blocks |
| Are the rules right? | OVERRIDE-HABIT | People go past it half of the time or more | AMBER |
| Are the rules right? | ONE-ITEM | One item makes a quarter of its matches | AMBER |
| Are the rules right? | SILENT | It has found nothing in the period | AMBER |
| What left? | LEFT-UNSEEN | 100 records or more out with an override, and nobody has looked | RED, for the next day |
| What left? | EMPTY-REASONS | 30 % or more of the overrides with a reason that says nothing | AMBER |
| What left? | OLD-ALERTS | Alerts over 3, 10 or 30 days, by severity | RED for High |
| What left? | NOT-ASSIGNED, NO-ALERT | Alerts with no name, and rules that block and tell nobody | AMBER |
| Do the files have a label? | NO-LABEL | 500 sensitive files or more with no label in one site | RED if it is shared outside |
| Do the files have a label? | FEW-LABELS, SITE-NO-OWNER | Sites under 80 %, and sites with nobody to ask | AMBER |

The limits are this tool's example of an organisation's own, not a standard.
[docs/data-format.md](docs/data-format.md) has every column, setting and calculation.

"Known to be wrong" is a minimum. It counts what a reviewer marked as wrong and what people reported, over all the matches.
Nobody has looked at the rest, and the report says so.

## Outputs

| File | What |
|---|---|
| `report.html` | The table of what was agreed and what is on, the decisions, the rules, every finding, what left, the alerts and the labels |
| `dlp-pack.md` | One page for the meeting with the business and the data protection officer |
| `coverage.csv`, `rules-review.csv` | The two tables, to compare with next month |
| `left-with-override.csv` | The large items that went out, with their alert |
| `sample.csv` | The matches to look at before deciding on a policy in simulation |
| `labels.csv` | The sites |
| `findings.csv`, `actions.csv` | Every finding with severity, owner and due date; the same as actions with a reference and a done column |

## Try it

```bash
git clone https://github.com/inigogonzalezgarcia/85-purview-dlp-review.git
cd 85-purview-dlp-review
python -m dlpreview demo
```

Open `output/report.html` and `output/dlp-pack.md`.

### The demo data

The demo is a made-up insurer, Humongous Insurance, that sells health, home and travel cover. It reviews 30 days, up to
Tuesday 22 December 2026: 7 policies, 11 rules and 930 matches.

Everything is fictional: the company, the policies and the figures. The problems are placed on purpose:

- **Card numbers:** the rule found 37 in 12 days. It was changed on 4 December, and since then it has found none. It is on.
- **Passport numbers:** the claim references of the company are three letters and six digits, like a Spanish passport, and the form has a line for the passport number. At least 45.8 % of the matches are wrong, and people go past the rule 56.5 % of the time.
- **Health data by mail:** 2,340 records went out on 26 November with the reason "ok". The alert is still new.
- **Health data in files:** in simulation for 140 days. Somebody looked at 24 matches and one was wrong. It could have been on since the summer.
- **Teams:** the claims team works there since June, and no policy looks for health data in it.
- **The claims centre in Seville:** 140 people left out of the main policy until 30 September, for a migration.
- **Medical reports:** 6,310 sensitive files with no label, in a site shared outside.

The result: **RED**; 6 of the 15 things that had to be protected are protected as agreed, with 8 red and 16 amber findings and
6 decisions.

## Use it with your own data

1. Write `required.csv` with the business: what has to be protected, where, and what the rule has to do. Fifteen rows are enough.
2. Export the policies and the rules. The script only reads, and it leaves blank what Purview does not know:
   ```powershell
   Connect-IPPSSession
   .\scripts\Export-DlpPolicies.ps1 -Out data
   ```
3. Export the audit log, convert it and run the review:
   ```bash
   python scripts/audit_to_matches.py audit-*.csv --domain example.com --out data/matches.csv
   python -m dlpreview review data/
   ```
4. Add the alerts, the exclusions and the sites as you get them.

[docs/dlp-review-runbook.md](docs/dlp-review-runbook.md) has the monthly cycle and what to do with each finding.

The two scripts have been tested with invented records and simulated commands, not with a real tenant. Check the first rows
against the portal.

The files describe what your company protects and where it does not. Keep them inside it:

- real files at the top level (`policies*.csv`, `rules*.csv`, `matches*.csv`, `alerts*.csv`, `required*.csv`, `exclusions*.csv`, `sites*.csv`, `audit*.csv`, `settings.json`, `data/`) and the `output/` folder are excluded from Git by `.gitignore`;
- only the fictional files in `sample_data/` are committed;
- the reasons people write are free text and are copied as they are: read them before you share `left-with-override.csv`;
- it is a review of rules, not of people. The report counts how many are affected and names nobody. Tell the works council or whoever represents them before you start, if your country asks for it.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions runs them on Python 3.10 and 3.12 on every push, checks that the committed sample data is what the simulator writes, and keeps the demo report and a screenshot as build artifacts.

17 tests: parsing; a clean period; what is protected, with groups and simulation; a rule that stops after a change; what is known to be wrong; the four answers for a policy in simulation; silent rules, one item and overrides; what left; alerts, exclusions and owners; labels; what is not counted; the audit converter and what it leaves out; the demo end to end; and the errors.

## Next steps

- Keep one test document for each rule, with false data, and send it after every change.
- Give each policy an owner from the business before the next one is created.
- Put the end date of an exclusion in the calendar the day it is made.
- Label what is already there before turning Copilot on.

## Background

Built from my work with Microsoft 365 as an administrator:

- Microsoft Purview: DLP policies and sensitivity labels;
- Exchange Online, SharePoint and Microsoft 365 administration;
- GDPR and ISO 27001 controls, and the evidence they ask for.

Written from scratch with fictional data; no employer data, systems or exports are used.

## Customisation and contact

Want this adapted to your environment? For example:

- the alerts read from Microsoft Defender or your SIEM;
- the matches of Copilot and of the browser next to the rest;
- the review sent to each business owner with only their part;
- the same for another DLP product.

Get in touch:

- Website (contact form): [inigogonzalezgarcia.github.io](https://inigogonzalezgarcia.github.io/about.html#contacto)
- LinkedIn: [linkedin.com/in/igonzalez93](https://www.linkedin.com/in/igonzalez93)

## License

MIT

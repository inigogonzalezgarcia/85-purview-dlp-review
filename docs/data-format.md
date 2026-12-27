# Data format

Three files are required: `policies.csv`, `rules.csv` and `matches.csv`. The rest are optional, and each one adds its part of
the report. The names of the columns are forgiving: the ones Purview and PowerShell use also work. Any other column is not
read.

## policies.csv

| Column | What |
|---|---|
| Policy | Its name |
| Mode | `Enable`, `TestWithNotifications`, `TestWithoutNotifications` or `Disable`; the words of the portal also work |
| Created, Changed | Dates. Without them there is no time in simulation and no before and after |
| Locations | `Exchange;SharePoint;OneDrive;Teams;Devices` |
| Owner | Somebody from the business. Purview does not have it |
| Purpose | What it is for |

## rules.csv

| Column | What |
|---|---|
| Policy, Rule | The policy has to be in `policies.csv` |
| Information | The sensitive information types or labels it looks for, separated by `;` |
| Action | `Audit`, `Policy tip`, `Block with override` or `Block` |
| Severity, Alert | High, Medium or Low; Yes or No |
| Changed, Enabled | The last change of the rule, and whether it is on |

## matches.csv

One row for each match of a rule. `scripts/audit_to_matches.py` writes it from the audit log.

| Column | What |
|---|---|
| Match | A reference. Without it, the number of the row |
| Time, Policy, Rule, Location | When, what and where |
| Department | The area. It is enough to know where to ask |
| Person, Item | A reference with no name. They are only counted |
| Information, Count | The type found and how many different ones |
| Outside | Whether it was going out of the organisation |
| Outcome | `Override`, `Reported as a mistake` or empty |
| Justification | What the person wrote |
| Verdict | `Right` or `Wrong`, when somebody has looked at it |

## The optional ones

| File | Columns |
|---|---|
| `required.csv` | Information, Location, Action (the least that was agreed), Why |
| `alerts.csv` | Alert, Opened, Policy, Rule, Match, Severity, Status, AssignedTo |
| `exclusions.csv` | Policy, Excluded, People, Reason, Until |
| `sites.csv` | Site, Owner, Files, Labelled, SensitiveNoLabel, SharedOutside |

`required.csv` is the one worth writing first. It is a page of decisions from the business, and without it the report cannot
say what is not protected.

## settings.json

| Setting | Default | What |
|---|---|---|
| `review`, `days` | now, 30 | The end of the period and its length. The audit log and activity explorer have their own limits |
| `groups` | | The name you use and the types in it: `"Health data": ["International Classification of Diseases (ICD-10-CM)"]` |
| `test_days`, `test_min_days` | 30, 14 | Longest and shortest time in simulation |
| `sample`, `sample_wrong` | 20, 10 | Matches to look at before turning a policy on, and the % that can be wrong |
| `wrong_amber`, `wrong_red`, `min_matches` | 20, 40, 10 | % known to be wrong, and the matches needed to judge a rule |
| `quiet_pct` | 20 | A rule has stopped when, after a change, it keeps this % of its daily matches or less |
| `override_pct`, `weak_pct` | 50, 30 | % of overrides, and % of them with a reason that says nothing |
| `big` | 100 | Records in one item to put it in the list of what left |
| `alert_days` | 3, 10, 30 | Days to answer a High, Medium or Low alert |
| `label_target`, `exposed` | 80, 500 | % of files with a label, and sensitive files with none in one site |
| `silent_days`, `noisy_pct`, `exclusion_people` | 60, 25, 100 | Age of a rule that finds nothing, weight of one item, people in an expired exclusion |
| `owners`, `holidays` | | Who gets each action, and the days that do not count |

## How it is calculated

- **Protected as agreed:** each row of `required.csv` counts when a rule that is on, in that location, does at least what was agreed. When the information is a group, every type in it has to be protected. A policy in simulation does not count, and neither does a rule that has stopped.
- **Known to be wrong:** what a reviewer marked as wrong, plus what people reported and no reviewer has marked as right. It is divided by all the matches, so the real figure can only be the same or higher.
- **Stopped after a change:** the last change of the rule or of its policy, with at least a week of the period on each side and enough matches before it.
- **Turn on:** every rule of the policy has its sample, inside the limit, and the shortest time has passed.
- **Looked at:** the match has a verdict, or its alert is closed.

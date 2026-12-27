# DLP review runbook

## When to use it

Every month, and a week after any change to a policy.

## Steps

1. **Export** the policies, the rules and the matches of the last 30 days, and convert them.
2. **Run it**, and start with "What left". It is the only part that cannot wait for the meeting.
3. **Repair** what stopped matching. Send a test document with false data before and after.
4. **Look at the sample** of each policy in simulation (`sample.csv`), write right or wrong, and run it again.
5. **Correct** the rule that is wrong most often. One each month is enough.
6. **Meet** with the business owners and the data protection officer, with `dlp-pack.md`. The six decisions first.
7. **Write down** what was accepted: who, why and until when.

## Verify

Take one match marked as an override and find it in activity explorer. Take one cell of the table that says "covered", send a
test document to an address of yours outside, and check that the rule does what the table says.

## Rollback

The tool changes nothing. Before changing a rule, export it with `Get-DlpComplianceRule`, and make the change in a copy of the
policy in simulation. If the new one is worse, turn it off and leave the old one.

## Escalation

An item that left and should not have goes to the data protection officer the same day. If it is a personal data breach, GDPR
gives 72 hours from when the organisation knows to notify the authority, unless there is unlikely to be a risk for people.

## What to do with each finding

| Code | Usual cause | What to do |
|---|---|---|
| NOT-COVERED | A new tool that nobody told security about | Add the location in simulation, or accept the risk by name |
| ONLY-TEST, STUCK-IN-TEST | Nobody wanted to be the one who turned it on | Look at 20 matches. The decision takes an hour |
| WEAKER | It was lowered during a complaint and never raised | Raise it, or change the agreement |
| EXCLUSION-EXPIRED, EXCLUSION-NO-DATE | A migration, a robot, a director | End it, or give it a name and a date |
| NO-OWNER | A template that came with the product | Find who would answer for the data, or turn it off |
| WENT-QUIET | A minimum raised, a condition added, a location removed | Compare with the export before the change |
| TOO-WRONG | A reference of your own that looks like the data | Add a condition that tells them apart, or an exact data match |
| OVERRIDE-HABIT | The job needs to send it and there is no other way | Give them the safe way first |
| ONE-ITEM | A list that somebody updates every day | Move it or label it, and leave the rule alone |
| SILENT | Nothing to find, or the wrong type of information | Send a test document |
| LEFT-UNSEEN | The alert arrived with 200 more | Ask today |
| EMPTY-REASONS | The text box accepts a full stop | Offer reasons to choose from |
| OLD-ALERTS, NOT-ASSIGNED | Nobody has the time in their job | One name for each week |
| NO-ALERT | The rule was copied from another one | Turn it on, with a threshold |
| NO-LABEL, FEW-LABELS | The default label came after the files | Auto-labelling for what is there, default label for what comes |
| SITE-NO-OWNER | The person who made it left | Find one before labelling |

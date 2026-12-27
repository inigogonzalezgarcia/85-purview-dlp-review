# From the audit log to matches.csv

The matches are in the unified audit log, in three record types: `ComplianceDLPExchange`, `ComplianceDLPSharePoint` and
`DLPEndpoint`.

1. Export them. In the Purview portal, **Audit**, with the three activities `DlpRuleMatch`, `DlpRuleUndo` and `DlpInfo`; or with PowerShell, a day at a time if there are many:
   ```powershell
   Connect-ExchangeOnline
   'ComplianceDLPExchange','ComplianceDLPSharePoint','DLPEndpoint' | ForEach-Object {
       Search-UnifiedAuditLog -StartDate 2026-11-22 -EndDate 2026-12-22 -RecordType $_ -SessionId "dlp-$_" -SessionCommand ReturnLargeSet -ResultSize 5000 |
           Select-Object CreationDate, UserIds, RecordType, AuditData | Export-Csv "audit-$_.csv" -NoTypeInformation -Encoding UTF8 }
   ```
   One call returns up to 5,000 records. Repeat it with the same `SessionId` until it returns none; one session reaches 50,000.
2. Convert them:
   ```bash
   python scripts/audit_to_matches.py audit-*.csv --domain example.com --departments people.csv --out data/matches.csv
   ```
3. Delete the export, or keep it where the investigation files are kept. It has names, subjects and, depending on your permissions, the values that were found.

## What it does with each record

| In the log | In matches.csv |
|---|---|
| `DlpRuleMatch` | One row for each rule that matched |
| `ExceptionInfo` in a mail | Override or reported as a mistake, in the same row |
| `DlpRuleUndo` with an override, `DlpInfo` | The same, on the last match of that file. When the reason is that the document or the policy changed, nothing is written |
| `UniqueCount` | The number of different values, from the type with the most |
| `UserId`, `From`, `To`, `Subject`, file name and path | Nothing. A number for the person and another for the item |
| `SensitiveInformationDetections` | Nothing. It is not even read |

The verdict and the alerts are not in these records. Export the alerts from the DLP alerts page, and write the verdict when
somebody looks at a match.

The field names come from the [DLP schema](https://learn.microsoft.com/office/office-365-management-api/office-365-management-activity-api-schema#dlp-schema)
of Microsoft. The converter has been tested with records written by hand from that schema, not with the log of a real tenant:
check the first ten rows against the portal.

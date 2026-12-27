<#
.SYNOPSIS
  Writes policies.csv, rules.csv and exclusions.csv from Microsoft Purview. It only reads.
.DESCRIPTION
  Needs the ExchangeOnlineManagement module and a role that can view DLP policies. Connect first:
      Connect-IPPSSession
      .\scripts\Export-DlpPolicies.ps1 -Out data
  Read the three files before you use them. The owner of each policy is not in Purview: write it by hand. When a rule uses groups of
  conditions, or restrictions for devices, its information or its action comes out as CHECK: open the rule and write what it does.
#>
param([string]$Out = 'data')
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$places = [ordered]@{ Exchange = 'ExchangeLocation'; SharePoint = 'SharePointLocation'; OneDrive = 'OneDriveLocation'; Teams = 'TeamsLocation'; Devices = 'EndpointDlpLocation' }
$policies = Get-DlpCompliancePolicy

$policies | ForEach-Object {
    $p = $_
    [pscustomobject]@{
        Policy    = $p.Name
        Mode      = $p.Mode
        Created   = if ($p.WhenCreatedUTC) { $p.WhenCreatedUTC.ToString('yyyy-MM-dd HH:mm') }
        Changed   = if ($p.WhenChangedUTC) { $p.WhenChangedUTC.ToString('yyyy-MM-dd HH:mm') }
        Locations = ($places.Keys | Where-Object { $p.($places[$_]) }) -join ';'
        Owner     = ''
        Purpose   = $p.Comment
    }
} | Export-Csv -Path (Join-Path $Out 'policies.csv') -NoTypeInformation -Encoding UTF8

$policies | ForEach-Object {
    $p = $_
    foreach ($place in $places.Keys) {
        foreach ($x in $p."$($places[$place])Exception") {
            [pscustomobject]@{ Policy = $p.Name; Excluded = "$($place): $($x.Name)"; People = ''; Reason = ''; Until = '' }
        }
    }
} | Export-Csv -Path (Join-Path $Out 'exclusions.csv') -NoTypeInformation -Encoding UTF8

$policies | ForEach-Object { Get-DlpComplianceRule -Policy $_.Name } | ForEach-Object {
    $names = @($_.ContentContainsSensitiveInformation | ForEach-Object { $_.name } | Where-Object { $_ })
    $action = if ($_.EndpointDlpRestrictions) { 'CHECK' } elseif ($_.BlockAccess -and $_.NotifyAllowOverride) { 'Block with override' } elseif ($_.BlockAccess) { 'Block' } elseif ($_.NotifyUser) { 'Policy tip' } else { 'Audit' }
    [pscustomobject]@{
        Policy      = $_.ParentPolicyName
        Rule        = $_.Name
        Information = if ($names) { $names -join ';' } else { 'CHECK' }
        Action      = $action
        Severity    = $_.ReportSeverityLevel
        Alert       = if ($_.GenerateAlert) { 'Yes' } else { 'No' }
        Changed     = if ($_.WhenChangedUTC) { $_.WhenChangedUTC.ToString('yyyy-MM-dd HH:mm') }
        Enabled     = -not $_.Disabled
    }
} | Export-Csv -Path (Join-Path $Out 'rules.csv') -NoTypeInformation -Encoding UTF8
Write-Host "Written in $Out. Look for CHECK in rules.csv, and add the owners in policies.csv."

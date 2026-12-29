$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$userName = Read-Host 'NiFi username'
$secret = Read-Host 'NiFi password' -AsSecureString
$credential = New-Object System.Management.Automation.PSCredential($userName,$secret)
$credential | Export-Clixml -LiteralPath runtime/nifi.xml
python scripts/api.py
if ($LASTEXITCODE -ne 0) {throw 'NiFi login check failed'}
Write-Host 'NiFi login verified for this Windows user.'

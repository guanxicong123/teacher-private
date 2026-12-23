[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('windows','server','all')][string]$Target,
    [Parameter(Mandatory)][string]$Version,
    [switch]$Plan,
    [switch]$Smoke
)
$ErrorActionPreference = 'Stop'
$cli = @((Join-Path $PSScriptRoot 'release.cjs'), $Target.ToLowerInvariant(), $Version)
if ($Plan) { $cli += '--plan' }
if ($Smoke) { $cli += '--smoke' }
& node @cli
if ($LASTEXITCODE -ne 0) { throw "Release failed ($LASTEXITCODE)" }

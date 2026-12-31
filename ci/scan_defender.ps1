param([Parameter(Mandatory=$true)][string]$ScanPath)
$ErrorActionPreference='Stop'
$status=Get-MpComputerStatus
if (!$status.AMServiceEnabled -or !$status.AntivirusEnabled -or $status.AMRunningMode -ne 'Normal') {
    throw 'Defender antivirus is not active; no clean verdict'
}
$platform=Join-Path $env:ProgramData 'Microsoft\Windows Defender\Platform'
$scanner=Get-ChildItem -LiteralPath $platform -Directory -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending |
    ForEach-Object { Join-Path $_.FullName 'MpCmdRun.exe' } |
    Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (!$scanner) { $scanner=Join-Path $env:ProgramFiles 'Windows Defender\MpCmdRun.exe' }
if (!(Test-Path -LiteralPath $scanner)) { throw 'Defender command line not available' }
& $scanner -SignatureUpdate
if ($LASTEXITCODE -ne 0) { throw 'Defender signature update failed' }
$status=Get-MpComputerStatus
$status | Select-Object AMRunningMode,AntivirusEnabled,AntivirusSignatureVersion,AntivirusSignatureLastUpdated,AMEngineVersion | Format-List
if (!$status.AntivirusEnabled -or $status.AMRunningMode -ne 'Normal' -or
    !$status.AntivirusSignatureLastUpdated -or
    ((Get-Date)-$status.AntivirusSignatureLastUpdated).TotalHours -gt 48) {
    throw 'Defender inactive or signatures stale'
}
# Report-only custom scan on disposable CI copies: no changes to protection.
# Defender scans archives and ignores file exclusions with this option.
$lines = & $scanner -Scan -ScanType 3 -File $ScanPath -DisableRemediation
$code=$LASTEXITCODE
$lines | Write-Output
if ($code -ne 0 -or ($lines -join "`n") -notmatch '(?i)found no threats') {
    throw "Defender detection, scan error, or ambiguous verdict: $code"
}

# Stop only processes whose PID, creation time and executable match this run's record.
param(
    [Parameter(Mandatory = $true)][string]$Data,
    [Parameter(Mandatory = $true)][string]$ExpectedExe,
    [Parameter(Mandatory = $true)][string]$Case
)
$ErrorActionPreference = 'Stop'
$record = Join-Path $Data 'windows-owned.jsonl'
if (-not (Test-Path -LiteralPath $record)) {
    if ($Case -in @('launch', 'journey')) { throw 'no app ownership record' }
    exit 0
}
foreach ($line in (Get-Content -LiteralPath $record -Encoding UTF8)) {
    $entry = $line | ConvertFrom-Json
    if ($entry.pid -le 0 -or -not $entry.ticks -or -not $entry.exe) { throw 'invalid ownership record' }
    if (-not [string]::Equals([string]$entry.exe, $ExpectedExe, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'recorded executable does not match the staged app'
    }
    $p = Get-Process -Id ([int]$entry.pid) -ErrorAction SilentlyContinue
    if (-not $p) { continue }
    if ($p.StartTime.ToUniversalTime().Ticks.ToString() -ne [string]$entry.ticks -or
        -not [string]::Equals($p.Path, $ExpectedExe, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'PID was reused or its identity cannot be verified'
    }
    Stop-Process -InputObject $p -Force -ErrorAction Stop
    if (-not $p.WaitForExit(5000)) { throw 'owned app did not stop' }
}

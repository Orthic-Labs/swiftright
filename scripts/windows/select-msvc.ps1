# Selects the MSVC toolset Swift builds against on a Windows runner. Swift 6.4.0 ships clang 21; the STL in MSVC 14.52
# (the windows-2025 image default since late 2026) refuses anything below clang 22 (STL1000). 14.44 is on the same image.
# Sets the vcvars environment in this process and, under Actions, in later steps.
param([string]$Version = '14.44')
$ErrorActionPreference = 'Stop'
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath
if (-not $vs) { throw 'vswhere found no Visual Studio' }
$vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'
$bat = Join-Path ([IO.Path]::GetTempPath()) 'select-msvc.bat'
Set-Content -LiteralPath $bat -Value @('@echo off', "call `"$vcvars`" -vcvars_ver=$Version >nul || exit /b 1", 'set') -Encoding ASCII
$lines = & $bat
if ($LASTEXITCODE -ne 0) { throw "vcvars64.bat -vcvars_ver=$Version exit $LASTEXITCODE" }
foreach ($line in $lines) {
    $name, $value = $line -split '=', 2
    if (-not $name -or $null -eq $value -or [Environment]::GetEnvironmentVariable($name) -ceq $value) { continue }
    Set-Item -LiteralPath "Env:$name" -Value $value
    if ($env:GITHUB_ENV) { Add-Content -LiteralPath $env:GITHUB_ENV -Value "$name=$value" }
}
if ($env:VCToolsVersion -notlike "$Version*") { throw "MSVC $Version is not installed (got '$env:VCToolsVersion')" }
Write-Host "MSVC toolset $env:VCToolsVersion"

# Swift Build (Swift 6.4's default) ignores that environment: it takes the highest folder under VC\Tools\MSVC of the newest
# Visual Studio (swift-build release/6.4.0, SWBWindowsPlatform/Plugin.swift). A hosted runner is thrown away after its job,
# so move the newer toolsets out of that folder there. A person's machine is left alone.
if ($env:GITHUB_ACTIONS -eq 'true') {
    $tools = Join-Path $vs 'VC\Tools\MSVC'
    $selected = [version]$env:VCToolsVersion
    foreach ($newer in Get-ChildItem -LiteralPath $tools -Directory | Where-Object { [version]$_.Name -gt $selected }) {
        Move-Item -LiteralPath $newer.FullName -Destination (Join-Path (Split-Path $tools) "MSVC-aside-$($newer.Name)")
        Write-Host "moved MSVC $($newer.Name) aside"
    }
}

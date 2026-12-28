# Windows package (run on the Windows host): build, verify, take the pinned renderer, then make the UNSIGNED MSIX in dist\win and
# unpack it to .build\msix-stage, which the QA drivers run. scripts\release\finalize.mjs signs it; nothing is signed here.
#
# F1 (renderer packaging): swiftright_render.dll is loaded dynamically (Bridge.load), so no import-table walk finds
# it. This script fails closed unless the renderer matches Windows\renderer-pin.json byte for byte, copies it to
# .build\renderer and from there into the package (right-package also adds the libraries it needs), and re-verifies the packed copy.
#   -RendererSource  path to swiftright_render.dll (default: $env:SWIFTRIGHT_RENDERER_SRC, else the pin's defaultSource)
param([string]$RendererSource = '')
$ErrorActionPreference = 'Stop'
$app = Resolve-Path (Join-Path $PSScriptRoot '..')
$pin = Get-Content (Join-Path $app 'Windows\renderer-pin.json') -Raw | ConvertFrom-Json
if (-not $RendererSource) { $RendererSource = [Environment]::GetEnvironmentVariable($pin.sourceEnv) }
if (-not $RendererSource) { $RendererSource = $pin.defaultSource }
# A repository-relative source (the tracked tuple 12 renderer) resolves against the repository root, two levels above the app.
if (-not [System.IO.Path]::IsPathRooted($RendererSource)) { $RendererSource = Join-Path (Resolve-Path (Join-Path $app '..\..')) $RendererSource }

function Assert-Pinned([string]$file, [string]$what) {
    if (-not (Test-Path -LiteralPath $file)) { throw "$what missing: $file" }
    $actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    if ($actual -ne $pin.sha256.ToUpperInvariant()) { throw "$what sha256 mismatch: $file is $actual, pin (ABI $($pin.abi)) is $($pin.sha256)" }
    "renderer pinned ok: $what sha256=$actual"
}

# Fail before any build work if the renderer is absent or not the pinned bytes.
Assert-Pinned $RendererSource 'renderer source'

& (Join-Path $PSScriptRoot 'build-windows.ps1')
Set-Location $app

$rendererDir = Join-Path $app '.build\renderer'
Remove-Item -Recurse -Force $rendererDir -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $rendererDir | Out-Null
$rendererCopy = Join-Path $rendererDir $pin.file
Copy-Item -LiteralPath $RendererSource $rendererCopy -Force
Assert-Pinned $rendererCopy 'renderer copy'

# right-msix.json takes the Swift runtime libraries from this directory.
if (-not $env:SWIFT_RUNTIME_BIN) { $env:SWIFT_RUNTIME_BIN = 'C:\Users\adrds\AppData\Local\Programs\Swift\Runtimes\6.4.0\usr\bin' }
$from = Join-Path $app '.build\msix-from'
$out = Join-Path $app 'dist\win'
$stage = Join-Path $app '.build\msix-stage'
Remove-Item -Recurse -Force $from, $out, $stage -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $from | Out-Null
Copy-Item -LiteralPath (Join-Path $app '.build\payload\SliceApp.exe'), $rendererCopy $from
& node (Join-Path $app '..\..\scripts\release\right-package.mjs') msix --unsigned --from $from --out $out (Join-Path $app 'right-msix.json')
if ($LASTEXITCODE -ne 0) { throw "right-package msix failed (exit $LASTEXITCODE)" }
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::ExtractToDirectory((Get-ChildItem $out -Filter *.msix).FullName, $stage)

# Proof from the package itself: the renderer is beside the exe, byte-identical to the pin, with its shipped closure entries.
& (Join-Path $PSScriptRoot 'verify-package-layout.ps1') -Mode Stage -Root (Join-Path $app '.build\msix-stage')
if ($LASTEXITCODE -ne 0) { throw "verify-package-layout (Stage) failed (exit $LASTEXITCODE)" }

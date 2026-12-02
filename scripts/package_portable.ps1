$ErrorActionPreference='Stop'
$projectRoot=[System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
Set-Location -LiteralPath $projectRoot
$buildTemp=Join-Path $projectRoot '.cache\packaging-temp'
New-Item -ItemType Directory -Path $buildTemp -Force | Out-Null
$env:TEMP=$buildTemp
$env:TMP=$buildTemp
$env:ELECTRON_BUILDER_CACHE=Join-Path $projectRoot '.cache\electron-builder'
# Build against the pinned Electron already installed in this project.
& npm.cmd run package:dir
if($LASTEXITCODE -ne 0){throw 'Native unpacked build failed'}
# These immutable resources stay self-contained in the archive; no symbolic links.
& node scripts/dedupe-unpacked.mjs
if($LASTEXITCODE -ne 0){throw 'Resource sharing validation failed'}
& node scripts/audit-release.mjs
if($LASTEXITCODE -ne 0){throw 'Release resource audit failed'}
& node scripts/build-portable.mjs
if($LASTEXITCODE -ne 0){throw 'Portable executable build failed'}

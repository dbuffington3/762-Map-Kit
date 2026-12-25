# Generate, compile and pack the Shanty Town level into .\build. Installs nothing.
# usage: pwsh -File build.ps1 -Game "<game dir>" [-Python python]
param(
    [Parameter(Mandatory)][string]$Game,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$build = Join-Path $PSScriptRoot 'build'
$scripts = Join-Path $PSScriptRoot 'scripts'
if (Test-Path $build) { Remove-Item $build -Recurse -Force }   # stale files hide generator mistakes
New-Item -ItemType Directory "$build\src", "$build\out", "$build\pack" | Out-Null

& $Python "$scripts\shanty.py" "$build\src" "$build\textures" "$build\plan.png"
if ($LASTEXITCODE) { throw 'generator failed' }
& "$scripts\compile_level.ps1" -Game $Game -Source "$build\src" -Out "$build\out"
& $Python -I "$scripts\pack_level.py" "$build\out" "$build\pack\mapkit_shanty" "$Game\Data\Media.pack\Test_level.azp"
if ($LASTEXITCODE) { throw 'packing failed' }
"built: $build\pack"

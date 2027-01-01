# Make spare copies of the game that can only compile levels, so that build_all.py compiles several maps at once.
#   pwsh scripts/make_compiler_copy.ps1 -Game "<game folder>" -Out D:\HL-compile\copies -Count 5
# then set MAPKIT_COMPILERS=D:\HL-compile\copies.  Only reads the game folder.  docs/COMPILER-COPY.md.
param(
    [Parameter(Mandatory)][string]$Game,
    [Parameter(Mandatory)][string]$Out,
    [int]$Count = 4
)
$ErrorActionPreference = 'Stop'
$Game = (Resolve-Path $Game).Path
if ($Out -match ' ') { throw 'The copies path must not contain spaces.' }
$top = 'settings.xml', 'Config.e6c', 'GameComplexity.e6c', 'AutoCamera.cfg', 'Autoexec', 'keys.cfg', 'lang.cfg',
       '*.dll', '*.asi', '*.ini'
$data = 'HardLife.zip', 'lang.*.zip'
foreach ($n in 1..$Count) {
    $copy = Join-Path $Out "c$n"
    if (Test-Path $copy) { throw "$copy already exists." }
    New-Item -ItemType Directory -Force "$copy\Log", "$copy\Data\Media", "$copy\RenderedItems" | Out-Null
    foreach ($p in $top) { Copy-Item "$Game\$p" $copy -ErrorAction SilentlyContinue }
    foreach ($p in $data) { Copy-Item "$Game\Data\$p" "$copy\Data" }
    Copy-Item "$Game\Data\Media\ground_*", "$Game\Data\Media\plant_*" "$copy\Data\Media" -ErrorAction SilentlyContinue
    # the name must not start with HLA: that is how the scripts tell a running game from a running compiler
    Copy-Item "$Game\HLA.exe" "$copy\mkc$n.exe"
    "$copy : {0:N0} MB" -f ((Get-ChildItem $copy -Recurse -File | Measure-Object Length -Sum).Sum / 1MB)
}

# Compile a level source folder with the game's own compiler (HLA.exe -levelbuild).
# Stops it on a timeout, a runaway log or a crash, and prints the distinct problems.
param(
    [Parameter(Mandatory)][string]$Game,
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Out,
    [int]$TimeoutSeconds = 90
)
$ErrorActionPreference = 'Stop'
$Game = (Resolve-Path $Game).Path
$Source = (Resolve-Path $Source).Path.TrimEnd('\')
New-Item -ItemType Directory -Force $Out | Out-Null        # the compiler crashes if it is missing
$Out = (Resolve-Path $Out).Path.TrimEnd('\')
if ("$Source$Out" -match ' ') { throw 'The source and output paths must not contain spaces. Clone the repo somewhere else.' }
if (Get-Process HLA* -ErrorAction SilentlyContinue) { throw 'The game is running; close it first.' }
Get-ChildItem $Out | Remove-Item -Recurse -Force

$work = Split-Path $Out
$before = @(Get-ChildItem "$Game\Log" -File -ErrorAction SilentlyContinue).FullName
# both paths need the trailing backslash
$p = Start-Process "$Game\HLA.exe" -WorkingDirectory $Game -ArgumentList '-levelbuild', "$Source\", "$Out\" -PassThru
$start = Get-Date
$why = 'exited'
while (-not $p.HasExited) {
    Start-Sleep -Milliseconds 500
    $new = Get-ChildItem "$Game\Log" -File | Where-Object FullName -notin $before
    if (($new | Where-Object Extension -eq '.log' | Measure-Object Length -Sum).Sum -gt 3MB) { $why = 'runaway log'; break }
    if ($new | Where-Object Extension -ne '.log') { Start-Sleep 8; $why = 'crash dump'; break }
    if (((Get-Date) - $start).TotalSeconds -gt $TimeoutSeconds) { $why = 'timeout'; break }
}
if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force; Start-Sleep 1 }
"$why after $([int]((Get-Date) - $start).TotalSeconds)s, exit=$($p.ExitCode)"

foreach ($f in (Get-ChildItem "$Game\Log" -File | Where-Object FullName -notin $before)) {
    if ($f.Extension -ne '.log') { Move-Item $f.FullName "$work\crash.dmp" -Force; "crash dump moved to $work\crash.dmp"; continue }
    Move-Item $f.FullName "$work\compile.log" -Force
    $seen = @{}
    Get-Content "$work\compile.log" -TotalCount 3000 | Where-Object { $_ -match 'ERROR|WARNING|ASSERT|FATAL|CRITICAL' } |
        ForEach-Object { $k = $_ -replace '^\S+ (\S+) \[\d+\]', '$1'; if (-not $seen[$k]) { $seen[$k] = 1; $k } } |
        Select-Object -First 25
    '--- last lines'
    Get-Content "$work\compile.log" -Tail 6
}
'--- output'
Get-ChildItem $Out -Recurse -File | ForEach-Object { "$($_.Length) $($_.FullName.Substring($Out.Length + 1))" }
if ($why -ne 'exited' -or -not (Test-Path "$Out\MeshBase.dat") -or -not (Test-Path "$Out\PhysicsGeom\MeshBase.dat")) {
    throw "Compile failed ($why)."
}

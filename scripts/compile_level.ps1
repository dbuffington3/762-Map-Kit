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
# a spare copy of the game has its compiler renamed mkc<n>.exe, so that several can run at once
$exe = Get-ChildItem $Game -Filter 'mkc*.exe' | Select-Object -First 1
if (-not $exe) { $exe = Get-Item "$Game\HLA.exe" }
$busy = if ($exe.BaseName -eq 'HLA') { 'HLA*' } else { $exe.BaseName }
if (Get-Process $busy -ErrorAction SilentlyContinue) { throw 'The compiler is already running (is the game open?).' }
Get-ChildItem $Out | Remove-Item -Recurse -Force

$work = Split-Path $Out
$before = @(Get-ChildItem "$Game\Log" -File -ErrorAction SilentlyContinue).FullName
# The compiler opens the game's window, which covers the screen: keep it minimized, without taking the focus.
Add-Type -Namespace MapKit -Name Window -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool ShowWindowAsync(System.IntPtr window, int command);
[DllImport("user32.dll")] public static extern bool IsIconic(System.IntPtr window);
'@
# both paths need the trailing backslash
$p = Start-Process $exe.FullName -WorkingDirectory $Game -ArgumentList '-levelbuild', "$Source\", "$Out\" -PassThru -WindowStyle Minimized
$start = Get-Date
$why = 'exited'
while (-not $p.HasExited) {
    Start-Sleep -Milliseconds 250
    $p.Refresh()
    $window = $p.MainWindowHandle
    if ($window -ne 0 -and -not [MapKit.Window]::IsIconic($window)) {
        [void][MapKit.Window]::ShowWindowAsync($window, 7)     # SW_SHOWMINNOACTIVE
    }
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

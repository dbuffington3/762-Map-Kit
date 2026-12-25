# Start the game on one level, wait, report the window and the log's problems. -Keep leaves it running.
param([Parameter(Mandatory)][string]$Game, [string]$Level='mapkit_shanty', [int]$Wait=30, [switch]$Keep)
$g=(Resolve-Path $Game).Path; $m=$PWD.Path
if (Get-Process HLA* -ErrorAction SilentlyContinue) { 'HLA already running - not starting'; return }
$before = @(Get-ChildItem "$g\Log" -File).FullName
$p = Start-Process "$g\HLA.exe" -WorkingDirectory $g -ArgumentList '-levelview',$Level -PassThru
$t=Get-Date
while (-not $p.HasExited -and ((Get-Date)-$t).TotalSeconds -lt $Wait) {
  Start-Sleep -Milliseconds 500
  $new = Get-ChildItem "$g\Log" -File | Where-Object FullName -notin $before
  if (($new | Where-Object Extension -eq '.log' | Measure-Object Length -Sum).Sum -gt 3MB) { 'runaway log'; break }
  if ($new | Where-Object Extension -ne '.log') { 'crash dump'; Start-Sleep 8; break }
}
"pid=$($p.Id) running=$(-not $p.HasExited) after $([int]((Get-Date)-$t).TotalSeconds)s $(if($p.HasExited){"exit=$($p.ExitCode)"})"
foreach ($f in (Get-ChildItem "$g\Log" -File | Where-Object FullName -notin $before)) {
  if ($f.Extension -ne '.log') { if ($p.HasExited -or -not $Keep) { Move-Item $f.FullName "$m\crash.dmp" -Force; "dump $($f.Name)" }; continue }
  Get-Content $f.FullName -TotalCount 2000 | Where-Object { $_ -match 'ERROR|WARNING|ASSERT|FATAL|CRITICAL' } | ForEach-Object { $_ -replace '^\S+ (\S+) \[\d+\]','$1' } | Select-Object -Unique -First 20
  "log: $($f.FullName)"; Get-Content $f.FullName -Tail 5
}
if (-not $Keep -and -not $p.HasExited) { Stop-Process -Id $p.Id -Force; 'stopped' }

# Starts the watcher in the background, detached from this window, or restarts it if it is already running.
#   powershell -ExecutionPolicy Bypass -File tools/making-of/start-watch.ps1 [-Minutes 600]
param([int]$Minutes = 600)
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
Push-Location $root
node tools\making-of\watch.mjs --stop
# No output redirection here: with it, the hidden process would keep the caller's pipe open and the caller would hang.
# The watcher writes its own log, making-of/raw/watch.log.
Start-Process -FilePath (Get-Command node).Source -ArgumentList '"tools\making-of\watch.mjs"', '--minutes', "$Minutes" -WorkingDirectory $root -WindowStyle Hidden
Start-Sleep -Seconds 4
node tools\making-of\watch.mjs --status
Pop-Location

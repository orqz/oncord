# SPDX-License-Identifier: GPL-3.0-or-later
# Installs the setup silently, uninstalls it silently and checks what is left: the settings and what
# the user made, nothing else. For CI only: it writes into this user's real folders.
#
#   powershell -File tests\windows\setup.ps1 oncord-setup.exe
param([Parameter(Mandatory)][string]$Setup)
$ErrorActionPreference = "Stop"
$env:ONCORD_NO_DIALOG = "1"
$local = "$env:LOCALAPPDATA\oncord"
$app = "$local\app"
$shared = "$env:USERPROFILE\.local\share\oncord"

$gone = "$local\mitmproxy\mitmproxy-ca.pem", "$local\proxy.log", "$local\launcher.log", "$local\oncord.log.1",
    "$local\update\oncord-setup-9.9.9.exe", "$shared\oncord.log", "$shared\oncord.log.1",
    "$env:USERPROFILE\.cache\oncord\decor.json"
$kept = "$env:USERPROFILE\.config\oncord\settings.json", "$shared\pin-dms.json", "$shared\petpet\petpet-1.gif",
    "$local\launcher-backup\Discord.lnk"

Start-Process -Wait (Resolve-Path $Setup) "/S"
if (-not (Test-Path "$app\oncord.exe")) { throw "the setup installed nothing" }
foreach ($file in $gone + $kept) {
    New-Item -ItemType Directory -Force (Split-Path $file) | Out-Null
    Set-Content $file "test"
}
# _?= : run it in place, so that -Wait waits for the real one
Start-Process -Wait "$app\uninstall.exe" "/S _?=$app"
$wrong = @($gone | Where-Object { Test-Path $_ }) + @("$app\oncord.exe", "$app\proxy" | Where-Object { Test-Path $_ })
if ($wrong) { throw "still there after uninstalling: $wrong" }
$lost = @($kept | Where-Object { -not (Test-Path $_) })
if ($lost) { throw "uninstalling deleted: $lost" }
Write-Host "setup and uninstall ok"

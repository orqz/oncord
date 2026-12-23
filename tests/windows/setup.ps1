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

# an update while Discord has oncord.dll loaded, twice: the new one is written, the old one moves away
$load = {
    param($path)
    Add-Type -Namespace Win -Name Dll -MemberDefinition @"
[DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
public static extern IntPtr LoadLibraryExW(string path, IntPtr zero, uint flags);
"@
    # 1: loaded, but none of its code runs
    if ([Win.Dll]::LoadLibraryExW($path, [IntPtr]::Zero, 1) -eq [IntPtr]::Zero) { "failed" } else { "loaded" }
    Start-Sleep 600
}
$dll = "$app\oncord.dll"
$new = (Get-FileHash $dll).Hash
$jobs = @()
foreach ($n in 1, 2) {
    [IO.File]::WriteAllBytes("$app\changed.dll", [IO.File]::ReadAllBytes($dll) + [byte[]]@($n))
    Remove-Item $dll -Force -ErrorAction SilentlyContinue
    Move-Item "$app\changed.dll" $dll
    $job = Start-Job $load -ArgumentList $dll   # a process of its own, as Discord is
    $jobs += $job
    for ($i = 0; $i -lt 60 -and -not ($said = Receive-Job $job); $i++) { Start-Sleep 1 }
    if ($said -ne "loaded") { throw "couldn't load oncord.dll for the test: $said" }
    $p = Start-Process -Wait -PassThru (Resolve-Path $Setup) "/S"
    if ($p.ExitCode) { throw "update $n with a loaded oncord.dll: exit $($p.ExitCode)" }
    if ((Get-FileHash $dll).Hash -ne $new) { throw "update ${n}: the old oncord.dll is still there" }
    if (@(Get-ChildItem "$app\oncord.dll.*.old").Count -ne $n) { throw "update ${n}: the loaded oncord.dll is gone" }
}
$jobs | Remove-Job -Force

# a file that can't even be renamed: nothing changes
Set-Content "$app\VERSION" "old"
$held = [IO.File]::Open("$app\oncord-arm64.dll", "Open", "Read", "None")
$p = Start-Process -Wait -PassThru (Resolve-Path $Setup) "/S"
$held.Close()
if (-not $p.ExitCode) { throw "the setup says it worked with a file it couldn't replace" }
if ((Get-Content "$app\VERSION") -ne "old") { throw "a new VERSION with old files" }
foreach ($f in "oncord.exe", "oncord.dll", "oncord-arm64.dll", "proxy\oncord-proxy.exe") {
    if (-not (Test-Path "$app\$f")) { throw "$f wasn't put back" }
}
Start-Process -Wait (Resolve-Path $Setup) "/S"
if ((Get-Content "$app\VERSION") -eq "old") { throw "the next try didn't update" }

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

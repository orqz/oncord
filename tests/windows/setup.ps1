# SPDX-License-Identifier: GPL-3.0-or-later
# Installs the setup silently, uninstalls it and checks what is left. For CI only: it writes into
# this user's real folders.
# powershell -File tests\windows\setup.ps1 oncord-setup.exe
param([Parameter(Mandatory)][string]$Setup)
$ErrorActionPreference = "Stop"
$env:ONCORD_NO_DIALOG = "1"
$env:ONCORD_NO_UPDATE = "1"  # a beta would go back to the last full release in the middle of this
$local = "$env:LOCALAPPDATA\oncord"
$app = "$local\app"
$shared = "$env:USERPROFILE\.local\share\oncord"

$gone = "$local\mitmproxy\mitmproxy-ca.pem", "$local\proxy.log", "$local\launcher.log", "$local\oncord.log.1",
    "$local\update\oncord-setup-9.9.9.exe", "$env:LOCALAPPDATA\oncord-installer\left.txt", "$shared\oncord.log", "$shared\oncord.log.1",
    "$env:USERPROFILE\.cache\oncord\decor.json"
$kept = "$env:USERPROFILE\.config\oncord\settings.json", "$env:USERPROFILE\.config\oncord\plugins\mine\plugin.py",
    "$shared\pin-dms.json", "$shared\petpet\petpet-1.gif",
    "$local\launcher-backup\Discord.lnk"

Start-Process -Wait (Resolve-Path $Setup) "/S"
if (-not (Test-Path "$app\oncord.exe")) { throw "the setup installed nothing" }

# an update ends the proxy in its folder, also where an older oncord had it, and no other one. PowerShell stands for them
$other = "$env:TEMP\oncord-test-other"
New-Item -ItemType Directory -Force $other | Out-Null
$stay = "-NoProfile", "-Command", "Start-Sleep", "600"
$proxies = foreach ($folder in "$app\proxy", $other) {
    Copy-Item "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" "$folder\oncord-proxy.exe"
    Start-Process -PassThru -WindowStyle Hidden "$folder\oncord-proxy.exe" $stay
}
Start-Sleep 2
$p = Start-Process -Wait -PassThru (Resolve-Path $Setup) "/S"
if ($p.ExitCode) { throw "update with an open proxy: exit $($p.ExitCode)" }
if (-not $proxies[0].HasExited) { throw "the update left its own old proxy open" }
if ($proxies[1].HasExited) { throw "the update closed another folder's proxy" }
$proxies[1].Kill(); $proxies[1].WaitForExit()
Remove-Item -Recurse -Force $other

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
foreach ($f in "oncord.exe", "oncord.dll", "oncord-arm64.dll", "oncord-proxy.exe", "proxy\LICENSE.txt", "proxy\THIRD-PARTY.txt") {
    if (-not (Test-Path "$app\$f")) { throw "$f wasn't put back" }
}
Start-Process -Wait (Resolve-Path $Setup) "/S"
if ((Get-Content "$app\VERSION") -eq "old") { throw "the next try didn't update" }

# PowerShell stands for Discord
$fake = "$env:TEMP\oncord-test-phoenix"
New-Item -ItemType Directory -Force $fake | Out-Null
Copy-Item "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" "$fake\Discord.exe"
$env:ONCORD_PHOENIX = "$fake\Discord.exe"
function Mix-Up { [IO.File]::WriteAllBytes($dll, [IO.File]::ReadAllBytes($dll) + [byte[]]@(3)) }
function Wait-For($what, $check) {
    for ($i = 0; $i -lt 90; $i++) { if (& $check) { return }; Start-Sleep 1 }
    Get-Content "$local\launcher.log" -ErrorAction SilentlyContinue
    throw "waited for: $what"
}
function With-Oncord($name = "Discord.exe") { [bool]((& tasklist /m oncord.dll /fi "imagename eq $name" /fo csv /nh) -match $name) }
function Close-Discord {
    Get-Process Discord -ErrorAction SilentlyContinue | Stop-Process -Force
    Wait-For "Discord to close" { -not (Get-Process Discord -ErrorAction SilentlyContinue) }
}
$sleep = "-NoProfile", "-Command", "Start-Sleep", "600"
# an antivirus took a file
foreach ($file in $dll, "$app\oncord-inject.exe", "$app\oncord-proxy.exe") {
    Get-Process oncord-proxy -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep 1
    Move-Item $file "$file.away"
    Start-Process "$app\oncord.exe" $sleep
    Wait-For "Discord without $file" { Get-Process Discord -ErrorAction SilentlyContinue }
    if (With-Oncord) { throw "oncord is in Discord without $file" }
    if (-not (Select-String -SimpleMatch "$(Split-Path -Leaf $file) is missing" "$local\launcher.log")) { throw "nobody was told that $file is missing" }
    Close-Discord
    Move-Item "$file.away" $file
}
Mix-Up
Start-Process "$app\oncord.exe" $sleep
Wait-For "Discord, without a setup for the repair" { With-Oncord }
if (-not (Select-String -SimpleMatch "files are from another version" "$local\launcher.log")) { throw "nobody was told about the wrong oncord.dll" }
Close-Discord
# the setup opens oncord without these arguments
New-Item -ItemType Directory -Force "$local\update" | Out-Null
Copy-Item (Resolve-Path $Setup) "$local\update\oncord-setup-$((Get-Content "$app\VERSION").Trim()).exe"
Start-Process "$app\oncord.exe" $sleep
Wait-For "the repair" { (Test-Path $dll) -and (Get-FileHash $dll -ErrorAction SilentlyContinue).Hash -eq $new }
Wait-For "oncord after the repair" { Get-Process oncord-proxy -ErrorAction SilentlyContinue }
Start-Sleep 5
Close-Discord
foreach ($file in $gone + $kept) {
    if (Test-Path $file) { continue }   # the proxy's own
    New-Item -ItemType Directory -Force (Split-Path $file) | Out-Null
    Set-Content $file "{}"
}
# Discord Canary is open with oncord while oncord is uninstalled, and the normal Discord without it
Copy-Item "$fake\Discord.exe" "$fake\DiscordCanary.exe"
Start-Process "$fake\Discord.exe" $sleep
$env:ONCORD_PHOENIX = "$fake\DiscordCanary.exe"
Start-Process "$app\oncord.exe" $sleep
Wait-For "Discord Canary after the repair" { With-Oncord "DiscordCanary.exe" }
# _?= : run it in place, so that -Wait waits for the real one
Start-Process -Wait "$app\uninstall.exe" "/S _?=$app"
if (Get-Process DiscordCanary -ErrorAction SilentlyContinue) { throw "Discord Canary is still open after uninstalling" }
if (-not (Get-Process Discord -ErrorAction SilentlyContinue)) { throw "uninstalling closed the Discord without oncord" }
Close-Discord
$wrong = @($gone | Where-Object { Test-Path $_ }) + @(Get-ChildItem $app -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ne "uninstall.exe" } | ForEach-Object { $_.FullName })
if ($wrong) { throw "still there after uninstalling: $wrong" }
$lost = @($kept | Where-Object { -not (Test-Path $_) })
if ($lost) { throw "uninstalling deleted: $lost" }
Remove-Item -Recurse -Force $fake
Write-Host "setup and uninstall ok"

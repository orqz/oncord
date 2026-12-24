# SPDX-License-Identifier: GPL-3.0-or-later
# Windows check with the real Discord Phoenix, run by windows-check.yml. Expects dist\ to hold
# oncord.exe, proxy\oncord-proxy.exe, oncord-inject.exe and oncord.dll.
#   1. the proxy on its own must start and forward a request to Discord
#   2. download Phoenix to %LOCALAPPDATA%\Discord\phoenix-<version>, where Discord puts it
#   3. started with oncord.exe, Phoenix must stay up and its traffic reach the proxy
#   4. oncord's Settings pages, drawn in the sign-in form's place (ONCORD_NATIVE_SHOWCASE), since
#      signed out Settings can't open: a screenshot of each, and a switch flipped with the
#      keyboard must reach the proxy
#   5. a message box of the launcher opens in front of a maximised Discord
#   6. the proxy ends by itself once Discord is closed
#
# -Arch arm64: the ARM64 Phoenix, hooks and proxy. Instead of 4, the native part must say it is off.
param([ValidateSet("x64", "arm64")][string]$Arch = "x64")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$dist = Join-Path $root "dist"
$data = Join-Path $env:LOCALAPPDATA "oncord"
$out = Join-Path $root "ci-logs"
New-Item -ItemType Directory -Force $data, $out | Out-Null
$port = 47443
$fail = $false

function Port-Open {
    $c = New-Object Net.Sockets.TcpClient
    try { $c.Connect("127.0.0.1", $port); return $true } catch { return $false } finally { $c.Close() }
}
function Fail($msg) { Write-Host "FAIL: $msg"; $script:fail = $true }
function Proxy-Ends {
    Get-Process Discord -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep 3
    if (-not (Port-Open)) { Fail "the proxy ended at once, a restart of Discord would find none" }
    for ($i = 0; $i -lt 40 -and (Get-Process oncord-proxy -ErrorAction SilentlyContinue); $i++) { Start-Sleep 3 }
    if (Get-Process oncord-proxy -ErrorAction SilentlyContinue) { Fail "the proxy still runs 2 minutes after Discord was closed" }
    else { Write-Host "the proxy ended about $($i * 3 + 3) s after Discord" }
}

Write-Host "== 1. the proxy on its own"
$proxy = Start-Process -PassThru -WindowStyle Hidden (Join-Path $dist "proxy\oncord-proxy.exe") `
    -ArgumentList "--listen-host", "127.0.0.1", "--set", "confdir=$data\mitmproxy", `
                  "--mode", "reverse:https://discord.com@$port", "--set", "keep_host_header=true" `
    -RedirectStandardOutput "$out\proxy-alone.out.log" -RedirectStandardError "$out\proxy-alone.err.log"
for ($i = 0; $i -lt 300 -and -not (Port-Open); $i++) {
    if ($proxy.HasExited) { break }
    Start-Sleep -Milliseconds 200
}
if (-not (Port-Open)) {
    Get-Content "$out\proxy-alone.out.log", "$out\proxy-alone.err.log" -ErrorAction SilentlyContinue | Select-Object -Last 60
    Fail "the proxy didn't start (exited: $($proxy.HasExited), code $($proxy.ExitCode))"
    exit 1
}
Write-Host "proxy listens on $port"
$code = & curl.exe -s -k -o NUL -w "%{http_code}" -H "Host: discord.com" "https://127.0.0.1:$port/api/v9/experiments"
Write-Host "GET /api/v9/experiments through the proxy: HTTP $code"
if ($code -ne "200") { Fail "the proxy didn't forward a request to Discord" }
if (-not (Test-Path "$data\mitmproxy\mitmproxy-ca-cert.pem")) { Fail "the proxy made no CA" }
# every plugin came along in the build and loaded, or said it isn't for Windows (SYSTEMS)
$folders = @(Get-ChildItem "$root\plugins\*\plugin.py").Count
$log = "$env:USERPROFILE\.local\share\oncord\oncord.log"
$loaded = @(Select-String -SimpleMatch "plugin loaded:" $log).Count
$elsewhere = @(Select-String -SimpleMatch "(not on windows)" $log).Count
Write-Host "plugins loaded: $loaded of $folders, not for Windows: $elsewhere"
if ($loaded + $elsewhere -ne $folders) { Fail "the proxy loaded $loaded of $folders plugins" }
# stop it (and its PyInstaller parent/child): the launcher must start its own
Get-Process oncord-proxy -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2

Write-Host "== 2. the real Windows Phoenix ($Arch)"
$m = Invoke-RestMethod "https://updates.discord.com/distributions/phoenix/manifests/latest?channel=stable&platform=win&arch=$Arch"
$ver = ($m.full.host_version -join ".")
Write-Host "Phoenix $ver"
$distro = Join-Path $env:RUNNER_TEMP "phoenix.distro"
& curl.exe -fsSL -o $distro $m.full.url
if ($LASTEXITCODE) { throw "download failed" }
if ((Get-FileHash -Algorithm SHA256 $distro).Hash.ToLower() -ne $m.full.package_sha256) { throw "Phoenix download: wrong sha256" }
$unpacked = Join-Path $env:RUNNER_TEMP "phoenix"
python -c "import brotli,io,sys,tarfile; tarfile.open(fileobj=io.BytesIO(brotli.decompress(open(sys.argv[1],'rb').read()))).extractall(sys.argv[2], filter='data')" $distro $unpacked
if ($LASTEXITCODE) { throw "unpacking failed" }
$phx = Join-Path $env:LOCALAPPDATA "Discord\phoenix-$ver"
New-Item -ItemType Directory -Force $phx | Out-Null
Copy-Item -Recurse -Force "$unpacked\files\*" $phx
Get-ChildItem $phx | Select-Object -First 30 | Format-Table Name, Length

Write-Host "== 3. oncord.exe, as the shortcut starts it"
$env:ONCORD_DEBUG = "1"
$env:ONCORD_NO_DIALOG = "1"   # errors go to launcher.log, not a message box nobody can click
$env:ONCORD_LOG = "$data\dll.log"
$launcher = Start-Process -PassThru -WindowStyle Hidden (Join-Path $dist "oncord.exe") `
    -RedirectStandardOutput "$out\launcher.out.log" -RedirectStandardError "$out\launcher.err.log"
$launcher.WaitForExit(60000) | Out-Null
Write-Host "launcher exited: $($launcher.HasExited) code $($launcher.ExitCode)"
Get-Content "$out\launcher.out.log", "$out\launcher.err.log" -ErrorAction SilentlyContinue

$seen = @{}
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep 2
    $log = if (Test-Path "$data\dll.log") { Get-Content -Raw "$data\dll.log" } else { "" }
    foreach ($k in "hooks: 4 of 4", "resolve discord.com", "connect -> proxy", "trusting the proxy") {
        if ($log -match [regex]::Escape($k)) { $seen[$k] = $true }
    }
    if ($seen.Count -eq 4 -and $i -ge 15) { break }   # and stay up a while (30 s)
}
$phoenix = Get-Process Discord -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$phx*" }
Write-Host "---- dll.log"
Get-Content "$data\dll.log" -ErrorAction SilentlyContinue | Select-Object -First 60
Write-Host "---- Phoenix processes"
$phoenix | Format-Table Id, Path, StartTime
Write-Host "---- connections to the proxy"
Get-NetTCPConnection -RemotePort $port -ErrorAction SilentlyContinue | Format-Table LocalPort, State, OwningProcess

if (-not (Port-Open)) { Fail "the launcher didn't start the proxy" }
if (-not $phoenix) { Fail "Phoenix isn't running" }
if (-not $seen["hooks: 4 of 4"]) { Fail "oncord.dll did not hook all 4 imports (see dll.log)" }
if (-not $seen["resolve discord.com"]) { Fail "Phoenix never resolved discord.com through oncord" }
if (-not $seen["connect -> proxy"]) { Fail "Phoenix never connected to the proxy" }
if (-not $seen["trusting the proxy"]) { Fail "Phoenix didn't trust the proxy's certificate" }
$dll = if ($Arch -eq "arm64") { "oncord-arm64.dll" } else { "oncord.dll" }
$loaded = & tasklist /m $dll /fi "imagename eq Discord.exe" /fo csv /nh
Write-Host "---- Discord.exe with $dll loaded: $loaded"
if (-not ($loaded -match "Discord.exe")) { Fail "$dll isn't loaded in Phoenix (oncord.exe picked the wrong hooks?)" }

if ($Arch -eq "arm64") {
    Write-Host "== 4. (ARM64) oncord's native part stays off"
    $log = if (Test-Path "$data\dll.log") { Get-Content -Raw "$data\dll.log" } else { "" }
    if ($log -notmatch [regex]::Escape("native: not an x86-64 Phoenix")) { Fail "no 'native: not an x86-64 Phoenix' in dll.log" }
    if ($log -match "native: hooked") { Fail "native hooks went into the ARM64 Phoenix" }
    $cfg = Join-Path $env:USERPROFILE ".config\oncord"
    if (Test-Path "$cfg\native-active") { Fail "native-active was written: the proxy would think the page is in" }
    Proxy-Ends
    Copy-Item "$data\*.log" $out -ErrorAction SilentlyContinue
    if ($fail) { exit 1 }
    Write-Host "ALL WINDOWS ARM64 CHECKS PASSED"
    exit 0
}

# A console program started by oncord gets a conhost, on Windows 11 a Terminal window. Fail on any
# whose parent is one of oncord's processes.
$ours = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -like "oncord*" } | ForEach-Object { $_.ProcessId })
$consoles = Get-CimInstance Win32_Process | Where-Object { $_.Name -in "conhost.exe", "OpenConsole.exe" -and $ours -contains $_.ParentProcessId }
Write-Host "---- console hosts under oncord: $(@($consoles).Count)"
$consoles | Format-Table Name, ProcessId, ParentProcessId
if ($consoles) { Fail "an oncord process opened a console window" }

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
function Shot($name) {
    try {
        $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bmp = New-Object Drawing.Bitmap $b.Width, $b.Height
        [Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location, [Drawing.Point]::Empty, $b.Size)
        $bmp.Save("$out\$name")
    } catch { Write-Host "no screenshot: $_" }
}
Shot "phoenix-ci.png"

Write-Host "== 4. oncord's Settings menu"
$log = if (Test-Path "$data\dll.log") { Get-Content -Raw "$data\dll.log" } else { "" }
foreach ($k in "native: Phoenix 2.0.", "native: hooked settings", "native: menu: hooked the sidebar",
              "native: platforms: hooked display names") {
    if ($log -notmatch [regex]::Escape($k)) { Fail "no '$k' in dll.log" }
}
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class Win {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindowW(string kind, string title);
    [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr h, uint which);
    [DllImport("user32.dll")] public static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll")] public static extern bool PostMessageW(IntPtr h, uint msg, IntPtr w, IntPtr l);
}
"@
$cfg = Join-Path $env:USERPROFILE ".config\oncord"   # the proxy and the page trade files here
function Stop-Phoenix {
    Get-Process Discord -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep 3
}
# only the plugins' lines (name, on, description)
function Plugin-State { @(Get-Content "$cfg\native-state.txt" -ErrorAction SilentlyContinue | Where-Object { $_ -match "^[^@%#]" }) }
foreach ($name in "about", "plugins", "switch", "themes", "updater", "backup") {
    $tab = @{ about = 0; plugins = 1; "switch" = 1; themes = 2; updater = 3; backup = 4 }[$name]
    Stop-Phoenix
    $env:ONCORD_NATIVE_SHOWCASE = "$tab"
    $env:ONCORD_NATIVE_SHOWCASE_OPEN = if ($name -eq "switch") { "AddAttachments" } else { $null }   # its settings
    $env:ONCORD_LOG = "$data\dll-$name.log"
    Start-Process -WindowStyle Hidden (Join-Path $dist "oncord.exe") | Out-Null
    $shown = $false
    for ($i = 0; $i -lt 30 -and -not $shown; $i++) {
        Start-Sleep 2
        $shown = (Test-Path $env:ONCORD_LOG) -and ((Get-Content -Raw $env:ONCORD_LOG) -match "showcase: .*\(tab $tab\)")
    }
    if (-not $shown) { Fail "the $name page wasn't drawn (see dll-$name.log)"; continue }
    Start-Sleep 8   # let it draw
    $win = Get-Process Discord -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
    if ($win) { [Win]::ShowWindow($win.MainWindowHandle, 3) | Out-Null; [Win]::SetForegroundWindow($win.MainWindowHandle) | Out-Null }
    Start-Sleep 3
    Shot "oncord-$name.png"
    # device icons: signed out no names are drawn, but the icons they use must be found
    if ((Get-Content -Raw $env:ONCORD_LOG) -notmatch "platforms: icons( 0x[0-9a-f]+){4}") {
        Fail "the device icons weren't found in Phoenix's icon list (see dll-$name.log)"
    }
    if ($name -ne "switch") { continue }
    # Tab gives a switch the focus, Space flips it. Only Back comes before it, and a press can take
    # the focus away: one Tab further each time.
    $before = Plugin-State
    $flipped = $null
    for ($k = 1; $k -le 6 -and -not $flipped; $k++) {
        [Windows.Forms.SendKeys]::SendWait("{TAB $k}"); Start-Sleep 1
        [Windows.Forms.SendKeys]::SendWait(" ")
        for ($i = 0; $i -lt 5 -and -not $flipped; $i++) {
            Start-Sleep 1
            $flipped = Plugin-State | Where-Object { $before -notcontains $_ } | Select-Object -First 1
        }
    }
    Write-Host "native-state.txt, flipped: $flipped"
    Shot "oncord-plugins-toggled.png"
    $plugin = ("$flipped" -split "`t")[0]
    if (-not $before -or -not $flipped) { Fail "flipping a switch with the keyboard didn't reach the proxy" }
    else {
        $json = "$(Get-Content -Raw "$cfg\settings.json" -ErrorAction SilentlyContinue)"
        if ($json -match "`"$plugin`": \w+") { Write-Host "settings.json: $($Matches[0])" }
        Write-Host "$plugin turned $(if (($flipped -split "`t")[1] -eq '1') { 'on' } else { 'off' }) through the proxy"
    }
}

Write-Host "== 5. the box after an update, with a maximised Discord in front"
$discord = Get-Process Discord -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
# what the setup leaves when Discord has the old oncord.dll loaded
$old = Join-Path $dist "oncord.dll.1.old"
Set-Content $old "old"
$held = [IO.File]::Open($old, "Open", "Read", "None")
if (-not $discord) { Fail "no Discord window for the box" }
else {
    $window = $discord.MainWindowHandle
    [Win]::ShowWindow($window, 3) | Out-Null
    [Win]::SetForegroundWindow($window) | Out-Null
    Remove-Item Env:ONCORD_NO_DIALOG
    $launcher = Start-Process -PassThru (Join-Path $dist "oncord.exe")
    $env:ONCORD_NO_DIALOG = "1"
    $box = [IntPtr]::Zero
    for ($i = 0; $i -lt 60 -and $box -eq [IntPtr]::Zero; $i++) { Start-Sleep 1; $box = [Win]::FindWindowW("#32770", "oncord") }
    if ($box -eq [IntPtr]::Zero) { Fail "the box didn't open" }
    else {
        Start-Sleep 2
        Shot "oncord-box.png"
        if ([Win]::GetWindow($box, 4) -ne $window) { Fail "the box doesn't belong to Discord's window" }   # GW_OWNER
        $below = $box
        while ($below -ne [IntPtr]::Zero -and $below -ne $window) { $below = [Win]::GetWindow($below, 2) }   # GW_HWNDNEXT
        if ($below -ne $window) { Fail "the box is behind Discord" }
        # someone is typing: Y, Space and the like don't answer it. Enter is No
        foreach ($key in 0x59, 0x4E, 0x20, 0x59) { [Win]::PostMessageW($box, 0x100, [IntPtr]$key, [IntPtr]1) | Out-Null }
        [Win]::PostMessageW($box, 0x102, [IntPtr]0x79, [IntPtr]1) | Out-Null
        Start-Sleep 2
        if ([Win]::FindWindowW("#32770", "oncord") -ne $box) { Fail "typing answered the box" }
        [Win]::PostMessageW($box, 0x100, [IntPtr]13, [IntPtr]1) | Out-Null
        if (-not $launcher.WaitForExit(60000)) { Fail "the launcher hangs after No" }
        if (-not [Win]::IsWindowEnabled($window)) { Fail "Discord's window stayed switched off" }
        if ($discord.HasExited) { Fail "No closed Discord" }
    }
}
$held.Close()
Remove-Item $old

Write-Host "== 6. the proxy without Discord"
Proxy-Ends
Copy-Item "$cfg\native-state.txt", "$cfg\settings.json" $out -ErrorAction SilentlyContinue

Copy-Item "$data\*.log" $out -ErrorAction SilentlyContinue
Copy-Item "$env:USERPROFILE\.local\share\oncord\*.log" $out -ErrorAction SilentlyContinue
if ($fail) { exit 1 }
Write-Host "ALL WINDOWS CHECKS PASSED"

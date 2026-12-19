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

Write-Host "== 1. the proxy on its own"
$proxy = Start-Process -PassThru -WindowStyle Hidden (Join-Path $dist "oncord-proxy.exe") `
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
Get-Process oncord-proxy -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2

Write-Host "== 2. the real Windows Phoenix"
$m = Invoke-RestMethod "https://updates.discord.com/distributions/phoenix/manifests/latest?channel=stable&platform=win&arch=x64"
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

try {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
    $bmp = New-Object Drawing.Bitmap $b.Width, $b.Height
    [Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location, [Drawing.Point]::Empty, $b.Size)
    $bmp.Save("$out\phoenix-ci.png")
} catch { Write-Host "no screenshot: $_" }

Copy-Item "$data\*.log" $out -ErrorAction SilentlyContinue
Copy-Item "$env:USERPROFILE\.local\share\oncord\*.log" $out -ErrorAction SilentlyContinue
if ($fail) { exit 1 }
Write-Host "ALL WINDOWS CHECKS PASSED"

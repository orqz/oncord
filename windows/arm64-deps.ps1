# SPDX-License-Identifier: GPL-3.0-or-later
# Install oncord's Python packages with an ARM64 Python on Windows on ARM (CI: windows-11-arm).
# Their hashes are in tools\ci\windows-arm64.txt (tools/ci/lock.sh). Two have no Windows ARM64
# wheel:
#   cryptography   mitmproxy's pin stops at 50.0.2, which has none: 51.0.1 instead
#                  (windows\arm64-overrides.txt)
#   mitmproxy_rs   built from source: needs Rust (MSVC target) and clang, which the runner has
$ErrorActionPreference = "Stop"
# With "Stop", PowerShell turns any stderr line of a native program into an error, and rustup and
# pip print progress there. Through Run only the exit code decides.
$PSNativeCommandUseErrorActionPreference = $false
function Run {   # a plain function: "-m", "-y" etc. reach the program untouched in $args
    $Exe, $Rest = $args
    $Rest = @($Rest | Where-Object { $null -ne $_ })
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { & $Exe @Rest 2>&1 | ForEach-Object { Write-Host "$_" } }
    finally { $ErrorActionPreference = $old }
    if ($LASTEXITCODE) { throw "$Exe $($Rest -join ' ') failed (exit $LASTEXITCODE)" }
}
Set-Location (Split-Path -Parent $PSScriptRoot)

$machine = (& python -c "import platform; print(platform.machine())").Trim()
Write-Host "Python on $machine"
if ($machine -ne "ARM64") { throw "this needs an ARM64 Python (got $machine)" }

$rust = "1.100.1"
$cargoBin = "$env:USERPROFILE\.cargo\bin"
if (-not (Get-Command rustup -ErrorAction SilentlyContinue)) { throw "install Rust (rustup) first" }
Run rustup toolchain install $rust --profile minimal --no-self-update
Run rustup default $rust
Run cargo --version
$llvmBin = "C:\Program Files\LLVM\bin"
if (-not (Get-Command clang -ErrorAction SilentlyContinue)) {
    if (-not (Test-Path "$llvmBin\clang.exe")) { throw "install LLVM (clang) first" }
    $env:PATH = "$llvmBin;$env:PATH"
}
Run clang --version
# for later steps of the same job (ASCII: a UTF-8 BOM would spoil the first line)
if ($env:GITHUB_PATH) { Add-Content -Encoding ascii -Path $env:GITHUB_PATH -Value $cargoBin, $llvmBin }

# --no-deps: the list is complete, and pip would refuse this cryptography for mitmproxy
Run python -m pip install --require-hashes --no-deps -r tools\ci\windows-arm64.txt --build-constraint tools\ci\build-tools.txt
Run python -c "import mitmproxy_rs, cryptography; from mitmproxy import version; print('mitmproxy', version.VERSION, 'cryptography', cryptography.__version__)"

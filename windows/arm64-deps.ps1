# SPDX-License-Identifier: GPL-3.0-or-later
$ErrorActionPreference = "Stop"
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

$cargoBin = "$env:USERPROFILE\.cargo\bin"
if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) {
    Write-Host "installing Rust"
    Invoke-WebRequest https://static.rust-lang.org/rustup/dist/aarch64-pc-windows-msvc/rustup-init.exe -OutFile "$env:RUNNER_TEMP\rustup-init.exe"
    Run "$env:RUNNER_TEMP\rustup-init.exe" -y --profile minimal --default-toolchain stable
    $env:PATH = "$cargoBin;$env:PATH"
} else {
    Run rustup update stable --no-self-update   # mitmproxy_rs needs a recent Rust
}
Run cargo --version
$llvmBin = "C:\Program Files\LLVM\bin"
if (-not (Get-Command clang -ErrorAction SilentlyContinue)) {
    if (-not (Test-Path "$llvmBin\clang.exe")) {
        Write-Host "installing LLVM (clang)"
        Run choco install llvm -y --no-progress
    }
    $env:PATH = "$llvmBin;$env:PATH"
}
Run clang --version
# for later steps of the same job (ASCII: a UTF-8 BOM would spoil the first line)
if ($env:GITHUB_PATH) { Add-Content -Encoding ascii -Path $env:GITHUB_PATH -Value $cargoBin, $llvmBin }

Run python -m pip install --upgrade pip uv
$extra = @()
foreach ($a in $args) { if (Test-Path $a) { $extra += "-r"; $extra += $a } else { $extra += $a } }
Run python -m uv pip install --system -r requirements.txt --override windows\arm64-overrides.txt @extra
Run python -c "import mitmproxy_rs, cryptography; from mitmproxy import version; print('mitmproxy', version.VERSION, 'cryptography', cryptography.__version__)"

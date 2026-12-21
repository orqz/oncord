$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$hidden = @()
foreach ($f in @(Get-ChildItem core\*.py) + @(Get-ChildItem plugins\*.py)) {
    $hidden += "--hidden-import"; $hidden += $f.BaseName
}
$launcherHidden = @()
foreach ($f in Get-ChildItem core\*.py) {
    if ($f.BaseName -notin @("oncord", "oncord_api", "oncord_dm", "oncord_native")) {
        $launcherHidden += "--hidden-import"; $launcherHidden += $f.BaseName
    }
}
$data = @("--add-data", "core;core", "--add-data", "plugins;plugins", "--add-data", "VERSION;.")

pyinstaller --noconfirm --onedir --name oncord-proxy --windowed `
    --collect-all mitmproxy --paths core --paths plugins @hidden @data `
    windows\proxy_main.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
if (Test-Path dist\proxy) { Remove-Item -Recurse -Force dist\proxy }
Move-Item dist\oncord-proxy dist\proxy

pyinstaller --noconfirm --onefile --name oncord --windowed --icon windows\app.ico `
    --paths core @launcherHidden @data `
    windows\oncord.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }

# SPDX-License-Identifier: GPL-3.0-or-later
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$hidden = @()
foreach ($f in Get-ChildItem core\*.py) {
    $hidden += "--hidden-import"; $hidden += $f.BaseName
}
# every plugin's file is called plugin.py, so name what they import instead
$needed = python windows\plugin_imports.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
foreach ($name in $needed) { $hidden += "--hidden-import"; $hidden += $name }
$launcherHidden = @()
foreach ($name in "launcher", "updater", "proxy_args") {
    $launcherHidden += "--hidden-import"; $launcherHidden += $name
}
$data = @("--add-data", "core;core", "--add-data", "plugins;plugins", "--add-data", "VERSION;.")

pyinstaller --noconfirm --onedir --name oncord-proxy --windowed `
    --collect-all mitmproxy --paths core @hidden @data --add-data "assets;assets" `
    windows\proxy_main.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
if (Test-Path dist\proxy) { Remove-Item -Recurse -Force dist\proxy }
Move-Item dist\oncord-proxy dist\proxy
Remove-Item dist\proxy\_internal\plugins\*\test*.py

pyinstaller --noconfirm --onefile --name oncord --windowed --icon windows\app.ico `
    --paths core @launcherHidden @data `
    windows\oncord.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }

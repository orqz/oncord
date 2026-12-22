# SPDX-License-Identifier: GPL-3.0-or-later
# Installs NSIS, which builds the Windows setup, from one exact Chocolatey package (the
# NSIS installer is inside it). A new version: change both lines; the hash is PackageHash in
# https://community.chocolatey.org/api/v2/Packages(Id='nsis.install',Version='3.13.0')
$ErrorActionPreference = "Stop"
$version = "3.13.0"
$sha512 = "uVJ8C78HHvcT4qul45RdjSioKUe2xrvr/xZjT5y4oOfLfqJdC2KFfOI5u+SXhMZJ/n7uEgEV02rM+S6MGVI1IA=="

$folder = Join-Path $env:RUNNER_TEMP "nsis"
New-Item -ItemType Directory -Force $folder | Out-Null
$package = Join-Path $folder "nsis.install.$version.nupkg"
Invoke-WebRequest "https://community.chocolatey.org/api/v2/package/nsis.install/$version" -OutFile $package -UseBasicParsing
$hash = [Security.Cryptography.SHA512]::Create().ComputeHash([IO.File]::ReadAllBytes($package))
if ([Convert]::ToBase64String($hash) -cne $sha512) { throw "nsis.install $version isn't the package it was" }
choco install nsis.install --version $version --source $folder --yes --no-progress
if ($LASTEXITCODE) { exit $LASTEXITCODE }

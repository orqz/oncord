#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Writes tools/ci/*.txt: every Python package a release is built with, by version and
# hash. Needs uv. Run it after changing a requirements file:
#
#   tools/ci/lock.sh             keep the versions that are there where they still fit
#   tools/ci/lock.sh --upgrade   take the newest ones
set -euo pipefail
cd "$(dirname "$0")/../.."

lock() {
    local out=tools/ci/$1
    shift
    uv pip compile --quiet --python-version 3.14 --generate-hashes --no-annotate \
        --custom-compile-command tools/ci/lock.sh -o "$out" "$@"
}

lock windows-x64.txt requirements.txt requirements-windows.txt \
    --python-platform x86_64-pc-windows-msvc --only-binary :all: "$@"
lock windows-arm64.txt requirements.txt requirements-windows.txt \
    --python-platform aarch64-pc-windows-msvc --override windows/arm64-overrides.txt "$@"
lock bundle-linux.txt requirements.txt --python-platform x86_64-manylinux_2_28 --only-binary :all: "$@"
lock bundle-macos-arm64.txt requirements.txt --python-platform aarch64-apple-darwin --only-binary :all: "$@"
# (cryptography stopped making files for Intel Macs, so that list has an older one)
lock bundle-macos-x86_64.txt requirements.txt --python-platform x86_64-apple-darwin --only-binary :all: "$@"
lock installer.txt tools/ci/installer.in --universal "$@"

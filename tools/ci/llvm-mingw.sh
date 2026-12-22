#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Downloads the compiler for the Windows on ARM hooks into $RUNNER_TEMP and prints its bin
# folder. A new version: change both lines; GitHub shows the SHA-256 beside each file of
# https://github.com/mstorsjo/llvm-mingw/releases
set -euo pipefail
VERSION=20261215
SHA256=7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be

name=llvm-mingw-$VERSION-ucrt-ubuntu-22.04-x86_64
cd "${RUNNER_TEMP:?}"
curl -fsSL "https://github.com/mstorsjo/llvm-mingw/releases/download/$VERSION/$name.tar.xz" -o "$name.tar.xz"
echo "$SHA256  $name.tar.xz" | sha256sum --check --quiet >&2
tar xJf "$name.tar.xz"
echo "$PWD/$name/bin"

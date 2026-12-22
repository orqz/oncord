#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# CI's whole lint job (.github/workflows/checks.yml): ruff check, ruff format --check,
# clang-format on every C file not in .clang-format-ignore, and tools/gen_docs.py --check.
#
#   tools/lint.sh          check (exit 1 if anything is off)
#   tools/lint.sh --fix    format the C files in place first (not the Python)
#
# A tool on PATH is used if it is the pinned version, else uvx fetches that version.
# LINT_NO_FETCH=1 skips the tool instead.
set -u
RUFF_VERSION=0.12.0
CLANG_FORMAT_VERSION=23.1.5

cd "$(dirname "$0")/.." || exit 2
fix=0
[ "${1:-}" = --fix ] && fix=1
failed=0
skipped=""

# pick NAME PACKAGE VERSION: sets $tool to a command running that exact version, or empty
pick() {
    tool=""
    if command -v "$1" >/dev/null && "$1" --version 2>/dev/null | grep -qw "$3"; then
        tool="$1"
    elif [ -z "${LINT_NO_FETCH:-}" ] && command -v uvx >/dev/null; then
        tool="uvx --quiet --from $2==$3 $1"
    else
        skipped="$skipped $1 $3"
    fi
}

python=python3
[ -x .venv/bin/python ] && python=.venv/bin/python

pick ruff ruff "$RUFF_VERSION"
if [ -n "$tool" ]; then
    echo "ruff $RUFF_VERSION"
    $tool check . || failed=1
    $tool format --check . || failed=1
fi

pick clang-format clang-format "$CLANG_FORMAT_VERSION"
if [ -n "$tool" ]; then
    echo "clang-format $CLANG_FORMAT_VERSION"
    # clang-format itself leaves out what .clang-format-ignore lists
    if [ $fix = 1 ]; then git ls-files -z '*.c' '*.h' | xargs -0 $tool -i; fi
    git ls-files -z '*.c' '*.h' | xargs -0 $tool --dry-run -Werror || failed=1
fi

echo "generated docs"
"$python" tools/gen_docs.py --check || failed=1

if [ -n "$skipped" ]; then
    echo "SKIPPED (not on PATH at the pinned version, no fetching):$skipped"
    [ -n "${CI:-}" ] && failed=1   # CI must run everything
fi
[ $failed = 0 ] && echo "lint ok" || echo "lint FAILED"
exit $failed

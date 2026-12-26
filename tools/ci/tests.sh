#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Runs every test file, each in a process of its own.
python -c "import platform, sys; print(sys.version, platform.machine())"
failed=""
for t in tests/test_*.py plugins/*/test*.py; do
  if python "$t" > out.txt 2>&1; then
    echo "ok    $t"
  else
    echo "FAIL  $t"; sed 's/^/      /' out.txt | tail -25
    failed="$failed $t"
  fi
done
if [ -n "$failed" ]; then echo "failed:$failed"; exit 1; fi

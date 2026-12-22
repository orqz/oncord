#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Is the native code the same as BASE's, function by function? See same_code.py.
#   tools/dev/same_code.sh [--no-numbers] [--rename=old:new ...] [BASE (default HEAD)] [linux|windows|all (default linux)]
here=$(dirname "$0")
py=$here/../../.venv/bin/python
[ -x "$py" ] || py=python3
exec "$py" "$here/same_code.py" "$@"

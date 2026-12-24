# SPDX-License-Identifier: GPL-3.0-or-later
# shellcheck shell=bash
# The Python environment (.venv), for install.sh and macos/install.sh. Sourced, not run.
# Written for the bash 3.2 that macOS ships.

# setup_environment PYTHON [DEST]: .venv in the current folder. DEST: this folder is going to
# replace that one, so start from the packages there and make the programs in .venv run DEST's
# Python.
setup_environment() {
    local python=$1 dest=${2:-} venv=$PWD/.venv
    if [ -n "$dest" ] && [ -d "$dest/.venv" ]; then
        mkdir -p "$venv"
        cp -a "$dest/.venv/." "$venv/"
        # the system's Python moved to a new version: its packages have to be fetched again
        "$venv/bin/python" -m pip --version >/dev/null 2>&1 || rm -rf "$venv"
    fi
    "$python" -m venv "$venv"
    # not bin/pip: in a copied .venv that one installs into DEST
    "$venv/bin/python" -m pip install -q --upgrade pip
    "$venv/bin/python" -m pip install -q -r requirements.txt
    [ -n "$dest" ] || return 0
    "$venv/bin/python" - "$venv" "$dest/.venv" <<'EOF'
import os
import sys
from pathlib import Path

here, dest = (path.encode() for path in sys.argv[1:])
linked = os.path.realpath(dest)   # DEST's .venv can be a link to another one, whose programs were copied
for program in Path(sys.argv[1], "bin").iterdir():
    for old in {here, linked} - {dest}:
        if program.is_file() and not program.is_symlink() and old in program.read_bytes():
            program.write_bytes(program.read_bytes().replace(old, dest))
EOF
}

# install_options ARGS...: sets PREPARE to --prepare's folder (or empty), PREPARED to 1 or 0
install_options() {
    PREPARE="" PREPARED=0
    while [ $# -gt 0 ]; do
        case $1 in
            --prepare) PREPARE=${2:?oncord: --prepare needs a folder}; shift ;;
            --prepared) PREPARED=1 ;;
        esac
        shift
    done
}

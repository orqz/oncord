# SPDX-License-Identifier: GPL-3.0-or-later
# shellcheck shell=bash
# oncord's Python, for install.sh and macos/install.sh. Works in the bash 3.2 that macOS ships.

# Does this copy bring a Python (tools/ci/bundle_python.py) that works here?
own_python() {
    local python=$PWD/python/bin/python
    [ -x "$python" ] || return 1
    "$python" -s -c 'import ssl, brotli, websockets, PIL.Image, mitmproxy.tools.dump' 2>/dev/null || return 1
    # or the first start would do it; a file that can't be compiled does no harm
    "$python" -s -m compileall -q -j 0 python/lib core plugins >/dev/null 2>&1 || true
}

# setup_environment PYTHON [DEST]: .venv in the current folder, which is going to replace DEST:
# start from the packages there and make the programs in .venv run DEST's Python.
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

# sets PREPARE to --prepare's folder (or empty), PREPARED to 1 or 0
install_options() {
    PREPARE="" PREPARED=0
    while [ $# -gt 0 ]; do
        case $1 in
            --prepare) PREPARE=${2:?oncord: --prepare needs a folder}; shift ;;
            --prepared) PREPARED=1 ;;
            --folder*) echo "oncord: this copy stays in $PWD. To choose a folder, use the command on oncord.dev/install" >&2; exit 1 ;;
        esac
        shift
    done
}

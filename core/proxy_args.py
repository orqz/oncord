# SPDX-License-Identifier: GPL-3.0-or-later
"""mitmdump's options, shared by launchers/common.sh and windows/oncord.py: a reverse proxy for discord.com
on 127.0.0.1:PORT. The Host header is kept, so the addon knows which Discord host a request is for.
lazy: else each connection would wait for one to discord.com first, also those to other hosts.

The shell launchers run `python proxy_args.py CONFDIR PORT ADDON`, which becomes proxy_run.py: the PID stays the same,
so the launcher can watch and stop it. Standard library only.
"""

import os
import sys
from pathlib import Path


def mitmdump_args(confdir, port):
    """mitmdump's options, without the addon (`-s`)."""
    return [
        "-q",
        "--listen-host",
        "127.0.0.1",
        "--set",
        f"confdir={confdir}",
        "--mode",
        f"reverse:https://discord.com@{port}",
        "--set",
        "keep_host_header=true",
        "--set",
        "connection_strategy=lazy",
    ]


def command(confdir, port, addon):
    program = Path(__file__).with_name("proxy_run.py")
    return [sys.executable, "-s", str(program), *mitmdump_args(confdir, port), "-s", str(addon)]


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit("usage: proxy_args.py CONFDIR PORT ADDON")
    cmd = command(*sys.argv[-3:])  # until it restarts, a launcher up to v0.2.5 names mitmdump first
    os.execv(cmd[0], cmd)

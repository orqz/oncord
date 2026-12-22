# SPDX-License-Identifier: GPL-3.0-or-later

import os
import sys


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
    ]


def command(mitmdump, confdir, port, addon):
    return [str(mitmdump), *mitmdump_args(confdir, port), "-s", str(addon)]


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("usage: proxy_args.py MITMDUMP CONFDIR PORT ADDON")
    cmd = command(*sys.argv[1:])
    os.execv(cmd[0], cmd)

# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes files that other processes read at the same time."""

import os
import threading
import time
from pathlib import Path

LOG_LIMIT = 5_000_000  # bytes; launchers/common.sh has the same


def retry(action, seconds=2.0):
    """Run action(), retrying a PermissionError for up to `seconds` on Windows, which won't replace a file
    while another program (an antivirus, a reader) has it open."""
    end = time.monotonic() + seconds
    wait = 0.01
    while True:
        try:
            return action()
        except PermissionError:
            if os.name != "nt" or time.monotonic() >= end:
                raise
        time.sleep(wait)
        wait = min(wait * 2, 0.2)


def _private(path, flags):
    return os.open(path, flags, 0o600)


def trim_log(path):
    """Keep one older log beside this one once it is big. Call it before a program opens the log."""
    try:
        if path.stat().st_size > LOG_LIMIT:
            os.replace(path, f"{path}.1")
    except OSError:  # there is none, or it is open in another program (Windows)
        pass


def write_atomic(path, text):
    """Replace path with text (UTF-8, \\n line ends) atomically. Only this user may read it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # one name per writer, so two can't share a half-written file
    tmp = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n", opener=_private) as f:
            f.write(text)
        retry(lambda: os.replace(tmp, path))
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise

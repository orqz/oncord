# SPDX-License-Identifier: GPL-3.0-or-later

import os
import threading
import time
from pathlib import Path


def retry(action, seconds=2.0):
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


def write_atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8", newline="\n")
        retry(lambda: os.replace(tmp, path))
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise

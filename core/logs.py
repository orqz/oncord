# SPDX-License-Identifier: GPL-3.0-or-later

import logging
import threading

import paths

LOG_FILE = paths.log_dir() / "oncord.log"
log = logging.getLogger("oncord")


def _open_log():
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(LOG_FILE, encoding="utf-8")  # the ANSI code page can't write emoji
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


def _thread_failed(args):
    """Log the error that ended a background thread; it would be lost otherwise."""
    if args.exc_type is not SystemExit:
        log.error(
            "%s stopped",
            args.thread.name if args.thread else "a thread",
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )


if not log.handlers:
    _open_log()
    threading.excepthook = _thread_failed

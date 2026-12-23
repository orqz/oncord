# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord.log: one logger for the whole proxy.

People paste it into public bug reports: no setting values, message text or names. Log a request with where() and
an error with what().
"""

import logging
import os
import re
import threading
import traceback
from logging.handlers import RotatingFileHandler

import paths

LOG_FILE = paths.log_dir() / "oncord.log"
MAX_BYTES = 5_000_000  # then it becomes oncord.log.1, in place of the one before
log = logging.getLogger("oncord")

# errors whose text is about the code; that of others can quote the data ("invalid literal: 'hi mum'")
_ABOUT_CODE = (AttributeError, ImportError, NameError, SyntaxError, TypeError)
_TOKENS = re.compile(r"(/(?:webhooks|interactions)/\d+/)[^/]+")


def what(error):
    """Its type, and its text if that can't have private data in it."""
    name = type(error).__name__
    if isinstance(error, OSError):
        return f"{name}: {error.strerror}" if error.strerror else name
    return f"{name}: {error}" if isinstance(error, _ABOUT_CODE) else name


def where(path):
    """A path for the log, without tokens or the query (a search has its text there)."""
    return _TOKENS.sub(r"\1...", path.split("?")[0])


class _Formatter(logging.Formatter):
    def formatException(self, ei):
        parts, error, seen = [], ei[1], set()
        while error is not None and id(error) not in seen:
            seen.add(id(error))
            parts.append("".join(traceback.format_tb(error.__traceback__)) + what(error))
            error = error.__cause__ or (None if error.__suppress_context__ else error.__context__)
        return "\n\nthen, while handling that:\n".join(reversed(parts))


class _Repeats(logging.Filter):
    """The same error at the same place is written 3 times, then at the 10th, 100th, ... time."""

    def __init__(self):
        super().__init__()
        self.seen = {}

    def filter(self, record):
        tb = record.exc_info[2] if record.exc_info else None
        if tb is None:
            return True
        while tb.tb_next:
            tb = tb.tb_next
        spot = record.msg, tb.tb_frame.f_code.co_filename, tb.tb_lineno
        n = self.seen[spot] = self.seen.get(spot, 0) + 1
        if n > 3:
            if str(n).strip("0") != "1":
                return False
            record.msg, record.args = f"{record.getMessage()} (time {n})", None
        return True


class _LogFile(RotatingFileHandler):
    def doRollover(self):
        if self.stream:
            self.stream.close()
        try:
            os.replace(self.baseFilename, self.baseFilename + ".1")
        except OSError:  # open in another program on Windows: go on in this file
            pass
        self.stream = self._open()


def _open_log():
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    handler = _LogFile(LOG_FILE, maxBytes=MAX_BYTES, encoding="utf-8")  # the ANSI code page can't write emoji
    handler.setFormatter(_Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    handler.addFilter(_Repeats())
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

# SPDX-License-Identifier: GPL-3.0-or-later
"""Calls the functions of the user's own plugins (own_plugins.py), so that a mistake in one harms nothing else: their
time is limited, what they change is taken over only when it's whole, and wrong return values are errors."""

import ctypes
import json
import threading
import time

from mitmproxy import http

from oncord_api import DROP, Later

PREFIX = "oncord_plugin_own/"  # + the folder's name: such a module's __name__
HOOK_SECONDS = 3.0  # Discord waits for these
WORK_SECONDS = 15.0  # in a thread, or after a click
_CLICKED = ("on_switch", "on_command")
_EDITS = ("on_dispatch", "on_response", "on_resend", "on_send")  # their last argument is theirs to change
_ANSWERS = ("on_request", "on_cdn")
MOST_TEXT = 200


class TooSlow(BaseException):
    """Not an Exception, so "except Exception" in a plugin's endless loop doesn't catch it."""

    def __init__(self, seconds=HOOK_SECONDS):
        super().__init__(f"took longer than {seconds:g} seconds")


class Wrong(Exception):
    """The text is for the person who writes the plugin."""


def is_own(plugin):
    return str(getattr(plugin, "__name__", "")).startswith(PREFIX)


# time limits

_running = {}  # thread id -> [the time its call has to end, was it stopped]
_watching = threading.Lock()


def _stop_in(thread, error):
    """Raise error in that thread at its next step. None takes one back that wasn't raised yet."""
    ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(thread), ctypes.py_object(error) if error else None)


def _watch():
    while True:
        time.sleep(0.25)
        now = time.monotonic()
        for thread, call in list(_running.items()):
            if now > call[0] and _running.get(thread) is call:
                call[1] = True
                _stop_in(thread, TooSlow)  # again each round: a bare "except:" catches it


def timed(seconds, fn, *args):
    """fn(*args), or TooSlow. A loop is stopped; a call that waits for something outside of Python ends first."""
    if _watching.acquire(blocking=False):  # never released: one thread does
        threading.Thread(target=_watch, daemon=True, name="oncord-own-watch").start()
    me = threading.get_ident()
    outer, end = _running.get(me), time.monotonic() + seconds
    call = _running[me] = [end, False]
    try:
        result = fn(*args)
    except TooSlow as error:
        raise TooSlow(seconds).with_traceback(error.__traceback__) from None
    finally:
        if outer:
            _running[me] = outer
        else:
            _running.pop(me, None)
        if call[1]:
            _stop_in(me, None)
    if time.monotonic() > end:
        raise TooSlow(seconds)
    return result


# calls


def _put_back(data, changed):
    """Make data what the plugin made of its copy."""
    try:
        json.dumps(changed)
    except (TypeError, ValueError, RecursionError) as error:
        raise Wrong(f"it put something in the data that isn't JSON ({error})") from error
    if isinstance(data, dict):
        data.clear()
        data.update(changed)
    elif isinstance(data, list):
        data[:] = changed
    return True


def _answer(result):
    if result is None or result is False:
        return None
    if isinstance(result, http.Response):
        return result
    raise Wrong(f"it has to return None, block() or later(), not a {type(result).__name__}")


def run(hook, fn, args, crashed):
    """Call a plugin's hook. crashed(hook, error) gets what goes wrong, now or in its later(work)."""

    def safely(do, *what):
        try:
            return do(*what)
        except BaseException as error:  # also sys.exit()
            crashed(hook, error)
            return None

    def finish(work, *then):
        """later(work), with what its result means."""

        def do():
            result = timed(WORK_SECONDS, work)
            return then[0](result) if then else result

        return Later(lambda: safely(do))

    def edit():
        data = args[-1]
        mine = json.loads(json.dumps(data)) if isinstance(data, (dict, list)) else data
        result = timed(HOOK_SECONDS, fn, *args[:-1], mine)
        if isinstance(result, Later):
            return finish(result.work, lambda changed: bool(changed) and _put_back(data, mine))
        if result is DROP:
            return result
        return _put_back(data, mine) if result or hook == "on_resend" else None

    def answer():
        result = timed(HOOK_SECONDS, fn, *args)
        if isinstance(result, Later):
            return finish(result.work, _answer)
        return _answer(result)

    if hook in _EDITS:
        return safely(edit)
    if hook in _ANSWERS:
        return safely(answer)
    return safely(timed, WORK_SECONDS if hook in _CLICKED else HOOK_SECONDS, fn, *args)


# what went wrong, in one line


def describe(error, file, hook=""):
    """ "Line 12: KeyError: 'content'", for the Plugins tab. Its text may be private, so it isn't for the log."""
    line = None
    if isinstance(error, SyntaxError) and error.filename == file:
        line, text = error.lineno, error.msg
    elif isinstance(error, ModuleNotFoundError) and error.name:
        text = f"oncord has no module called {error.name}"
    elif isinstance(error, (Wrong, TooSlow)):
        text = str(error)
    else:
        try:
            text = f"{type(error).__name__}: {error}".rstrip(": ")
        except Exception:  # its own __str__ is broken
            text = type(error).__name__
    step = error.__traceback__
    while step is not None:
        if step.tb_frame.f_code.co_filename == file and not isinstance(error, SyntaxError):
            line = step.tb_lineno
        step = step.tb_next
    place = [hook] * bool(hook) + [f"{'line' if hook else 'Line'} {line}"] * bool(line)
    text = " ".join(f"{', '.join(place)}: {text}".split()) if place else text
    return text if len(text) <= MOST_TEXT else text[: MOST_TEXT - 1].rstrip() + "\u2026"

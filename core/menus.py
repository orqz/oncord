# SPDX-License-Identifier: GPL-3.0-or-later

import re
import threading

from discord_api import user_action
from host import api_hooks, log_line, notify
from logs import what

MENUS = ("message", "user", "server", "role", "group")
_menu = {}  # (menu, plugin, action) -> {"label", "icon", "handler", "when", "unknown", "unless"}
_answers = {}  # (menu, plugin, action) -> {id: True/False}, newest last
MENU_KEEP = 5000  # answers kept per entry
_menu_lock = threading.Lock()
_MENU_WORD = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")


def _add_entry(menu, plugin, action, label, handler, icon, when=None, shown_unknown=False, unless=None):
    if (
        not _MENU_WORD.match(str(plugin))
        or not _MENU_WORD.match(str(action))
        or (unless is not None and not _MENU_WORD.match(str(unless)))
    ):
        raise ValueError(f"{menu}_menu: bad plugin/action name {plugin!r} {action!r}")
    label = " ".join(str(label).split())[:60]
    icon = " ".join(str(icon or "").split())[:40]
    if not label or not callable(handler) or (when is not None and not callable(when)):
        raise ValueError(f"{menu}_menu: an entry needs a label and a handler (and when, if given, a function)")
    key = (menu, str(plugin), str(action))
    with _menu_lock:
        _menu[key] = {
            "label": label,
            "icon": icon,
            "handler": handler,
            "when": when,
            "unknown": bool(shown_unknown),
            "unless": str(unless or ""),
        }
        _answers.pop(key, None)
    api_hooks["menu_changed"]()


def message_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False):
    _add_entry("message", plugin, action, label, handler, icon, when, shown_unknown)


def user_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False):
    _add_entry("user", plugin, action, label, handler, icon, when, shown_unknown)


def server_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False):
    _add_entry("server", plugin, action, label, handler, icon, when, shown_unknown)


def role_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False, unless=None):
    _add_entry("role", plugin, action, label, handler, icon, when, shown_unknown, unless)


def group_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False):
    _add_entry("group", plugin, action, label, handler, icon, when, shown_unknown)


def remove_entries(menu, plugin):
    with _menu_lock:
        for key in [k for k in _menu if k[:2] == (menu, plugin)]:
            del _menu[key]
            _answers.pop(key, None)
    api_hooks["menu_changed"]()


def role_guild(role_id):
    import oncord_guilds

    return oncord_guilds.role_guild(role_id)


def menu_entries():
    with _menu_lock:
        return [
            (
                p,
                a,
                e["label"],
                e["icon"],
                m,
                "" if e["when"] is None else "show" if e["unknown"] else "hide",
                e["unless"],
            )
            for (m, p, a), e in _menu.items()
        ]


def menu_update(menu, *ids):
    if menu not in MENUS:
        return
    ids = [str(i) for i in ids if i is not None and str(i).isdigit() and str(i) != "0"]
    if not ids:
        return
    with _menu_lock:
        asks = [(k, e["when"]) for k, e in _menu.items() if k[0] == menu and e["when"] is not None]
    changed = False
    for key, when in asks:
        for i in ids:
            try:
                answer = when(i)
            except Exception as e:  # a plugin's bug: the entry keeps its default
                log_line(f"{key[1]}: when() of {menu} menu {key[2]} failed: {what(e)}")
                answer = None
            with _menu_lock:
                if key not in _menu:
                    break
                got = _answers.setdefault(key, {})
                old = got.pop(i, None)
                if answer is not None:
                    got[i] = bool(answer)
                    while len(got) > MENU_KEEP:
                        got.pop(next(iter(got)))
                changed |= old != (None if answer is None else bool(answer))
    if changed:
        api_hooks["menu_when_changed"]()


def menu_when_lines():
    out = []
    with _menu_lock:
        for key, got in _answers.items():
            e = _menu.get(key)
            if not e or e["when"] is None:
                continue
            flip = not e["unknown"]
            out += [(key[1], key[2], key[0], i) for i, v in got.items() if v == flip]
    return out


def message_menu_entries():
    return [e[:4] for e in menu_entries() if e[4] == "message"]


def menu_click(menu, plugin, action, a, b, wait=False):
    with _menu_lock:
        entry = _menu.get((str(menu), str(plugin), str(action)))
    a, b = str(a), str(b)
    if entry is None or not a.isdigit() or not b.isdigit() or a == "0":
        return None
    if menu == "message":
        if b == "0":
            return None
        args = (a, b)
    elif menu == "user":
        args = (a, b if b != "0" else None)
    elif menu == "role":
        args = None  # run() looks the server up
    else:
        args = (a,)

    def run():
        try:
            answer = entry["handler"](*(args or (b if b != "0" else role_guild(a), a)))
        except Exception as e:  # a plugin's bug
            log_line(f"{plugin}: {menu} menu {action} failed: {what(e)}")
            return
        if answer:
            notify(str(answer))

    t = threading.Thread(target=user_action(run), daemon=True, name=f"oncord-menu-{plugin}")
    t.start()
    if wait:
        t.join(30)
    return t


def message_menu_click(plugin, action, channel_id, message_id, wait=False):
    return menu_click("message", plugin, action, channel_id, message_id, wait)

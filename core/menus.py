# SPDX-License-Identifier: GPL-3.0-or-later
"""Plugin entries in Phoenix's right-click menus: messages, people, servers, roles and group chats.

    message_menu(NAME, "ids", "Copy IDs", lambda channel_id, message_id: f"{channel_id}/{message_id}", icon="Copy")

The handler runs in a thread and counts as a user action, so it may write to Discord. Text it returns is shown.
when=predicate(id) says whether an entry shows; None: not known yet, so hidden unless shown_unknown=True. It isn't asked
when the menu opens (that has to be instant): call menu_update(menu, *ids) whenever an answer may have changed.
"""

import re
import threading
import time

from discord_api import user_action
from host import api_hooks, log_line, notify
from logs import what

MENUS = ("message", "user", "server", "role", "group", "button", "hover")  # the last two: messages, but not menus
_menu = {}  # (menu, plugin, action) -> {"label", "icon", "handler", "when", "unknown", "unless"}
_answers = {}  # (menu, plugin, action) -> {id: True/False}, newest last
MENU_KEEP = 5000  # answers kept per entry
ASK_FOR = 30.0  # seconds a question of ask_menu() stays open
_asked = {}  # (menu, plugin, action) -> (id, the Ask, time.monotonic() it ends); one question per entry
_PLACES = {
    "message": "message",
    "user": "person",
    "server": "server",
    "role": "role",
    "group": "group chat",
    "button": "message",
    "hover": "message",
}
_menu_lock = threading.Lock()
_MENU_WORD = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")


def _add_entry(
    menu, plugin, action, label, handler, icon, when=None, shown_unknown=False, unless=None, last=False, needs=""
):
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
            "last": last,
            "needs": needs,
        }
        _answers.pop(key, None)
    api_hooks["menu_changed"]()


def message_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False):
    """Add an entry to every message's menu. A click calls handler(channel_id, message_id).

    action tells a plugin's entries apart (letters, digits, _ . -, at most 40); registering it again replaces the entry.
    icon is a Phoenix icon name; an unknown one shows none. when(message_id), shown_unknown: see the module.
    """
    _add_entry("message", plugin, action, label, handler, icon, when, shown_unknown)


def message_button(
    plugin, action, label, handler, icon, when=None, shown_unknown=False, needs_send=False, own_label=False
):
    """Add a button to the bar that shows over a message, before Add Reaction. Same arguments as message_menu(); label is
    its tooltip. A button is only its icon, so icon has to be one Phoenix has. For a button that switches something, add
    two with opposite when()s. needs_send: only where you may write. own_label: the tooltip is what button_name() set for
    the message, and there is no button without it.
    """
    needs = "names" if own_label else "send" if needs_send else ""
    _add_entry("button", plugin, action, label, handler, icon, when, shown_unknown, needs=needs)


def message_hover(plugin, action, handler, when):
    """Call handler(channel_id, message_id) once the mouse has rested on a message for which when(message_id) is True. For
    what a message needs only when someone looks at it, such as a lookup."""
    _add_entry("hover", plugin, action, "hover", handler, "", when)


def user_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False):
    """The same for a person's menu: handler(user_id, guild_id), when(user_id). guild_id is None in a DM."""
    _add_entry("user", plugin, action, label, handler, icon, when, shown_unknown)


def server_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False):
    """The same for a server's menu: handler(guild_id), when(guild_id). This menu draws no icons."""
    _add_entry("server", plugin, action, label, handler, icon, when, shown_unknown)


def role_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False, unless=None):
    """The same for a role's menu: handler(guild_id, role_id), when(role_id). A profile doesn't say which
    server a role is in: guild_id then comes from the roles oncord has seen, or is None.
    unless: NAME of another plugin that offers the same; the entry hides while that one is on.
    """
    _add_entry("role", plugin, action, label, handler, icon, when, shown_unknown, unless)


def group_menu(plugin, action, label, handler, icon="", when=None, shown_unknown=False):
    """The same for a group chat's menu: handler(channel_id), when(channel_id)."""
    _add_entry("group", plugin, action, label, handler, icon, when, shown_unknown)


class Ask:
    """The answer of ask_menu()'s question. text: says exactly what will happen. yes: the label of the
    entry that does it. do(): does it, and may return a text to show."""

    def __init__(self, text, yes, do):
        self.text, self.yes, self.do = text, yes, do


def ask_menu(menu, plugin, action, label, question, icon="", when=None, shown_unknown=False):
    """An entry that asks first. question(*ids) returns an Ask, or a text when there is nothing to ask. It
    may read from Discord, but only do() may change anything."""
    key = (menu, str(plugin), str(action))

    def item_of(ids):
        return str(ids[1] if menu in ("message", "role") else ids[0])

    def is_open(item):
        got = _asked.get(key)
        return got is not None and got[0] == item and time.monotonic() < got[2]

    def add_yes(text):
        _add_entry(menu, plugin, f"{action}-yes", text, yes, icon, is_open, last=True)

    def ask(*ids):
        got = question(*ids)
        if not isinstance(got, Ask):
            return got
        item = item_of(ids)
        with _menu_lock:
            _asked[key] = (item, got, time.monotonic() + ASK_FOR)
        add_yes(got.yes)
        menu_update(menu, item)
        end = threading.Timer(ASK_FOR + 0.1, menu_update, (menu, item))
        end.daemon = True
        end.start()
        where = _PLACES[menu]
        return f'{got.text} If so, right-click the {where} again within {ASK_FOR:.0f} seconds and pick "{got.yes}".'

    def yes(*ids):
        item = item_of(ids)
        with _menu_lock:
            asked = _asked.pop(key) if is_open(item) else None  # taken out: a second click does nothing
        menu_update(menu, item)
        if asked is None:
            return "Nothing was changed, as that question is over. Start again from the menu."
        return asked[1].do()

    _add_entry(menu, plugin, action, label, ask, icon, when, shown_unknown)
    add_yes("Yes")


def remove_entries(menu, plugin):
    """For a plugin whose entries change."""
    with _menu_lock:
        for key in [k for k in _menu if k[:2] == (menu, plugin)]:
            del _menu[key]
            _answers.pop(key, None)
    api_hooks["menu_changed"]()


def role_guild(role_id):
    """The id of the server a role belongs to, or None if not seen. Never asks Discord."""
    import oncord_guilds  # it imports oncord_api, which imports this module

    return oncord_guilds.role_guild(role_id)


def menu_entries():
    """[(plugin, action, label, icon, menu, when, unless[, needs])], the "Yes" entries of ask_menu() last so they
    never push another one down. when: "" (always shown), "hide" (unless its answer is True) or "show"
    (unless it is False)."""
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
                *([e["needs"]] if e["needs"] else []),
            )
            for (m, p, a), e in sorted(_menu.items(), key=lambda entry: entry[1]["last"])
        ]


def menu_update(menu, *ids):
    """Ask when() again about these ids. Cheap: nothing is written if no answer changed."""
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
    """[(plugin, action, menu, id)] for native-menu-when.txt: the ids whose answer flips the entry's
    default."""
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
    """[(plugin, action, label, icon)]"""
    return [e[:4] for e in menu_entries() if e[4] == "message"]


def menu_click(menu, plugin, action, a, b, wait=False):
    """Run a clicked entry's handler in a thread, as a user action, for the "?" lines core/oncord_native.py
    reads.

    a, b: channel and message id, user and server id, server id and "0", role and server id, or channel id and "0".
    Server "0": none, or Phoenix didn't say. Returns the thread (wait=True joins it), or None if nothing ran.
    """
    with _menu_lock:
        entry = _menu.get((str(menu), str(plugin), str(action)))
    a, b = str(a), str(b)
    if menu in ("button", "hover") and a == "0":  # the bar doesn't know its channel
        import open_channel  # it imports oncord_api's modules, which import this one

        a = open_channel.channel_of(b) or open_channel.current() or "0"
    if entry is None or not a.isdigit() or not b.isdigit() or a == "0":
        return None
    if menu in ("message", "button", "hover"):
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

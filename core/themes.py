# SPDX-License-Identifier: GPL-3.0-or-later
"""Themes: .css files in the themes folder, switched on in settings.json ("themes": ["midnight.theme.css",
...]).

Only a file's colour variables count; the theme switched on last wins, and QuickCSS's own colours go on top. Nothing is
ever downloaded: @import and image addresses are ignored.
"""

import os
import re
import threading
import time

import oncord_api
import paths
import plugin_loader
import settings_store
from logs import log, what

LAYER = "Themes"  # in palette_layers; sorts after "ClientTheme", so themes win
MAX_BYTES = 1024 * 1024  # bigger files aren't used
MAX_SHOWN = 60
TITLE_CHARS, DESCRIPTION_CHARS = 60, 200
NO_COLOURS = "Uses no colours Discord knows"


def folder():
    path = paths.config_dir() / "themes"
    path.mkdir(parents=True, exist_ok=True)
    return path


_DEVICE = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)\.", re.I)  # reserved names on Windows


def safe_name(name):
    """Is this a valid theme file name on every system? Never true for a path."""
    if not isinstance(name, str) or not name.lower().endswith(".css") or name.startswith(".") or name != name.strip():
        return False
    if re.search(r'[\x00-\x1f\x7f\\/:*?"<>|]', name) or _DEVICE.match(name):
        return False
    try:
        return len(name.encode("utf-8")) <= 200
    except UnicodeEncodeError:
        return False


def files():
    try:
        found = [p.name for p in folder().iterdir() if safe_name(p.name) and p.is_file()]
    except OSError:
        return []
    return sorted(found, key=lambda name: (name.casefold(), name))


def enabled():
    """The names switched on, oldest first."""
    names = settings_store.settings().get("themes")
    return [n for n in names if isinstance(n, str)] if isinstance(names, list) else []


MAX_VARIABLES, MAX_VALUE, MAX_ROUNDS = 5000, 2000, 10
_USES = re.compile(r"var\(\s*--([a-z0-9_-]+)", re.I)


def _without_comments(css):
    kept, at = [], 0
    while (start := css.find("/*", at)) >= 0:
        kept.append(css[at:start])
        end = css.find("*/", start + 2)
        if end < 0:
            return "".join(kept)
        at = end + 2
    return "".join(kept) + css[at:]


def _tame(css, declarations):
    """Only the file's variables, without circular ones or ones that grow huge once filled in: themes come
    from strangers."""
    css = re.sub(r"[\w-]{100,}|\s{100,}", " ", _without_comments(css))
    found = declarations(css)[:MAX_VARIABLES]
    uses = [[u.lower() for u in _USES.findall(value)] if len(value) <= MAX_VALUE else None for _name, value in found]
    last = {name: i for i, (name, _value) in enumerate(found)}
    size = {}  # variable -> length once filled in; circular ones never get one

    def filled(i):
        if uses[i] is None or any(u in last and u not in size for u in uses[i]):
            return None
        total = len(found[i][1]) + sum(size.get(u, 0) for u in uses[i])
        return total if total <= MAX_VALUE else None

    for _ in range(MAX_ROUNDS):
        ready = {name: n for name, i in last.items() if name not in size and (n := filled(i)) is not None}
        if not ready:
            break
        size.update(ready)
    return "".join(
        f"--{name}: {value};\n" for i, (name, value) in enumerate(found) if name in size and filled(i) is not None
    )


def _colours(css):
    """{Phoenix token: 0xRRGGBBAA}, through QuickCSS's parser."""
    quick_css = plugin_loader.find("QuickCSS")
    if quick_css is None:
        return {}
    return quick_css.compile_css(_tame(css, quick_css.declarations))["colors"]


# a tag starts a line, or is one of the known ones anywhere (some themes put all on one line)
_TAG = re.compile(r"(?:^[ \t]*@(\w+)|\s@(name|description|author|version|source|website|license)\b)", re.M)


def _header(css):
    """The tags in the comment at the top of a theme: {"name": ..., "author": ...}."""
    css = css.lstrip("\ufeff \t\r\n")
    end = css.find("*/")
    if not css.startswith("/**") or end < 3:
        return {}
    body = re.sub(r"^[ \t]*\*+", "", css[3 : min(end, 10000)], flags=re.M)
    parts = _TAG.split(body)  # text, then two groups and the text for each tag
    tags = {}
    for own_line, known, text in zip(parts[1::3], parts[2::3], parts[3::3], strict=False):
        tags.setdefault((own_line or known).lower(), text)
    return tags


def _clean(text, most):
    """Text on one line, without control characters, cut to `most` characters."""
    text = " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", " ", text).split())
    return text if len(text) <= most else text[: most - 1].rstrip() + "\u2026"


def _short_name(name):
    return _clean(re.sub(r"(\.theme)?\.css$", "", name, flags=re.I), TITLE_CHARS) or name


def _parse(name, raw):
    if len(raw) > MAX_BYTES:
        return _short_name(name), "Too big to use (over 1 MB)", {}
    css = raw.decode("utf-8", errors="replace")
    tags = _header(css)
    title = _clean(tags.get("name", ""), TITLE_CHARS) or _short_name(name)
    description, author = (_clean(tags.get(tag, ""), DESCRIPTION_CHARS) for tag in ("description", "author"))
    if author:
        description = f"{description.rstrip('.')}, by {author}" if description else f"By {author}"
    colours = _colours(css)
    return title, _clean(description, DESCRIPTION_CHARS) if colours else NO_COLOURS, colours


_read = {}  # file name -> (stamp, (title, description, colours))


def _theme(name):
    """(title, description, colours) of a file, cached until it changes."""
    try:
        path = folder() / name
        st = path.stat()
        stamp = (st.st_mtime_ns, st.st_size, st.st_ino)
        known = _read.get(name)
        # just saved: a second save could have the same timestamp
        fresh = abs(time.time_ns() - st.st_mtime_ns) < settings_store.FRESH
        if known and known[0] == stamp and not fresh:
            return known[1]
        with open(path, "rb") as f:
            result = _parse(name, f.read(MAX_BYTES + 1))
    except Exception as e:
        if not isinstance(e, OSError):
            log.warning("theme %s: %s", name, what(e))
        return _short_name(name), "Couldn't be read", {}
    _read[name] = (stamp, result)
    return result


def listing():
    """[(file name, title, description, on)], at most MAX_SHOWN; those that are on always fit."""
    on = set(enabled())
    names = files()
    shown = set(sorted(names, key=lambda name: name not in on)[:MAX_SHOWN])
    return [(name, *_theme(name)[:2], name in on) for name in names if name in shown]


def set_on(filename, on):
    """False if there is no such file."""
    there = files()
    # the page's files collapse spaces, so a name with two in a row comes back with one
    name = filename if filename in there else next((n for n in there if " ".join(n.split()) == filename), None)
    if name is None:
        return False

    def change(data):
        names = data.get("themes")
        names = [n for n in names if isinstance(n, str)] if isinstance(names, list) else []
        if on and name not in names:
            names.append(name)
        elif not on:
            names = [n for n in names if n != name]
        data["themes"] = names

    settings_store.edit_settings(change)
    return True


def colours():
    """The palette layer: the colours of every theme that is on, the last one on top."""
    out = {}
    names = enabled()
    there = files() if names else ()
    for name in names:
        if name in there:
            out.update(_theme(name)[2])
    return out


def _stamp():
    """A value that changes when a theme is added, saved, renamed or deleted."""
    out = []
    for name in files():
        try:
            st = os.stat(folder() / name)
            out.append((name, st.st_mtime_ns, st.st_size))
        except OSError:
            pass
    return out


_seen = {"stamp": None}


def check(changed):
    """Call changed() if the folder changed since the last call."""
    stamp = _stamp()
    if stamp != _seen["stamp"]:
        _seen["stamp"] = stamp
        for name in set(_read) - {entry[0] for entry in stamp}:
            _read.pop(name, None)
        changed()


def _watch(changed, interval):
    while True:
        time.sleep(interval)
        try:
            check(changed)
        except Exception as e:  # keep the thread alive
            log.warning("themes: %s", what(e))


def start(changed=None, interval=1.0):
    """Register the palette layer and watch the folder. changed() by default rewrites the native page's
    files."""
    if changed is None:
        import oncord_native

        changed = oncord_native.write_state
    oncord_api.palette_layers[LAYER] = colours
    _seen["stamp"] = _stamp()
    threading.Thread(target=_watch, args=(changed, interval), daemon=True, name="oncord-themes").start()

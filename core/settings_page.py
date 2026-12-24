# SPDX-License-Identifier: GPL-3.0-or-later
"""The oncord page's own options, buttons, themes and backup rows."""

import os
import subprocess
import sys
import threading

import colours

import backup
import launcher
import notices
import oncord_native
import own_plugins
import phoenix_fit
import plugin_loader
import settings_store
import themes
import updater
from desktop import edit_text, open_path
from logs import LOG_FILE, log, what


def options():
    """The switches in Settings -> oncord -> Settings: [(key, label, description, on)]."""
    data = settings_store.settings()
    return [
        (
            "auto_update",
            "Update automatically",
            "Tells you about new versions. A click on Update Now gets them"
            if updater.git_click()
            else "Downloads new versions and uses them the next time Discord starts",
            bool(data.get("auto_update", True)),
        ),
        (
            "test_versions",
            "Get beta versions",
            "New and barely tested. Discord could break or not start. Switch this off to go back",
            bool(data.get("test_versions")),
        ),
        (
            "launcher",
            "Open oncord with Discord",
            "Makes your usual Discord shortcut open Discord with oncord",
            launcher.enabled(),
        ),
        (
            "debug",
            "Debug logging",
            "Writes the name of every request and event to oncord's log",
            bool(data.get("debug")),
        ),
        (
            "load_notification",
            "Notify me when oncord loads",
            "Tells you the version and how many plugins are on when Discord starts",
            bool(data.get("load_notification", True)),
        ),
        (
            "motion",
            "Moving bunny and clouds",
            "Switch this off to keep the pictures on oncord's pages still",
            bool(data.get("motion", True)),
        ),
    ]


def set_option(key, on):
    if key == "launcher":
        try:
            for line in launcher.inject() if on else launcher.uninject():
                log.info("launcher: %s", line)
        except Exception as e:
            log.warning("launcher: couldn't %s: %s", "inject" if on else "uninject", e)
    elif key in ("debug", "auto_update", "test_versions", "load_notification", "motion"):
        settings_store.edit_settings(lambda data: data.update({key: on}))
    log.info("option %s turned %s", key, "on" if on else "off")
    if key == "auto_update" and on:
        threading.Thread(target=updater.check_once, daemon=True).start()
    elif key == "test_versions":
        threading.Thread(target=updater.test_versions_changed, args=(on,), daemon=True).start()


def restart_discord():
    """A separate process does it, because this proxy is stopped too."""
    root = updater.ROOT
    if os.name == "nt":
        exe = root / "oncord.exe"
        # a fresh PyInstaller environment for it (see windows/oncord.py)
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.Popen(
            [str(exe), "restart"],
            close_fds=True,
            env=env,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW,
        )
    else:
        subprocess.Popen(
            [
                "bash",
                str(root / ("macos/oncord" if sys.platform == "darwin" else "oncord")),
                "--restart",
                str(os.getpid()),
            ],
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def open_css():
    """Open quickcss.css in an editor, and turn QuickCSS on, as the file does nothing without it."""
    import plugin_switch  # circular: it imports this module

    plugin = plugin_loader.find("QuickCSS")
    path = plugin.open_file()
    if not plugin_loader.is_on("QuickCSS"):
        plugin_switch.set_plugin("QuickCSS", True)
    edit_text(path)


# Sent to the page as the settings of made-up plugins; a native side that doesn't know them skips them.
THEMES, COLOURS, BACKUP = "~themes", "~colours", "~backup"
_backup_status = {"text": ""}


def page_rows():
    """[(part, key, type, value, label, description, choices)], in the form of plugin settings."""
    rows = [(THEMES, name, "bool", on, title, text, ()) for name, title, text, on in themes.listing()]
    rows += colours.rows(COLOURS)
    rows += own_plugins.page_rows()
    rows.append((BACKUP, "status", "text", _backup_status["text"], "", "", ()))
    rows.append((BACKUP, "left_out", "text", backup.LEFT_OUT_TEXT, "", "", ()))
    return rows


def set_page_value(part, key, value):
    """Set a value from page_rows(). False if part is a real plugin instead."""
    if part == THEMES:
        themes.set_on(key, value == "1")
    elif part == COLOURS:
        try:
            colours.change(key, value)
        except ValueError as e:
            log.warning("colours: %s: not %s, nothing changed", key, e)
    return part in (THEMES, COLOURS, BACKUP, own_plugins.PART)


def _say(text):
    """Also as a banner, because the page only redraws when something moves on it."""
    _backup_status["text"] = text
    oncord_native.write_state()
    notices.show_notice("Backup & Restore", text)


def save_backup():
    try:
        path = backup.export_settings()
    except (OSError, ValueError) as e:
        log.warning("backup: %s", e)
        _say("Couldn't save the backup")
        return
    _say(f"Saved {path.name} in {path.parent.name}")


def restore_backup():
    path = backup.pick_file()  # blocks until the dialog closes
    if path is None:
        return
    ok, text = backup.import_settings(path)
    log.info("restore: %s", text)
    _say(text)


def _in_background(run):
    threading.Thread(target=run, daemon=True, name="oncord-page").start()


PAGE_ACTIONS = {
    "open_settings": lambda: open_path(settings_store.CONFIG.parent),
    "open_logs": lambda: open_path(LOG_FILE.parent),
    "open_source": lambda: open_path("https://github.com/orqz/oncord"),
    "open_releases": lambda: open_path("https://github.com/orqz/oncord/releases"),
    "open_chat": lambda: open_path("https://oncord.dev/discord"),
    # from the native side, not a button (check_rows in preload/ui/sidebar.c)
    "no_page_rows": lambda: phoenix_fit.rows_missing("no row there opens a page the way oncord knows"),
    "no_last_row": lambda: phoenix_fit.rows_missing("the Log Out row never came"),
    "check_updates": lambda: threading.Thread(target=updater.check_now, daemon=True).start(),
    "try_again": lambda: threading.Thread(target=updater.try_again, daemon=True).start(),
    "apply_update": lambda: threading.Thread(target=updater.apply_now, daemon=True).start(),
    "restart": lambda: restart_discord(),
    "open_css": lambda: open_css(),
    "open_themes": lambda: open_path(themes.folder()),
    "open_plugins": lambda: open_path(own_plugins.open_folder()),
    "open_guide": lambda: open_path("https://github.com/orqz/oncord/blob/main/docs/writing-plugins.md"),
    "allow_plugins": own_plugins.allow,
    "export_settings": lambda: _in_background(save_backup),
    "import_settings": lambda: _in_background(restore_backup),
}


def page_action(name):
    """Run a button of the oncord page ("*name" lines in core/oncord_native.py)."""
    run = PAGE_ACTIONS.get(name)
    if not run:
        return
    try:
        run()
        log.info("page: %s", name)
    except Exception as e:
        log.warning("page: couldn't %s: %s", name, what(e))


def open_link(url):
    try:
        open_path(url)
        return True
    except Exception as e:
        log.warning("couldn't open a link: %s", what(e))
        return False

# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord.log: nothing private in it (people paste it into bug reports), and it doesn't grow forever."""

import pathlib
import types
from unittest import mock

from parity_common import ROOT, P

import files
import http_traffic
import logs
import menus
import notices
import oncord_native
import plugin_commands
import plugin_loader

SECRET = "hunter2"


def written(run):
    """What run() adds to oncord.log."""
    before = logs.LOG_FILE.stat().st_size
    run()
    return logs.LOG_FILE.read_bytes()[before:].decode("utf-8").replace("\r\n", "\n")


def test_settings():
    plugin = P["GifProviderSwitcher"]
    key = next(k for k, d in plugin.SETTINGS.defs.items() if d["type"] == "string")
    new = written(lambda: plugin_commands.set_plugin_setting(plugin.NAME, key, SECRET))
    assert plugin.SETTINGS.get(key) == SECRET
    assert f"{plugin.NAME}.{key} changed" in new and SECRET not in new, new
    choice = next(k for k, d in plugin.SETTINGS.defs.items() if d["type"] == "select")
    new = written(lambda: plugin_commands.set_plugin_setting(plugin.NAME, choice, SECRET))
    assert f"{plugin.NAME}.{choice}: " in new and SECRET not in new, new


def test_notices():
    with (
        mock.patch.object(plugin_loader, "is_on", lambda name: True),
        mock.patch.object(oncord_native, "notice", lambda *a, **k: True),
    ):
        new = written(lambda: notices.show_notice(SECRET, SECRET))
    assert "in-app notice shown" in new and SECRET not in new, new


def test_requests():
    assert logs.where(f"/api/v9/channels/1/messages/search?content={SECRET}") == "/api/v9/channels/1/messages/search"
    assert SECRET not in logs.where(f"/api/v9/webhooks/123/{SECRET}/messages/1")
    assert SECRET not in logs.where(f"/api/v9/interactions/123/{SECRET}/callback")

    def crash(*args):
        raise ValueError(SECRET)

    req = types.SimpleNamespace(method="GET", path=f"/api/v9/x?content={SECRET}", oncord_path="/x")
    flow = types.SimpleNamespace(request=req, response=None)
    answers = types.SimpleNamespace(NAME="Some", on_request=lambda req: types.SimpleNamespace(status_code=200))
    later = types.SimpleNamespace(NAME="Late", on_request=lambda req: http_traffic.oncord_api.Later(crash))
    new = written(lambda: http_traffic.request_plugins(flow, req, [later, answers]))
    assert "Late crashed finishing GET /api/v9/x\n" in new and "Some answered GET /api/v9/x -> 200" in new, new
    assert SECRET not in new, new


def test_no_whole_path_is_logged():
    for file in sorted((ROOT / "core").glob("*.py")):
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if "log." in line and ("req.path" in line or "request.path" in line or "pretty_url" in line):
                assert "where(" in line, f"{file.name}:{number} logs a request with its query"


def test_errors():
    def quotes_data():
        int(SECRET)

    def chained():
        try:
            quotes_data()
        except ValueError as e:
            raise KeyError(SECRET) from e

    plugin = types.SimpleNamespace(NAME="Bad", quotes=quotes_data, chained=chained, bug=lambda: None + 1)
    new = written(lambda: plugin_loader.call(plugin, "chained"))
    assert SECRET not in new and "ValueError" in new and "KeyError" in new and "in quotes_data" in new, new
    # an error about the code keeps its text
    assert "unsupported operand" in written(lambda: plugin_loader.call(plugin, "bug"))
    assert logs.what(FileNotFoundError(2, "No such file", SECRET)) == "FileNotFoundError: No such file"

    menus.message_menu("LogTest", "go", "Go", lambda channel, message: quotes_data())
    new = written(lambda: menus.menu_click("message", "LogTest", "go", "1", "2", wait=True))
    assert "LogTest: message menu go failed: ValueError" in new and SECRET not in new, new


def test_rotation():
    old = pathlib.Path(f"{logs.LOG_FILE}.1")
    handler = logs.log.handlers[0]
    with mock.patch.object(handler, "maxBytes", 2000):
        for i in range(100):
            logs.log.info("line %03d", i)
        assert logs.LOG_FILE.stat().st_size <= 2000 and old.stat().st_size <= 2000
        assert "line 099" in logs.LOG_FILE.read_text(encoding="utf-8")
        # Windows, while something else has it open: no line is lost
        with mock.patch.object(logs.os, "replace", side_effect=PermissionError):
            for i in range(100, 300):
                logs.log.info("line %03d", i)
        text = logs.LOG_FILE.read_text(encoding="utf-8")
        assert all(f"line {i}" in text for i in range(100, 300))
    assert 0 < logs.MAX_BYTES <= 10_000_000 and handler.maxBytes == logs.MAX_BYTES


def test_trim_log():
    """What the Windows launcher does with proxy.log and launcher.log."""
    log = logs.LOG_FILE.with_name("proxy.log")
    files.trim_log(log)  # none yet
    log.write_text("small")
    files.trim_log(log)
    assert log.read_text(encoding="utf-8") == "small"
    log.write_bytes(b"x" * (files.LOG_LIMIT + 1))
    files.trim_log(log)
    assert not log.exists() and pathlib.Path(f"{log}.1").stat().st_size == files.LOG_LIMIT + 1


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("logs ok")

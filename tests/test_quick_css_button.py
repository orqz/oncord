# SPDX-License-Identifier: GPL-3.0-or-later
"""The page's Quick CSS button opens quickcss.css (made if missing, never overwritten) and switches
QuickCSS on."""

import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["XDG_CONFIG_HOME"] = os.environ["ONCORD_DATA_DIR"] = tmp.name
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
sys.path.insert(0, str(ROOT / "core"))
import oncord  # noqa: F401
import plugin_loader
import settings_page

css = pathlib.Path(tmp.name) / "oncord" / "quickcss.css"
opened = []
settings_page.edit_text = lambda path: opened.append(pathlib.Path(path))
assert plugin_loader.find("QuickCSS").CSS == css, "not in the test's own folder"
assert not plugin_loader.is_on("QuickCSS")

settings_page.page_action("open_css")
assert opened == [css] and css.read_text(encoding="utf-8").strip(), opened
assert plugin_loader.is_on("QuickCSS")

css.write_text(":root { --text-normal: #fff; }", encoding="utf-8")
settings_page.page_action("open_css")
assert opened == [css, css] and css.read_text(encoding="utf-8") == ":root { --text-normal: #fff; }"
print("quick css button ok")

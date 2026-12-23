# SPDX-License-Identifier: GPL-3.0-or-later
"""Finds the plugins: plugins/<name>/plugin.py, or a single file plugins/<name>.py. Standard library only,
because the settings window uses it too."""


def find_plugins(folder):
    """([(name, path)] in order, [names of the files left out]). A folder wins over a file of the same
    name, which an update from v0.1.6 or older can leave behind, or the plugin would run twice."""
    plugins = {path.parent.name: path for path in folder.glob("*/plugin.py")}
    left_out = []
    for path in sorted(folder.glob("*.py")):
        if path.stem in plugins:
            left_out.append(path.name)
        else:
            plugins[path.stem] = path
    return [(name, plugins[name]) for name in sorted(plugins) if not name.startswith("_")], left_out

# SPDX-License-Identifier: GPL-3.0-or-later
"""mitmdump with only the parts of mitmproxy that oncord uses. The others (its own web page, LDAP sign-in, replays,
filters) take time to load and about 18 MB."""

import importlib.util
import sys

PARTS = {
    "core": "Core",
    "disable_h2c": "DisableH2C",
    "proxyserver": "Proxyserver",
    "script": "ScriptLoader",
    "next_layer": "NextLayer",
    "tlsconfig": "TlsConfig",
    "errorcheck": "ErrorCheck",
}


def mitmdump(args=None):
    # an empty package: mitmproxy's own __init__.py there imports every part
    spec = importlib.util.find_spec("mitmproxy.addons")
    sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    from mitmproxy.master import Master
    from mitmproxy.tools import cmdline
    from mitmproxy.tools.main import run

    class Proxy(Master):
        def __init__(self, options):
            super().__init__(options, with_termlog=True)
            for module, name in PARTS.items():
                self.addons.add(getattr(importlib.import_module(f"{spec.name}.{module}"), name)())

    run(Proxy, cmdline.mitmdump, sys.argv[1:] if args is None else args)


if __name__ == "__main__":
    mitmdump()

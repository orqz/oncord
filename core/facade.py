# SPDX-License-Identifier: GPL-3.0-or-later

import sys
import types


class Facade(types.ModuleType):
    def __getattr__(self, name):
        if not name.startswith("__"):
            for part in vars(self).get("_parts", ()):
                if name in vars(part):
                    return vars(part)[name]
        raise AttributeError(f"module {self.__name__!r} has no attribute {name!r}")

    def __setattr__(self, name, value):
        owners = [part for part in vars(self).get("_parts", ()) if name in vars(part)]
        for part in owners:
            setattr(part, name, value)
        if not owners or name in vars(self):
            super().__setattr__(name, value)


def join(module_name, *parts):
    module = sys.modules.get(module_name)
    if module is not None:
        module._parts = parts
        module.__class__ = Facade

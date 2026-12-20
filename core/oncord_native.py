import os
import threading
import time
from pathlib import Path

hooks = {
    "plugins": lambda: [],          # -> [(name, description, on)]
    "set_plugin": lambda name, on: None,
    "options": lambda: [],          # -> [(key, label, description, on)]: oncord's own settings
    "set_option": lambda key, on: None,
    "about": lambda: [],            # -> [line]: version and update status, for the About tab
    # -> [(plugin, key, type, value, label, description, [(value, label)])]
    "plugin_settings": lambda: [],
    "set_plugin_setting": lambda plugin, key, value: None,
    "plugin_action": lambda plugin, command: None,
    "action": lambda name: None,    # a button on the page: "*name"
    "log": None,
}

DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "oncord"
STATE = DIR / "native-state.txt"
ACTIVE = DIR / "native-active"       # the page writes Phoenix's pid here when its hooks are in
REQUESTS = DIR / "native-requests.txt"


def active():
    try:
        pid = int(ACTIVE.read_text().split()[0])
        if os.name == "nt":
            return _alive_nt(pid)
        os.kill(pid, 0)
        return True
    except (FileNotFoundError, ValueError, IndexError, ProcessLookupError):
        return False
    except PermissionError:   # alive, someone else's
        return True


def _alive_nt(pid):
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5   # access denied: alive, someone else's
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return bool(ok) and code.value == 259     # STILL_ACTIVE


def clean(text):
    # one line, no tabs: the C side splits on them
    return " ".join(str(text).split())


def write_state():
    lines = [f"{clean(name)}\t{1 if on else 0}\t{clean(desc)}\n" for name, desc, on in hooks["plugins"]()]
    lines += [f"@{clean(key)}\t{1 if on else 0}\t{clean(label)}\t{clean(desc)}\n"
              for key, label, desc, on in hooks["options"]()]
    for plugin, key, typ, value, label, desc, options in hooks["plugin_settings"]():
        shown = (1 if value else 0) if typ == "bool" else value
        opts = "|".join(f"{clean(v)}={clean(lab)}" for v, lab in options)
        lines.append("\t".join(["%" + clean(plugin), clean(key), typ, clean(shown), clean(label), clean(desc), opts]) + "\n")
    lines += [f"#{clean(line)}\n" for line in hooks["about"]()]
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text("".join(lines), encoding="utf-8", newline="\n")
    tmp.replace(STATE)


def apply_requests():
    try:
        work = REQUESTS.with_suffix(".work")
        REQUESTS.replace(work)
    except FileNotFoundError:
        return False
    names = {name for name, _desc, _on in hooks["plugins"]()}
    options = {"@" + key for key, _label, _desc, _on in hooks["options"]()}
    changed = False
    for line in work.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split("\t")
        if line.startswith("%") and len(parts) == 3:
            hooks["set_plugin_setting"](parts[0][1:], parts[1], parts[2])
            changed = True
            continue
        if line.startswith("*") and len(parts) == 1:
            hooks["action"](line[1:].strip())
            changed = True
            continue
        if line.startswith("!") and len(parts) == 2:
            hooks["plugin_action"](parts[0][1:], parts[1])
            changed = True
            continue
        if len(parts) != 2 or parts[1] not in ("0", "1"):
            continue
        if parts[0] in names:
            hooks["set_plugin"](parts[0], parts[1] == "1")
            changed = True
        elif parts[0] in options:
            hooks["set_option"](parts[0][1:], parts[1] == "1")
            changed = True
    work.unlink(missing_ok=True)
    return changed


def watch(settings_mtime, interval=0.25):
    last = None
    while True:
        try:
            changed = apply_requests()
            now = settings_mtime()
            if changed or now != last:
                last = settings_mtime()
                write_state()
        except Exception as e:   # never let the thread die
            if hooks["log"]:
                hooks["log"].error("native page bridge: %s", e)
        time.sleep(interval)


def start(settings_mtime):
    write_state()
    threading.Thread(target=watch, args=(settings_mtime,), daemon=True, name="oncord-native").start()

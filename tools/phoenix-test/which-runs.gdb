# SPDX-License-Identifier: GPL-3.0-or-later
# Which of these Phoenix functions run? Each prints HITS times (default 1) (with a short
# backtrace) the first time it's hit. Edit ADDRS, then:
#   GDB=tools/phoenix-test/which-runs.gdb tools/phoenix-test/run.sh
set pagination off
set confirm off
set print thread-events off
handle SIGPIPE SIGUSR1 SIGUSR2 SIG32 SIG33 SIG34 SIG35 nostop noprint pass
starti
python
import gdb, os
ADDRS = [int(a, 16) for a in os.environ.get("ADDRS", "").split()]
HITS = int(os.environ.get("HITS", "1"))   # how many times each prints
pid = gdb.selected_inferior().pid
exe = os.readlink(f"/proc/{pid}/exe")
base = min(int(l.split("-")[0], 16) for l in open(f"/proc/{pid}/maps") if l.rstrip().endswith(exe))
class Once(gdb.Breakpoint):
    def __init__(self, vaddr):
        super().__init__(f"*{base + vaddr:#x}", internal=False)
        self.vaddr = vaddr
        self.left = HITS
    def stop(self):
        gdb.write(f"== HIT {self.vaddr:#x}\n")
        frame, n = gdb.newest_frame(), 0
        while frame and n < int(os.environ.get("DEPTH", "8")):
            pc = frame.pc()
            gdb.write(f"   {pc - base:#x}\n" if base <= pc < base + 0x20000000 else f"   {pc:#x}\n")
            frame, n = frame.older(), n + 1
        self.left -= 1
        if self.left <= 0:
            self.enabled = False
        return False
for a in ADDRS:
    Once(a)
gdb.write(f"base {base:#x}, watching {len(ADDRS)} functions\n")
end
continue

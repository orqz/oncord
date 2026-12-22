# SPDX-License-Identifier: GPL-3.0-or-later
"""A Rust struct's field offsets, read from its derived Debug impl.

    python -I tools/re/debug_fields.py BINARY ADDR [ADDR ...]

A derived Debug calls DebugStruct::field(name, &self.field) once per field, so before
each call the name's address and length are loaded, and the value pointer with
`lea <value arg>, [<self> + offset]` (`mov <value arg>, <self>` for offset 0). This prints
`offset  name` for each call it can read, in x86-64 Linux (ELF) and Windows (PE) builds.
The value pointer is in rcx on Linux (builder, name, len, value, vtable) and in r9 on
Windows (vtable on the stack).

The style offsets in plugins/in_app_notices/native.* come from StyleRefinement's and
TextStyleRefinement's Debug.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from native_fn import Binary


def fields(b, start):
    """[(offset, name)] in the order the Debug impl prints them."""
    import capstone
    from capstone import x86

    s, e = b.bounds(start)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    value_reg = "r9" if b.kind == "pe" else "rcx"
    name_reg = "rdx" if b.kind == "pe" else "rsi"
    len_regs = ("r8", "r8d") if b.kind == "pe" else ("rdx", "edx")
    out = []
    seen = {}  # since the last call: name address, name length, value offset

    def reg(r):
        return md.reg_name(r) if r else None

    for i in md.disasm(b.read(s, e - s), s):
        ops = i.operands
        if i.mnemonic == "lea" and len(ops) == 2 and ops[1].type == x86.X86_OP_MEM:
            dst, mem = reg(ops[0].reg), ops[1].mem
            if reg(mem.base) == "rip" and dst == name_reg:
                seen["name"] = i.address + i.size + mem.disp
            elif dst == value_reg and reg(mem.base) not in ("rip", "rsp", "rbp") and not mem.index:
                seen["off"] = mem.disp
        elif i.mnemonic == "mov" and len(ops) == 2 and ops[0].type == x86.X86_OP_REG:
            dst = reg(ops[0].reg)
            if dst in len_regs and ops[1].type == x86.X86_OP_IMM and 0 < ops[1].imm < 64:
                seen["len"] = ops[1].imm
            elif dst == value_reg and ops[1].type == x86.X86_OP_REG and reg(ops[1].reg) not in ("rsp", "rbp"):
                seen["off"] = 0
        elif i.mnemonic in ("call", "jmp") and i.op_str.startswith(("qword", "0x")):
            if "name" in seen and "len" in seen and "off" in seen:
                name = b.read(seen["name"], seen["len"]).decode("utf-8", "replace")
                if name.isidentifier():
                    out.append((seen["off"], name))
            seen = {}
    return out


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    b = Binary(argv[0])
    for a in argv[1:]:
        va = int(a, 16)
        print(f"# {va:#x}")
        for off, name in fields(b, va):
            print(f"{off:#06x}  {name}")


if __name__ == "__main__":
    main(sys.argv[1:])

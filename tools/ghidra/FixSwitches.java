// SPDX-License-Identifier: GPL-3.0-or-later
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.JumpTable;
import java.io.*;
import java.util.ArrayList;

public class FixSwitches extends GhidraScript {
  public void run() throws Exception {
    long[][] t = {
{0x16483539L, 0x1648353bL, 0x1648401fL, 0x16484012L, 0x1648354cL, 0x1648356aL, 0x164836f6L, 0x16483578L, 0x16484018L, 0x16483884L},
{0x1648358aL, 0x1648370aL, 0x1648358cL, 0x1648402cL, 0x16483898L},
{0x163f66b4L, 0x163f66b6L, 0x163f8d44L, 0x163f8d37L, 0x163f683fL, 0x163f6859L, 0x163f8d50L, 0x163f8d41L, 0x163f77dbL},
{0x163f6867L, 0x163f6869L, 0x163f8d60L, 0x163f8d51L, 0x163f77ebL},
{0x1596c0f5L, 0x1596c0f7L, 0x1596c6a1L, 0x1596c694L, 0x1596c26bL, 0x1596c280L, 0x1596c6adL, 0x1596c69eL, 0x1596c35bL},
{0x1596c28eL, 0x1596c290L, 0x1596c6bdL, 0x1596c6aeL, 0x1596c36bL},
    };
    for (long[] row : t) {
      Address jmp = toAddr(row[0]);
      Function fn = getFunctionContaining(jmp);
      ArrayList<Address> d = new ArrayList<>();
      for (int i=1;i<row.length;i++) d.add(toAddr(row[i]));
      new JumpTable(jmp, d, true, 0).writeOverride(fn);
      println("override " + jmp + " -> " + d.size() + " cases in " + fn.getName());
    }
    DecompInterface di = new DecompInterface(); di.openProgram(currentProgram);
    PrintWriter out = new PrintWriter(new FileWriter(System.getProperty("user.home")+"/ghidra/typing_decomp.c"));
    for (Function fn : currentProgram.getFunctionManager().getFunctions(true)) {
      if (!fn.getName().startsWith("typing_ops")) continue;
      DecompileResults r = di.decompileFunction(fn, 300, monitor);
      boolean ok = r.decompileCompleted();
      println(fn.getName() + (ok ? " OK" : " FAILED"));
      out.println("// ===== "+fn.getName()+" @ "+fn.getEntryPoint()+" =====");
      out.println(ok ? r.getDecompiledFunction().getC() : "// FAILED: "+r.getErrorMessage());
    }
    out.close(); di.dispose();
  }
}

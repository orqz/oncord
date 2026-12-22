// SPDX-License-Identifier: GPL-3.0-or-later
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;
import java.io.*;

public class TypingFuncs extends GhidraScript {
  public void run() throws Exception {
    long[][] f = {
      {0x16483510L,0x16484224L},{0x168a3770L,0x168a3ba4L},{0x168a3550L,0x168a3640L},
      {0x163f6660L,0x163f9b3eL},{0x1596c0c9L,0x1596c871L}};
    String[] names = {"typing_ops_L84_L87","typing_ops_L67_L84","typing_ops_L207_small","typing_ops_L207_big","typing_ops_L84_b"};
    Listing L = currentProgram.getListing();
    // remove any functions the earlier manual attempts made in these regions
    for (long[] r : f) {
      AddressSet s = new AddressSet(toAddr(r[0]), toAddr(r[1]-1));
      for (Function fn : L.getFunctions(s, true)) currentProgram.getFunctionManager().removeFunction(fn.getEntryPoint());
      Function c = L.getFunctionContaining(toAddr(r[0]));
      if (c != null) currentProgram.getFunctionManager().removeFunction(c.getEntryPoint());
    }
    DecompInterface di = new DecompInterface(); di.openProgram(currentProgram);
    PrintWriter out = new PrintWriter(new FileWriter(System.getProperty("user.home")+"/ghidra/typing_decomp.c"));
    for (int i=0;i<f.length;i++) {
      Address a = toAddr(f[i][0]); AddressSet body = new AddressSet(a, toAddr(f[i][1]-1));
      new DisassembleCommand(a, body, true).applyTo(currentProgram, monitor);
      boolean ok = new CreateFunctionCmd(names[i], a, body, SourceType.USER_DEFINED).applyTo(currentProgram, monitor);
      Function fn = getFunctionAt(a);
      println(names[i]+" @ "+a+" created="+ok+" fn="+(fn!=null));
      if (fn != null) {
        DecompileResults r = di.decompileFunction(fn, 120, monitor);
        out.println("// ===== "+names[i]+" @ "+a+" =====");
        out.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// FAILED: "+r.getErrorMessage());
      }
    }
    out.close(); di.dispose();
  }
}

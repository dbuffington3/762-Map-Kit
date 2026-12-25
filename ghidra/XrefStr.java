// Decompile every function that refers to a string containing the given text. args: <text> <out dir>
//@category HardLife
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.Reference;

import java.io.*;

public class XrefStr extends GhidraScript {
    public void run() throws Exception {
        DecompInterface d = new DecompInterface();
        d.openProgram(currentProgram);
        for (Data s : currentProgram.getListing().getDefinedData(true)) {
            Object v = s.getValue();
            if (v == null || !v.toString().contains(getScriptArgs()[0])) continue;
            for (Reference r : getReferencesTo(s.getAddress())) {
                Function f = getFunctionContaining(r.getFromAddress());
                if (f == null) continue;
                println("XREF " + f.getName(true) + " @ " + f.getEntryPoint());
                try (PrintWriter w = new PrintWriter(new File(getScriptArgs()[1], "x_" + f.getEntryPoint() + ".c"), "UTF-8")) {
                    w.print("// " + f.getName(true) + "\n" + d.decompileFunction(f, 180, monitor).getDecompiledFunction().getC());
                }
            }
        }
    }
}

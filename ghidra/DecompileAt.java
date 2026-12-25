// Decompile the functions at given addresses. args: <out dir> <addr:label>...
//@category HardLife
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.Function;
import java.io.*;

public class DecompileAt extends GhidraScript {
    public void run() throws Exception {
        DecompInterface d = new DecompInterface();
        d.openProgram(currentProgram);
        String[] a = getScriptArgs();
        for (int i = 1; i < a.length; i++) {
            String[] p = a[i].split("@");
            Function f = getFunctionContaining(toAddr(p[0]));
            if (f == null) { println("NONE " + p[0]); continue; }
            DecompileResults r = d.decompileFunction(f, 180, monitor);
            if (!r.decompileCompleted()) { println("FAILED " + p[0]); continue; }
            try (PrintWriter w = new PrintWriter(new File(a[0], p[1] + "_" + f.getEntryPoint() + ".c"), "UTF-8")) {
                w.print("// " + p[1] + " = " + f.getName(true) + "\n" + r.getDecompiledFunction().getC());
            }
            println("OK " + p[1] + " " + currentProgram.getName());
        }
    }
}

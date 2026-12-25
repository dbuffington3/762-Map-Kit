// Write the decompiled C of every function whose full name matches a pattern. args: <out dir> <file holding a regex>
//@category HardLife
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.Function;
import java.io.*;
import java.util.regex.Pattern;

public class Decompile extends GhidraScript {
    public void run() throws Exception {
        Pattern p = Pattern.compile(java.nio.file.Files.readString(java.nio.file.Path.of(getScriptArgs()[1])).trim());
        DecompInterface d = new DecompInterface();
        d.openProgram(currentProgram);
        int n = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            String name = f.getName(true);
            if (!p.matcher(name).find()) continue;
            DecompileResults r = d.decompileFunction(f, 180, monitor);
            if (!r.decompileCompleted()) continue;
            String file = name.replaceAll("[^A-Za-z0-9_]+", "_");
            if (file.length() > 90) file = file.substring(0, 90);
            try (PrintWriter w = new PrintWriter(new File(getScriptArgs()[0], file + "_" + f.getEntryPoint() + ".c"), "UTF-8")) {
                w.print("// " + name + " @ " + f.getEntryPoint() + "\n" + r.getDecompiledFunction().getC());
            }
            n++;
        }
        println("DECOMPILED " + n);
    }
}

// Print the names of functions matching a regex read from a file. args: <pattern file>
//@category HardLife
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import java.nio.file.*;
import java.util.regex.Pattern;

public class ListFuncs extends GhidraScript {
    public void run() throws Exception {
        Pattern p = Pattern.compile(new String(Files.readAllBytes(Paths.get(getScriptArgs()[0]))).trim(), Pattern.CASE_INSENSITIVE);
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            String n = f.getName(true);
            if (p.matcher(n).find() && !n.contains("unwind") && !n.contains("std::")) println("FN " + n);
        }
    }
}

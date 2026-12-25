import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;

public class Asm extends GhidraScript {
    public void run() throws Exception {
        for (String a : getScriptArgs()) {
            Function f = getFunctionAt(toAddr(a));
            println("ASM FUNC " + a + " " + (f == null ? "?" : f.getName(true)));
            if (f == null) continue;
            InstructionIterator it = currentProgram.getListing().getInstructions(f.getBody(), true);
            int n = 0;
            while (it.hasNext() && n++ < 220) {
                Instruction i = it.next();
                println("ASM " + i.getAddress() + " " + i);
            }
        }
    }
}

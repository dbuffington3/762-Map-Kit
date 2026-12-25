// List a class vtable as offset -> function name. args: <symbol name substring>
//@category HardLife
import ghidra.app.script.GhidraScript;
import ghidra.program.model.symbol.Symbol;
import ghidra.program.model.listing.Function;

public class VTable extends GhidraScript {
    public void run() throws Exception {
        for (Symbol s : currentProgram.getSymbolTable().getAllSymbols(true)) {
            String n = s.getName(true);
            if (!(n.startsWith("TextParser::") && n.contains("vftable"))) continue;
            println("VT " + n + " " + s.getAddress());
            for (int off = 0; off < 0xc0; off += 4) {
                int v = getInt(s.getAddress().add(off));
                Function f = getFunctionAt(toAddr(v & 0xffffffffL));
                if (f == null) break;
                println("VT +0x" + Integer.toHexString(off) + " " + f.getName(true) + " | " + f.getPrototypeString(false, false));
            }
        }
    }
}

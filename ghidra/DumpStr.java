// Print the string behind each symbol whose name starts with a prefix, plus named string globals.
//@category HardLife
import ghidra.app.script.GhidraScript;
import ghidra.program.model.symbol.Symbol;
import ghidra.program.model.address.Address;

public class DumpStr extends GhidraScript {
    public void run() throws Exception {
        String[] want = {"s_LevelBuild_cfg","s_Spots_Spots_dir","s_Torch_ini","s_index_s3p","s_marks_cp","s_grass","s_PhysicsGeom","PHYSGEOM_PREFIX","s_LMInfo","_s_LMInfo","s_StairEdges","s_lmpInfo","s__Index_s3p","s_dim","s_VertexLight","s_minimap","s_SunMoon","s_PartEffects","s_SoundMusic"};
        for (String w : want) for (Symbol s : currentProgram.getSymbolTable().getSymbols(w)) {
            Address a = s.getAddress();
            if (w.equals("PHYSGEOM_PREFIX")) a = toAddr(getInt(a) & 0xffffffffL);
            StringBuilder b = new StringBuilder();
            for (int i = 0; i < 40; i++) { byte c = getByte(a.add(i)); if (c == 0) break; b.append((char) c); }
            println("STR " + w + " = [" + b + "]");
        }
    }
}

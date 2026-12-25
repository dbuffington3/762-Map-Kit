// prints global symbol addresses and structure layouts
import ghidra.app.script.GhidraScript;
import ghidra.program.model.data.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class SymInfo extends GhidraScript {
    public void run() throws Exception {
        Set<String> syms = Set.of("MainRenderableWorld", "MainWorld", "MainCamera", "GlobalWorld");
        for (Symbol s : currentProgram.getSymbolTable().getAllSymbols(true))
            if (syms.contains(s.getName()) || s.getName(true).matches("(CellGeometry|RenderableWorld|RenderableWorldData)::[`\\w]*vftable.*")) println("SYM " + s.getName(true) + " " + s.getAddress());
        Set<String> types = Set.of("CellGeometry", "RenderableWorld", "World", "RenderableWorldData", "WorldGeometryData",
            "BuildingData", "StaticWorldMeshData", "WorldObjectMeshData", "SingleWorldObjectData");
        Iterator<DataType> it = currentProgram.getDataTypeManager().getAllDataTypes();
        while (it.hasNext()) {
            DataType d = it.next();
            if (!(d instanceof Structure) || !types.contains(d.getName())) continue;
            println("TYPE " + d.getName() + " " + d.getLength());
            for (DataTypeComponent c : ((Structure) d).getDefinedComponents())
                println("F " + c.getOffset() + " " + c.getFieldName() + " " + c.getDataType().getName());
        }
    }
}

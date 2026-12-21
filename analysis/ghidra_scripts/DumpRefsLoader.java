// @category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;
import java.io.*;

public class DumpRefsLoader extends GhidraScript {
    public void run() throws Exception {
        File out = new File("/home/rafal/xeltek/analysis/loader_decomp.txt");
        PrintWriter w = new PrintWriter(out);
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        Address target = sp.getAddress(0x20040000L);
        DecompInterface decomp = new DecompInterface();
        decomp.openProgram(currentProgram);
        FunctionManager fm = currentProgram.getFunctionManager();
        ReferenceManager rm = currentProgram.getReferenceManager();
        java.util.Set<Function> funcs = new java.util.LinkedHashSet<>();
        // any references to target
        ReferenceIterator it = rm.getReferencesTo(target);
        while (it.hasNext()) {
            Reference r = it.next();
            Address from = r.getFromAddress();
            Function f = fm.getFunctionContaining(from);
            if (f != null) funcs.add(f);
        }
        w.println("// functions referencing " + target + ": " + funcs.size());
        for (Function f : funcs) {
            w.println("// ===== " + f.getName() + " @ " + f.getEntryPoint());
            DecompileResults res = decomp.decompileFunction(f, 60, monitor);
            if (res.decompileCompleted()) w.println(res.getDecompiledFunction().getC());
            else w.println("// decompile failed");
        }
        w.close();
        println("wrote " + out + " funcs=" + funcs.size());
    }
}

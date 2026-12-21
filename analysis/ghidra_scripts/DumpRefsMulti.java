// @category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;
import java.io.*;
public class DumpRefsMulti extends GhidraScript {
  public void run() throws Exception {
    long[] targets={0x20005ee8L,0x20003e98L,0x20003e94L,0x20003e88L,0x200035c0L};
    File out=new File("/home/rafal/xeltek/analysis/basefw_refs.txt");
    PrintWriter w=new PrintWriter(out);
    AddressSpace sp=currentProgram.getAddressFactory().getDefaultAddressSpace();
    DecompInterface dec=new DecompInterface(); dec.openProgram(currentProgram);
    FunctionManager fm=currentProgram.getFunctionManager();
    ReferenceManager rm=currentProgram.getReferenceManager();
    java.util.Set<Function> funcs=new java.util.LinkedHashSet<>();
    for(long t:targets){
      Address a=sp.getAddress(t);
      ReferenceIterator it=rm.getReferencesTo(a);
      while(it.hasNext()){
        Reference r=it.next();
        Function f=fm.getFunctionContaining(r.getFromAddress());
        if(f!=null) funcs.add(f);
      }
    }
    w.println("// funcs: "+funcs.size());
    for(Function f:funcs){
      w.println("// ===== "+f.getName()+" @ "+f.getEntryPoint());
      DecompileResults r=dec.decompileFunction(f,90,monitor);
      if(r.decompileCompleted()) w.println(r.getDecompiledFunction().getC()); else w.println("// fail");
    }
    w.close(); println("wrote "+funcs.size());
  }
}

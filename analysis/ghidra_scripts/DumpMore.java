// @category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import java.io.*;
public class DumpMore extends GhidraScript {
  public void run() throws Exception {
    long[] addrs={0x20002fc0L,0x200031a8L,0x20003274L,0x20003060L,0x200030e8L,0x20004df8L,0x20004ca0L};
    File out=new File("/home/rafal/xeltek/analysis/basefw_more.txt");
    PrintWriter w=new PrintWriter(out);
    AddressSpace sp=currentProgram.getAddressFactory().getDefaultAddressSpace();
    DecompInterface dec=new DecompInterface(); dec.openProgram(currentProgram);
    FunctionManager fm=currentProgram.getFunctionManager();
    for(long a:addrs){
      Function f=fm.getFunctionContaining(sp.getAddress(a));
      w.println("// ===== "+Long.toHexString(a)+" -> "+(f==null?"NULL":f.getName()+" @"+f.getEntryPoint()));
      if(f!=null){ DecompileResults r=dec.decompileFunction(f,120,monitor); if(r.decompileCompleted()) w.println(r.getDecompiledFunction().getC()); else w.println("// fail"); }
    }
    w.close(); println("wrote");
  }
}

// @category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import java.io.*;
public class DumpFuncs extends GhidraScript {
  public void run() throws Exception {
    long[] addrs={0x20004be4L,0x20004a20L,0x20004be0L,0x20004f0cL,0x20003694L,0x2000496cL};
    File out=new File("/home/rafal/xeltek/analysis/basefw_handlers2.txt");
    PrintWriter w=new PrintWriter(out);
    AddressSpace sp=currentProgram.getAddressFactory().getDefaultAddressSpace();
    FunctionManager fm=currentProgram.getFunctionManager();
    DecompInterface dec=new DecompInterface(); dec.openProgram(currentProgram);
    for(long a:addrs){
      Function f=fm.getFunctionContaining(sp.getAddress(a));
      w.println("// ===== "+Long.toHexString(a)+" -> "+(f==null?"NULL":f.getName()+" @"+f.getEntryPoint()));
      if(f!=null){ DecompileResults r=dec.decompileFunction(f,120,monitor); if(r.decompileCompleted()) w.println(r.getDecompiledFunction().getC()); else w.println("// fail"); }
    }
    w.close(); println("wrote");
  }
}

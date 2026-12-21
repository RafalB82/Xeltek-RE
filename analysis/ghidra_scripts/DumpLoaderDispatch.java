// @category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import java.io.*;
public class DumpLoaderDispatch2 extends GhidraScript {
  public void run() throws Exception {
    long[] addrs={0x202035f8L,0x202037bcL};
    File out=new File("/home/rafal/xeltek/analysis/loader_sendrecv.txt");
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

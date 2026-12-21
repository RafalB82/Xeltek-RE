// @category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import java.io.*;
public class DumpUsbFuncs extends GhidraScript {
  public void run() throws Exception {
    long[] addrs={0x20001160L,0x20001194L,0x2000121cL,0x20001250L,0x200012d0L,0x200014b4L,0x200014dcL,0x20001640L,0x200017b4L,0x20003450L,0x200034d4L,0x20000648L,0x200004ccL,0x200004dcL};
    File out=new File("/home/rafal/xeltek/analysis/basefw_usb_decomp.txt");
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

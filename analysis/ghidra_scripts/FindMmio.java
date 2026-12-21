// @category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.scalar.Scalar;
import java.io.*;
public class FindMmio extends GhidraScript {
  public void run() throws Exception {
    File out=new File("/home/rafal/xeltek/analysis/basefw_mmio.txt");
    PrintWriter w=new PrintWriter(out);
    AddressSpace sp=currentProgram.getAddressFactory().getDefaultAddressSpace();
    FunctionManager fm=currentProgram.getFunctionManager();
    InstructionIterator it=currentProgram.getListing().getInstructions(true);
    while(it.hasNext()){
      Instruction ins=it.next();
      boolean hit=false;
      for(int i=0;i<ins.getNumOperands();i++){
        for(Object o: ins.getOpObjects(i)){
          if(o instanceof Scalar){
            long v=((Scalar)o).getUnsignedValue();
            if((v>=0x10000000L && v<0x10100000L) || (v>=0x30000000L && v<0x30100000L) || (v>=0xfffff000L && v<0xffffffffL)) hit=true;
          }
        }
      }
      if(hit){
        Function f=fm.getFunctionContaining(ins.getAddress());
        w.println((f==null?"?":f.getEntryPoint().toString())+" "+ins.getAddress()+" "+ins.toString());
      }
    }
    w.close(); println("done");
  }
}

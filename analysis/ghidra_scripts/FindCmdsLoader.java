// @category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.lang.OperandType;
import ghidra.program.model.scalar.Scalar;
import java.io.*;
public class FindCmdsLoader extends GhidraScript {
  public void run() throws Exception {
    File out=new File("/home/rafal/xeltek/analysis/loader_cmds.txt");
    PrintWriter w=new PrintWriter(out);
    long[] vals={0xd,0xe,0xf,2,5,6,7,0xa};
    FunctionManager fm=currentProgram.getFunctionManager();
    InstructionIterator it=currentProgram.getListing().getInstructions(true);
    while(it.hasNext()){
      Instruction ins=it.next();
      String mn=ins.getMnemonicString();
      if(!mn.startsWith("cmp")) continue;
      for(int i=0;i<ins.getNumOperands();i++){
        Scalar sc=ins.getScalar(i);
        if(sc!=null){
          long v=sc.getUnsignedValue();
          Function f=fm.getFunctionContaining(ins.getAddress());
          for(long t:vals) if(v==t){
            w.println(ins.getAddress()+" "+mn+" "+ins.toString()+" in "+(f==null?"?":f.getName()+"@"+f.getEntryPoint()));
          }
        }
      }
    }
    w.close(); println("done");
  }
}

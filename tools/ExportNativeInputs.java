// Export analyzed instruction listings for recomp-kit without decompiling C.
// @category AshesPort
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import java.io.PrintWriter;
import java.nio.file.*;

public class ExportNativeInputs extends GhidraScript {
    public void run() throws Exception {
        Path out = Path.of(getScriptArgs()[0], currentProgram.getName());
        Files.createDirectories(out.resolve("functions"));
        int count = 0;
        try (PrintWriter index = new PrintWriter(Files.newBufferedWriter(out.resolve("functions.tsv")))) {
            index.println("address\tname\tbytes\tstatus\tmessage");
            FunctionIterator functions = currentProgram.getFunctionManager().getFunctions(true);
            while (functions.hasNext()) {
                monitor.checkCancelled();
                Function f = functions.next();
                String address = f.getEntryPoint().toString();
                try (PrintWriter asm = new PrintWriter(Files.newBufferedWriter(out.resolve("functions/" + address + ".asm")))) {
                    InstructionIterator instructions = currentProgram.getListing().getInstructions(f.getBody(), true);
                    while (instructions.hasNext()) {
                        Instruction ins = instructions.next();
                        asm.printf("%s  %s%n", ins.getAddress(), ins.toString());
                    }
                }
                index.printf("%s\t%s\t%d\tassembly\t%n", address, f.getName(), f.getBody().getNumAddresses());
                if (++count % 250 == 0) {
                    index.flush();
                    println("Exported " + count + " function listings");
                }
            }
        }
        Files.writeString(out.resolve("summary.txt"), "discovered=" + count + "\nformat=assembly\n");
        println("Native listing export complete: " + count);
    }
}

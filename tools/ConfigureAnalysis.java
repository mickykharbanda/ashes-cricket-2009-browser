// Configure code discovery before the unattended analysis pass.
// @category AshesPort
import ghidra.app.script.GhidraScript;
import ghidra.framework.options.Options;
import ghidra.program.model.listing.Program;

public class ConfigureAnalysis extends GhidraScript {
    public void run() throws Exception {
        Options options = currentProgram.getOptions(Program.ANALYSIS_PROPERTIES);
        // Earlier runs stopped inside malformed MSVC RTTI metadata. Keep code,
        // references and function analysis enabled; omit only RTTI inference.
        for (String name : options.getOptionNames()) {
            if (name.toLowerCase().contains("rtti") && options.getType(name).toString().equals("BOOLEAN_TYPE")) {
                options.setBoolean(name, false);
                println("Disabled optional metadata analyzer: " + name);
            }
        }
        println("Analysis input: " + currentProgram.getName());
        println("Image base: " + currentProgram.getImageBase());
    }
}

#!/usr/bin/env python3
"""Import a checkpointed Ghidra project, analyze it and export kit listings."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kit/tools"))
from game_config import load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ghidra-home", type=Path, default=Path("/Users/micky/ghidra-dl/ghidra_12.2_PUBLIC"))
    parser.add_argument("--java-home", type=Path, default=Path("/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home"))
    parser.add_argument("--max-memory", default="6G")
    parser.add_argument("--max-cpu", type=int, default=2)
    args = parser.parse_args()
    cfg = load(ROOT)
    exe = cfg["developer_exe_path"]
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    if digest != cfg["game"]["sha256"]:
        sys.exit("Executable identity changed; refusing to analyze a different image")
    launcher = args.ghidra_home / "support/analyzeHeadless"
    if not launcher.is_file():
        sys.exit("Ghidra launcher missing: " + str(launcher))
    env = dict(os.environ, JAVA_HOME=str(args.java_home), GHIDRA_HEADLESS_MAXMEM=args.max_memory)
    env["PATH"] = str(args.java_home / "bin") + os.pathsep + env.get("PATH", "")
    project = ROOT / "analysis/native-map"
    project.mkdir(parents=True, exist_ok=True)
    output = ROOT / "analysis/decompiled"
    output.mkdir(parents=True, exist_ok=True)
    common = [str(launcher), str(project), "AshesNative", "-max-cpu", str(args.max_cpu),
              "-scriptPath", str(ROOT / "tools") + ";" + str(ROOT / "kit/tools")]
    if not (project / "AshesNative.gpr").exists():
        # Save the import before the long pass, so an interrupted analyzer does
        # not discard the image or require touching earlier project attempts.
        subprocess.run(common + ["-import", str(exe), "-noanalysis", "-postScript", "ConfigureAnalysis.java"],
                       cwd=ROOT, env=env, check=True)
    subprocess.run(common + ["-process", exe.name, "-analysisTimeoutPerFile", "10800",
                             "-postScript", "ExportProgram.java", str(output)],
                   cwd=ROOT, env=env, check=True)
    index = output / exe.name / "functions.tsv"
    if not index.is_file() or len(index.read_text().splitlines()) < 2:
        sys.exit("No function listings were exported; inspect build/native-analysis.log")
    (output / "inputs.json").write_text(json.dumps({
        "executable_sha256": digest,
        "ghidra_home": str(args.ghidra_home),
        "analysis": "code/reference analyzers; optional RTTI metadata disabled",
        "complete_export": True,
    }, indent=2) + "\n")
    print("Translation inputs ready:", index, flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Bounded boot of the original translated game, with isolated diagnostic files.

A successful process exit or captured frame does not establish menu navigation,
match completion, audio correctness or playable FPS. Inspect the retained frames.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kit/tools"))
from game_config import load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--frame-every", type=int, default=30, help="Retain every Nth presented frame")
    parser.add_argument("--trace", action="store_true", help="Log every import call")
    parser.add_argument("--fault-dump", action="store_true", help="Retain bounded guest stack/object bytes on a null call")
    parser.add_argument("--watch", help="Trace guest writes at HEX_ADDRESS[:HEX_LENGTH]")
    parser.add_argument("--trace-calls", help="Trace comma-separated exact generated function names")
    parser.add_argument("--timing", action="store_true", help="Retain host cadence data for the isolated run")
    parser.add_argument("--control", action="store_true", help="Accept live input batches after the startup script ends")
    parser.add_argument("--gpu", action="store_true", help="Use the offscreen GPU smoke host")
    parser.add_argument("--script", type=Path, help="Use a smoke input script with --gpu")
    parser.add_argument("--files", action="store_true", help="Trace file operations without tracing every API call")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 3600:
        parser.error("--seconds must be between 1 and 3600")
    if not 1 <= args.frame_every <= 300:
        parser.error("--frame-every must be between 1 and 300")
    if args.script and (not args.gpu or not args.script.is_file()):
        parser.error("--script requires --gpu and an existing script file")
    if args.control and (not args.gpu or not args.script):
        parser.error("--control requires --gpu and a startup --script without quit")
    if args.watch and not re.fullmatch(r"[0-9a-fA-F]{1,8}(?::[0-9a-fA-F]{1,8})?", args.watch):
        parser.error("--watch must be HEX_ADDRESS[:HEX_LENGTH]")
    cfg = load(ROOT)
    digest = hashlib.sha256(cfg["developer_exe_path"].read_bytes()).hexdigest()
    if digest != cfg["game"]["sha256"]:
        parser.error("The executable does not match the pinned game hash")
    binary = ROOT / ("build/recomp/pop_smoke" if args.gpu else "build/recomp/pop_headless")
    if not binary.is_file():
        parser.error("Build the real headless target first with tools/build.py")
    spec = importlib.util.spec_from_file_location("mode_probe", ROOT / "kit/tools/recomp/mode_probe.py")
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    output = ROOT / "build/native-boot"
    output.mkdir(parents=True, exist_ok=True)
    case = Path(tempfile.mkdtemp(prefix="boot-", dir=output))
    env = probe.without_switches(os.environ)
    env.update(RECOMP_PROFILE_DIR=str(case / "profile"),
               RECOMP_REGISTRY=str(case / "registry.json"),
               RECOMP_FRAMES=str(case / "frames"), RECOMP_FRAME_EVERY=str(args.frame_every),
               RECOMP_MAX_FRAMES="300", RECOMP_MAX_SECONDS=str(args.seconds),
               RECOMP_IMPORT_STATS="1", RECOMP_LOG="2" if args.trace else "1")
    if args.files:
        env["RECOMP_TRACE_FILES"] = "1"
    if args.fault_dump:
        env["RECOMP_FAULT_DUMP"] = "1"
    if args.watch:
        env["RECOMP_WATCH"] = args.watch
    if args.trace_calls:
        env["RECOMP_TRACE_CALLS"] = args.trace_calls
    if args.timing:
        env["RECOMP_HOST_TIMING_TRACE"] = str(case / "cadence.csv")
    if args.control:
        env["RECOMP_SMOKE_CONTROL"] = str(case / "commands.script")
    if args.gpu:
        script = case / "boot.script"
        # Retain GPU readbacks before a later startup crash, not only at exit.
        # RECOMP_FRAMES captures CPU presents; Direct3D uses dump's readback.
        steps = []
        elapsed = 0
        while elapsed < args.seconds:
            interval = min(5, args.seconds - elapsed)
            elapsed += interval
            steps += [f"wait {interval * 1000}", f"dump boot_{elapsed:03d}"]
        steps += ["expect presents>1", "expect present_nonblack>0.01", "quit"]
        script.write_text(args.script.read_text() if args.script else "\n".join(steps) + "\n")
        env.update(RECOMP_SCRIPT=str(script), RECOMP_SMOKE_SECONDS=str(args.seconds + 10),
                   RECOMP_SMOKE_DRAWABLE="1280x720", RECOMP_HOST_DUMP_DIR=str(case / "frames"))
    print("Boot diagnostics:", case, flush=True)
    start = time.monotonic()
    timed_out = False
    with (case / "boot.log").open("w") as log:
        try:
            result = subprocess.run([str(binary)], cwd=ROOT, env=env, stdout=log,
                                    stderr=subprocess.STDOUT, timeout=args.seconds + 50)
            code = result.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            code = 124
    log_text = (case / "boot.log").read_text(errors="replace")
    unknown_targets = sorted(set(
        re.findall(r"call to unknown target ([0-9a-f]{8})", log_text) +
        re.findall(r"no block entry for indirect jump to 0x([0-9a-f]{8})", log_text)))
    unmodelled = sorted(set(re.findall(r"unmodelled SSE instruction at ([0-9a-f]{8})", log_text)))
    missing_imports = sorted(set(re.findall(r"unimplemented import ([^:\n]+)", log_text)))
    heap_refusals = len(re.findall(r"heap_alloc: refusing", log_text))
    report = dict(exe_sha256=digest, returncode=code, timed_out=timed_out,
                  wall_seconds=round(time.monotonic() - start, 3),
                  captured_files=len(list((case / "frames").glob("*"))),
                  unknown_targets=unknown_targets, unmodelled_instructions=unmodelled,
                  missing_imports=missing_imports,
                  heap_refusals=heap_refusals,
                  log=str(case / "boot.log"),
                  caveat="Diagnostic boot only; gameplay and FPS are unverified")
    (case / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if code == 0 and not timed_out and not unknown_targets and not unmodelled and not heap_refusals else 1


if __name__ == "__main__":
    sys.exit(main())

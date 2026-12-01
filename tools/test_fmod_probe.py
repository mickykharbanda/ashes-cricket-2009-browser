#!/usr/bin/env python3
"""Run the authored FMOD integration fixture, checking its explicit result."""
from pathlib import Path
import argparse
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graphics', action='store_true')
    args = parser.parse_args()
    directory = ROOT / ('probes/fmod-graphics' if args.graphics else 'probes/fmod')
    executable = directory / "build/recomp/pop_headless"
    if not executable.is_file():
        sys.exit("Build the probe first; see NATIVE-PORT.md")
    log = ROOT / ('build/graphics-probe-run.log' if args.graphics else 'build/fmod-probe-run.log')
    env = dict(os.environ, RECOMP_MAX_SECONDS="30", RECOMP_FRAME_EVERY="0",
               RECOMP_IMPORT_STATS="1", RECOMP_LOG="2")
    try:
        result = subprocess.run([str(executable)], cwd=directory, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=45)
    except subprocess.TimeoutExpired as error:
        log.write_bytes(error.stdout or b"")
        sys.exit("FMOD probe timed out; inspect " + str(log))
    log.write_bytes(result.stdout)
    output = result.stdout.decode(errors="replace")
    # The headless graphics host returns 1 when there are no presented frames.
    # This nonvisual fixture must instead prove its own calls and guest exit.
    passed = (result.returncode == 1
              and "FMOD native create/version/release OK" in output
              and re.search(r"guest exit code:\s+0\b", output)
              and "FMOD native probe FAILED" not in output)
    if args.graphics:
        passed = passed and 'D3DX DDS info OK' in output
        passed = passed and 'static DLL startup initialized 8 images' in output
    else:
        attaches = re.findall(r'fmodex\.dll: DLL entry [0-9a-f]+ reason 1 returned 00000001', output)
        detaches = re.findall(r'fmodex\.dll: DLL entry [0-9a-f]+ reason 0 returned 00000001', output)
        passed = passed and len(attaches) == 2 and len(detaches) == 1
    print("PASS" if passed else "FAIL", "FMOD library execution:", log)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

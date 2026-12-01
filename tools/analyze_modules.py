#!/usr/bin/env python3
"""Analyze staged DLL copies sequentially with a separate bounded Ghidra heap."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('modules', nargs='*', help='DLL filenames; default all prepared modules')
    args = parser.parse_args()
    modules = json.loads((ROOT / 'build/import-audit/modules.json').read_text())
    env = dict(os.environ, JAVA_HOME='/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home',
               GHIDRA_HEADLESS_MAXMEM='2G')
    launcher = '/Users/micky/ghidra-dl/ghidra_12.2_PUBLIC/support/analyzeHeadless'
    for module in modules:
        if args.modules and module['name'] not in args.modules:
            continue
        image = ROOT / module['path']
        if hashlib.sha256(image.read_bytes()).hexdigest() != module['sha256']:
            raise SystemExit('Prepared DLL hash changed: ' + str(image))
        output = ROOT / 'analysis/modules'
        output.mkdir(parents=True, exist_ok=True)
        index = output / module['name'] / 'functions.tsv'
        summary = output / module['name'] / 'summary.txt'
        provenance = output / module['name'] / 'input.json'
        if (index.is_file() and summary.is_file() and provenance.is_file()
                and json.loads(provenance.read_text()).get('sha256') == module['sha256']):
            print('Already exported:', module['name'], flush=True)
            continue
        project = ROOT / 'analysis/module-projects' / (module['name'] + '-' + module['sha256'][:12])
        project.mkdir(parents=True, exist_ok=True)
        common = [launcher, str(project), 'Module', '-max-cpu', '1', '-scriptPath', str(ROOT / 'tools')]
        if not (project / 'Module.gpr').is_file():
            subprocess.run(common + ['-import', str(image), '-noanalysis', '-postScript', 'ConfigureAnalysis.java'],
                           env=env, cwd=ROOT, check=True)
        subprocess.run(common + ['-process', module['name'], '-analysisTimeoutPerFile', '3600',
                                 '-postScript', 'ExportNativeInputs.java', str(output)],
                       env=env, cwd=ROOT, check=True)
        if not index.is_file() or not summary.is_file():
            raise SystemExit('Incomplete module export: ' + module['name'])
        provenance.write_text(json.dumps(module, indent=2) + '\n')
        print('Module ready:', module['name'], flush=True)


if __name__ == '__main__':
    main()

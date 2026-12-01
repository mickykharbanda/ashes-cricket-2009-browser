#!/usr/bin/env python3
"""Index static imported-call sites in the completed Ghidra function map."""
from collections import Counter
import csv
import json
from pathlib import Path
import re
import tomllib

import pefile

ROOT = Path(__file__).resolve().parents[1]


def main():
    config = tomllib.loads((ROOT / "game.toml").read_text())
    image = pefile.PE(str(ROOT / config['game']['developer_exe']))
    imports = {}
    for descriptor in image.DIRECTORY_ENTRY_IMPORT:
        for item in descriptor.imports:
            imports[item.address] = (descriptor.dll.decode(),
                                     item.name.decode() if item.name else f"ordinal {item.ordinal}")
    listing = ROOT / 'analysis/decompiled/Cricket2009.exe'
    functions = list(csv.DictReader((listing / "functions.tsv").open(), delimiter="\t"))
    references = []
    pattern = re.compile(r"^([0-9a-fA-F]+)\s+(CALL|JMP) dword ptr \[0x([0-9a-fA-F]+)\]$")
    for function in functions:
        for line in (listing / "functions" / (function['address'] + ".asm")).read_text().splitlines():
            match = pattern.match(line)
            if not match:
                continue
            instruction, kind, pointer = match.groups()
            symbol = imports.get(int(pointer, 16))
            if symbol:
                references.append(dict(function=function['address'], name=function['name'],
                                       instruction=instruction, kind=kind, dll=symbol[0],
                                       import_name=symbol[1], iat=pointer))
    dlls = Counter(reference['dll'].lower() for reference in references)
    output = ROOT / "build/code-map"
    output.mkdir(parents=True, exist_ok=True)
    (output / "import-call-sites.json").write_text(json.dumps(references, indent=2) + "\n")
    text = ["# Ashes 2009 static code map", "",
            f"Ghidra exported {len(functions):,} functions. This index finds {len(references):,} direct imported-call sites.",
            "Static counts are navigation aids, not execution counts or a performance profile.",
            "COM virtual calls, register-indirect calls and dynamically resolved functions are not attributed here.",
            "", "| Imported library | Static call sites |", "| --- | ---: |"]
    text += [f"| {dll} | {count} |" for dll, count in dlls.most_common()]
    text += ["", "## Sound-library entry points", "",
             "| Function | Instruction | Imported symbol |", "| --- | --- | --- |"]
    text += [f"| {r['function']} | {r['instruction']} | {r['dll']}!{r['import_name']} |"
             for r in references if r['dll'].lower().startswith('fmod')]
    text += ["", "The complete imported-call index is in `import-call-sites.json`.",
             "String cross-references are in `analysis/decompiled/Cricket2009.exe/strings.tsv`.",
             "Assembly and analysis pseudocode are in that directory's `functions/`."]
    (output / "CODE-MAP.md").write_text("\n".join(text) + "\n")
    print(f"Indexed {len(functions):,} functions and {len(references):,} imported-call sites: {output}")


if __name__ == "__main__":
    main()

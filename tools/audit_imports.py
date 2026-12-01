#!/usr/bin/env python3
"""Inventory the pinned executable's import ABI without executing game code.

Literal matches in the kit are navigation hints, not proof that an API works.
Native boot and contract tests must establish actual runtime compatibility.
"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import pefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kit/tools"))
from game_config import load


def main():
    cfg = load(ROOT)
    executable = cfg["developer_exe_path"]
    digest = hashlib.sha256(executable.read_bytes()).hexdigest()
    if digest != cfg["game"]["sha256"]:
        sys.exit("Executable hash does not match game.toml")
    image = pefile.PE(str(executable))
    rows = {}
    for descriptor in image.DIRECTORY_ENTRY_IMPORT:
        dll = descriptor.dll.decode("ascii").lower()
        for entry in descriptor.imports:
            symbol = entry.name.decode("ascii") if entry.name else "ord%d" % entry.ordinal
            row = rows.setdefault((dll, symbol), {
                "dll": dll, "symbol": symbol, "iat_addresses": [], "literal_matches": [],
            })
            row["iat_addresses"].append("0x%08x" % entry.address)

    # Macros/aliases and dynamic registrations may not appear in this scan.
    # Preserve that distinction instead of labelling a string match implemented.
    for directory in (ROOT / "kit/runtime", ROOT / "kit/dx"):
        for source in directory.glob("*.cpp"):
            text = source.read_text()
            for (dll, symbol), row in rows.items():
                if '"' + dll + '"' in text.lower() and '"' + symbol + '"' in text:
                    row["literal_matches"].append(str(source.relative_to(ROOT)))

    undecorator = Path("/opt/homebrew/opt/llvm/bin/llvm-undname")
    mangled = sorted({symbol for _, symbol in rows if symbol.startswith("?")})
    signatures = {}
    if undecorator.is_file() and mangled:
        result = subprocess.run([str(undecorator)], input="\n".join(mangled) + "\n",
                                text=True, capture_output=True, check=True)
        for block in result.stdout.strip().split("\n\n"):
            lines = block.splitlines()
            if len(lines) >= 2 and lines[0] in mangled:
                signatures[lines[0]] = lines[1]
    for (_, symbol), row in rows.items():
        if symbol in signatures:
            row["signature"] = signatures[symbol]

    by_dll = defaultdict(list)
    for row in sorted(rows.values(), key=lambda row: (row["dll"], row["symbol"])):
        by_dll[row["dll"]].append(row)
    out = ROOT / "build/import-audit"
    out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "sha256": digest,
        "descriptor_count": len(image.DIRECTORY_ENTRY_IMPORT),
        "iat_slots": sum(len(row["iat_addresses"]) for row in rows.values()),
        "unique_imports": len(rows),
        "counts": dict(sorted(Counter(row["dll"] for row in rows.values()).items())),
        "imports": [row for group in by_dll.values() for row in group],
        "caveat": "Literal source matches are unverified hints; dynamic imports are not enumerated.",
    }
    (out / "imports.json").write_text(json.dumps(manifest, indent=2) + "\n")
    lines = ["# Ashes native-port import inventory", "",
             "Pinned executable SHA-256: `" + digest + "`.", "",
             "%d unique DLL imports in %d IAT slots (%d descriptors). Repeated descriptors are deduplicated below." %
             (len(rows), manifest["iat_slots"], manifest["descriptor_count"]), "",
             "This is a static inventory. Source-name matches are navigation hints, not verified implementation coverage. GetProcAddress calls can add further APIs at runtime.", "",
             "| DLL | Unique imports | Literal names found in kit sources |", "|---|---:|---:|"]
    for dll, group in by_dll.items():
        lines.append("| %s | %d | %d |" % (dll, len(group), sum(bool(r["literal_matches"]) for r in group)))
    lines.extend(["", "## ABI finding", "",
                  "FMOD event member exports are `__stdcall` methods. Disassembly of Event::start and Event::getState reads the object from `[ESP+4]`; do not implement these as ordinary ECX-based thiscall shims. Preserve the hidden stack argument and callee cleanup. The full signatures below are decoded by LLVM from the installed DLL import names."])
    for dll, group in by_dll.items():
        lines.extend(["", "## " + dll, ""])
        for row in group:
            lines.append("- `" + row["symbol"] + "`")
            if row.get("signature"):
                lines.append("  - ABI: `" + row["signature"] + "`")
            if row["literal_matches"]:
                lines.append("  - Source hints: " + ", ".join('`' + p + '`' for p in row["literal_matches"]))
    (out / "IMPORTS.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({key: manifest[key] for key in ("unique_imports", "iat_slots", "counts")}, indent=2))


if __name__ == "__main__":
    main()

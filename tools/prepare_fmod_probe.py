#!/usr/bin/env python3
"""Create an authored PE fixture that calls the actual translated FMOD DLL.

This is a library integration test, not game code or a gameplay benchmark.
No cross compiler is required: the small fixture is assembled below and its
exact instruction bytes are disassembled with Capstone for the translator.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import struct
import tomllib

from capstone import Cs, CS_ARCH_X86, CS_MODE_32
import pefile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "probes/fmod"
BASE = 0x400000
# The exact imports used by the game. These C++ methods are __stdcall with
# their object as the first stack argument, not an ECX thiscall parameter.
FMOD_SYMBOLS = ["FMOD_System_Create",
                "?getVersion@System@FMOD@@QAG?AW4FMOD_RESULT@@PAI@Z",
                "?release@System@FMOD@@QAG?AW4FMOD_RESULT@@XZ"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graphics', action='store_true', help='Also exercise the translated DirectX image helper')
    args = parser.parse_args()
    out = ROOT / ('probes/fmod-graphics' if args.graphics else 'probes/fmod')
    original = out / "original"
    listing = out / "analysis/probe.exe"
    original.mkdir(parents=True, exist_ok=True)
    (listing / "functions").mkdir(parents=True, exist_ok=True)
    payload = bytearray(0x4000)

    def put(rva, data):
        payload[rva - 0x1000:rva - 0x1000 + len(data)] = data

    def dword(value):
        return struct.pack("<I", value)

    string_rva = 0x2000

    def string(value):
        nonlocal string_rva
        result = string_rva
        data = value.encode("ascii") + b"\0"
        put(result, data)
        string_rva += len(data)
        return BASE + result

    crt = string("msvcrt.dll")
    fmod = string("fmodex.dll")
    names = [string(x) for x in FMOD_SYMBOLS]
    ok = "FMOD native create/version/release OK\r\n"
    if args.graphics:
        ok += "D3DX DDS info OK\r\n"
    fail = "FMOD native probe FAILED\r\n"
    ok_ptr, fail_ptr = string(ok), string(fail)
    dll_name = string("KERNEL32.dll") - BASE
    if args.graphics:
        ucrt, d3dx = string('ucrtbase.dll'), string('d3dx9_30.dll')
        image_info_name = string('D3DXGetImageInfoFromFileInMemory')
        dds = bytearray(136)
        dds[:4] = b'DDS '
        struct.pack_into('<7I', dds, 4, 124, 0x81007, 4, 4, 8, 0, 1)
        struct.pack_into('<3I', dds, 76, 32, 4, 0x31545844)  # DXT1
        struct.pack_into('<I', dds, 108, 0x1000)  # DDSCAPS_TEXTURE
        put(0x3500, dds)
    functions = ["LoadLibraryA", "GetProcAddress", "GetStdHandle", "WriteFile", "ExitProcess", "FreeLibrary"]
    lookup, iat = 0x3100, 0x3140
    for i, name in enumerate(functions):
        hint_name = string_rva
        put(hint_name, b"\0\0" + name.encode() + b"\0")
        string_rva += len(name) + 3
        put(lookup + i * 4, dword(hint_name))
        put(iat + i * 4, dword(hint_name))
    put(0x3000, struct.pack("<5I", lookup, 0, 0, dll_name, iat))
    if args.graphics:
        # Static code + data imports verify process-start dependency attach.
        # The basic fixture keeps dynamic loading so it can truly unload/reload.
        get_version_name = string_rva
        put(get_version_name, b"\0\0" + FMOD_SYMBOLS[1].encode() + b"\0")
        put(0x3180, dword(get_version_name))
        put(0x31a0, dword(get_version_name))
        put(0x3014, struct.pack("<5I", 0x3180, 0, 0, fmod - BASE, 0x31a0))
        command_line_name = get_version_name + len(FMOD_SYMBOLS[1]) + 3
        put(command_line_name, b'\0\0_acmdln\0')
        put(0x31c0, dword(command_line_name))
        put(0x31e0, dword(command_line_name))
        put(0x3028, struct.pack('<5I', 0x31c0, 0, 0, crt - BASE, 0x31e0))
        string_rva = command_line_name + len('_acmdln') + 3
        # Mirror the game's other pinned static DLL dependencies, without
        # calling their APIs: each real DllMain must initialize successfully.
        game_image = pefile.PE(str(ROOT / 'original/native-game/Cricket2009.exe'))
        for index, dll in enumerate(['msvcr80.dll', 'msvcp80.dll', 'fmod_event.dll',
                                     'fmod_event_net.dll', 'd3dx9_30.dll']):
            descriptor = next(d for d in game_image.DIRECTORY_ENTRY_IMPORT if d.dll.decode().lower() == dll)
            symbol = next(i.name.decode() for i in descriptor.imports if i.name)
            dll_rva = string(dll) - BASE
            hint = string_rva
            put(hint, b'\0\0' + symbol.encode() + b'\0')
            string_rva += len(symbol) + 3
            look, slot = 0x3200 + index * 0x20, 0x3210 + index * 0x20
            put(look, dword(hint))
            put(slot, dword(hint))
            put(0x303c + index * 20, struct.pack('<5I', look, 0, 0, dll_rva, slot))
        assert string_rva < 0x2800, 'Fixture strings overlap output variables'
    code, patches, labels = bytearray(), [], {}
    module, system, version, written = [BASE + x for x in [0x2800, 0x2804, 0x2808, 0x280c]]
    procs = [BASE + 0x2820 + i * 4 for i in range(3)]

    def emit(data):
        code.extend(data)

    def push(value):
        emit(b"\x68" + dword(value))

    def call(slot):
        emit(b"\xff\x15" + dword(slot))

    def kernel(name):
        call(BASE + iat + functions.index(name) * 4)

    def store(address):
        emit(b"\xa3" + dword(address))

    def require_eax(nonzero):
        emit(b"\x85\xc0" + (b"\x0f\x84" if nonzero else b"\x0f\x85"))
        patches.append((len(code), "fail"))
        emit(b"\0" * 4)

    if args.graphics:
        emit(b'\xa1' + dword(BASE + 0x31e0) + b'\x8b\x00')
        require_eax(True)  # CRT DllMain must initialize _acmdln before EXE code.
    for name in [crt, fmod]:
        push(name)
        kernel("LoadLibraryA")
        require_eax(True)
    store(module)
    for name, slot in zip(names, procs):
        push(name)
        emit(b"\xff\x35" + dword(module))
        kernel("GetProcAddress")
        require_eax(True)
        store(slot)
    def exercise():
        push(system)
        call(procs[0])
        require_eax(False)
        emit(b"\xa1" + dword(system))
        require_eax(True)
        push(version)
        emit(b"\xff\x35" + dword(system))
        call(BASE + 0x31a0 if args.graphics else procs[1])
        require_eax(False)
        emit(b"\xa1" + dword(version) + b"\x3d" + dword(0x00042211))
        emit(b"\x0f\x85")
        patches.append((len(code), "fail"))
        emit(b"\0" * 4)
        emit(b"\xff\x35" + dword(system))
        call(procs[2])
        require_eax(False)

    exercise()
    emit(b"\xff\x35" + dword(module))
    kernel("FreeLibrary")
    require_eax(True)
    push(fmod)
    kernel("LoadLibraryA")
    require_eax(True)
    store(module)
    exercise()  # Dynamic fixture reloads; static fixture retains its startup ref.
    if args.graphics:
        for name in [ucrt, d3dx]:
            push(name)
            kernel('LoadLibraryA')
            require_eax(True)
        store(module)
        push(image_info_name)
        emit(b'\xff\x35' + dword(module))
        kernel('GetProcAddress')
        require_eax(True)
        store(BASE + 0x2870)
        push(BASE + 0x2880)
        push(len(dds))
        push(BASE + 0x3500)
        call(BASE + 0x2870)
        require_eax(False)
        # D3DXIMAGE_INFO: width, height, depth, mips, format, type, file format.
        # Microsoft D3dx9tex.h: DDS=4; D3D9 texture resource type=3.
        for index, expected in enumerate([4, 4, 1, 1, 0x31545844, 3, 4]):
            emit(b'\xa1' + dword(BASE + 0x2880 + index * 4) + b'\x3d' + dword(expected))
            emit(b'\x0f\x85')
            patches.append((len(code), 'fail'))
            emit(b'\0' * 4)

    def report(message, count, status):
        push(0xfffffff5)  # STD_OUTPUT_HANDLE
        kernel("GetStdHandle")
        push(0)
        push(written)
        push(count)
        push(message)
        emit(b"\x50")
        kernel("WriteFile")
        push(status)
        kernel("ExitProcess")
        emit(b"\x0f\x0b")

    report(ok_ptr, len(ok), 0)
    labels["fail"] = len(code)
    report(fail_ptr, len(fail), 5)
    for offset, label in patches:
        struct.pack_into("<i", code, offset, labels[label] - offset - 4)
    put(0x1000, code)

    header = bytearray(0x200)
    struct.pack_into("<H", header, 0, 0x5a4d)
    struct.pack_into("<I", header, 0x3c, 0x80)
    header[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", header, 0x84, 0x14c, 1, 0, 0, 0, 224, 0x103)
    opt = 0x98
    struct.pack_into("<H", header, opt, 0x10b)
    for offset, value in {4:len(payload), 16:0x1000, 20:0x1000, 24:0x2000, 28:BASE,
                          32:0x1000, 36:0x200, 56:0x5000, 60:0x200,
                          72:0x100000, 76:0x1000, 80:0x100000, 84:0x1000, 92:16,
                          104:0x3000, 108:180 if args.graphics else 40}.items():
        struct.pack_into("<I", header, opt + offset, value)
    struct.pack_into("<HH", header, opt + 40, 6, 1)
    struct.pack_into("<HH", header, opt + 48, 6, 1)
    struct.pack_into("<H", header, opt + 68, 3)
    section = opt + 224
    header[section:section + 8] = b".probe\0\0"
    struct.pack_into("<IIIIIIHHI", header, section + 8, len(payload), 0x1000,
                     len(payload), 0x200, 0, 0, 0, 0, 0xe0000060)
    image = bytes(header + payload)
    (original / "probe.exe").write_bytes(image)
    disassembler = Cs(CS_ARCH_X86, CS_MODE_32)
    instructions = list(disassembler.disasm(bytes(code), BASE + 0x1000))
    assert sum(i.size for i in instructions) == len(code)
    assembly = "".join(f"{i.address:08x}  {i.mnemonic.upper()} {i.op_str.upper().replace('0X', '0x').replace('DWORD PTR', 'dword ptr')}\n" for i in instructions)
    (listing / "functions/00401000.asm").write_text(assembly)
    (listing / "functions.tsv").write_text(f"address\tname\tbytes\tstatus\tmessage\n00401000\tprobe\t{len(code)}\tassembly\tAuthored fixture; Capstone disassembly\n")
    (listing / "summary.txt").write_text("discovered=1\nformat=authored-assembly\n")
    (out / "globals.toml").write_text("# No mapped globals.\n")
    source = tomllib.loads((ROOT / "game.toml").read_text())
    config = (ROOT / "game.toml").read_text().split("# Generated from verified")[0]
    config = config.replace('id = "ashes2009"', 'id = "fmod-probe"').replace('name = "Ashes Cricket 2009"', 'name = "FMOD integration probe"')
    config = config.replace('executable = "Cricket2009.exe"', 'executable = "probe.exe"')
    config = config.replace('original/native-game/Cricket2009.exe', 'original/probe.exe')
    config = config.replace(source['translate']['listings'], 'analysis/probe.exe')
    config = re.sub(r'(?m)^entry_points =.*$', 'entry_points = []', config)
    config = re.sub(r'(?m)^entry_points_file =.*\n', '', config)
    config = re.sub(r'(?m)^scheduler_checkpoints =.*$', 'scheduler_checkpoints = []', config)
    config = re.sub(r'(?m)^(pointer_scan_(?:exclude|target)_sections) =.*$', r'\1 = []', config)
    config = config.replace('entry_point = 0x020f0b3e', 'entry_point = 0x00401000')
    config = config.replace(source['game']['sha256'], hashlib.sha256(image).hexdigest())
    config = config.replace('required_dirs = ["final"]', 'required_dirs = []')
    module_keys = list(source['modules']['aux']) if args.graphics else ['msvcrt', 'fmodex']
    for key in module_keys:
        module_config = source['modules']['aux'][key]
        shutil.copy2(ROOT / module_config['path'], original / module_config['name'])
        config += f"\n[modules.aux.{key}]\n"
        for name, value in module_config.items():
            if name in ['path', 'listings']:
                value = str(ROOT / value)
            config += f"{name} = {json.dumps(value)}\n"
    (out / "game.toml").write_text(config)
    print(out)


if __name__ == "__main__":
    main()

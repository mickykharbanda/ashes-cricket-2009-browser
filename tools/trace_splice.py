#!/usr/bin/env python3
"""Trace one SecuROM splice: run the x86 code that starts at a .securom
address in an emulator, print every instruction, and stop when control comes
back to the game's own .text, returns, or hits an import.

    .venv/bin/python tools/trace_splice.py <hex address> [max steps]
"""
import sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED, UcError
from unicorn.x86_const import (UC_X86_REG_ESP, UC_X86_REG_EIP, UC_X86_REG_EAX, UC_X86_REG_EBX,
    UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP)
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

EXE = "original/game/Cricket2009.exe"
TEXT = (0x401000, 0xa26000)
SECUROM = (0x1624000, 0x1624000 + 0xacdeb8)
STACK, STACK_SIZE = 0x30000000, 0x100000
RET_MAGIC = 0x7fff0000
SCRATCH = 0x40000000


def load():
    pe = pefile.PE(EXE, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    mu = Uc(UC_ARCH_X86, UC_MODE_32)
    size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xfff) & ~0xfff
    mu.mem_map(base, size)
    mu.mem_write(base, pe.header)
    for s in pe.sections:
        mu.mem_write(base + s.VirtualAddress, s.get_data())
    mu.mem_map(STACK, STACK_SIZE)
    mu.mem_map(RET_MAGIC, 0x1000)
    mu.mem_map(SCRATCH, 0x100000)
    return mu


def trace(start, steps=400, quiet=False):
    mu = load()
    cs = Cs(CS_ARCH_X86, CS_MODE_32)
    esp = STACK + STACK_SIZE // 2
    mu.reg_write(UC_X86_REG_ESP, esp)
    mu.mem_write(esp, RET_MAGIC.to_bytes(4, "little"))
    out = []
    state = {"n": 0, "exit": None}

    def hook(uc, addr, size, _):
        code = bytes(uc.mem_read(addr, size))
        ins = next(cs.disasm(code, addr), None)
        text = "%s %s" % (ins.mnemonic, ins.op_str) if ins else "??"
        if TEXT[0] <= addr < TEXT[1]:
            state["exit"] = ("text", addr)
            uc.emu_stop()
            return
        if addr == RET_MAGIC or not (SECUROM[0] <= addr < SECUROM[1]):
            state["exit"] = ("ret" if addr == RET_MAGIC else "other", addr)
            uc.emu_stop()
            return
        out.append((addr, text, uc.reg_read(UC_X86_REG_ESP) - esp))
        state["n"] += 1
        if state["n"] >= steps:
            state["exit"] = ("steps", addr)
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, hook)
    # Registers point at scratch memory; any other data address the fragment
    # touches is mapped on demand as zeros (data values do not steer the
    # obfuscation, only the control flow we are recovering).
    for i, r in enumerate((UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                           UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP)):
        mu.reg_write(r, SCRATCH + 0x10000 * (i + 1))

    def unmapped(uc, access, address, size, value, _):
        page = address & ~0xfff
        try:
            uc.mem_map(page, 0x2000)
        except UcError:
            return False
        return True
    mu.hook_add(UC_HOOK_MEM_UNMAPPED, unmapped)
    try:
        mu.emu_start(start, 0xffffffff)
    except UcError as e:
        state["exit"] = ("fault %s" % e, mu.reg_read(UC_X86_REG_EIP))
    return out, state["exit"]


if __name__ == "__main__":
    start = int(sys.argv[1], 16)
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    out, exit_ = trace(start, steps)
    for addr, text, d in out:
        print("%08x  esp%+5d  %s" % (addr, d, text))
    print("exit:", exit_[0], hex(exit_[1]))

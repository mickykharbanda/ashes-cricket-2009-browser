#!/usr/bin/env python3
"""Read-only inspection of original Lua 5.1 chunks in a private archive member.

Handles this game's little-endian, 32-bit sizes and float Lua numbers. Outputs
instruction listings and constants, never altered game scripts or assets.
"""
import argparse
import json
from pathlib import Path
import struct

OPS = ("MOVE LOADK LOADBOOL LOADNIL GETUPVAL GETGLOBAL GETTABLE SETGLOBAL SETUPVAL "
       "SETTABLE NEWTABLE SELF ADD SUB MUL DIV MOD POW UNM NOT LEN CONCAT JMP EQ LT "
       "LE TEST TESTSET CALL TAILCALL RETURN FORLOOP FORPREP TFORLOOP SETLIST CLOSE "
       "CLOSURE VARARG").split()
HEADER = bytes.fromhex("1b4c75615100010404040400")


class Reader:
    def __init__(self, data, pos):
        self.data, self.pos = data, pos

    def raw(self, size):
        if size < 0 or size > len(self.data) - self.pos:
            raise ValueError("Chunk extends past the input")
        result = self.data[self.pos:self.pos + size]
        self.pos += size
        return result

    def u32(self):
        return struct.unpack('<I', self.raw(4))[0]

    def string(self):
        return self.raw(self.u32()).rstrip(b'\0').decode(errors='replace')

    def words(self):
        count = self.u32()
        return list(struct.unpack(f'<{count}I', self.raw(count * 4)))

    def function(self):
        result = dict(source=self.string(), first=self.u32(), last=self.u32(),
                      params=list(self.raw(4)), code=self.words())
        constants = []
        for _ in range(self.u32()):
            tag = self.raw(1)[0]
            if tag == 0:
                constants.append(None)
            elif tag == 1:
                constants.append(bool(self.raw(1)[0]))
            elif tag == 3:
                constants.append(struct.unpack('<f', self.raw(4))[0])
            elif tag == 4:
                constants.append(self.string())
            else:
                raise ValueError(f"Invalid constant tag {tag} at {self.pos:x}")
        result['constants'] = constants
        result['functions'] = [self.function() for _ in range(self.u32())]
        result['lines'] = self.words()
        result['locals'] = [(self.string(), self.u32(), self.u32()) for _ in range(self.u32())]
        result['upvalues'] = [self.string() for _ in range(self.u32())]
        return result


def listing(function, path, term):
    constants = function['constants']
    if any(isinstance(value, str) and term in value for value in constants):
        yield (f"FUNCTION {path} lines {function['first']}..{function['last']} "
               f"params={function['params']} constants={constants!r}")
        for pc, word in enumerate(function['code']):
            op, a, b, c, bx = word & 63, (word >> 6) & 255, word >> 23, (word >> 14) & 511, word >> 14
            notes = []
            if op in (1, 5, 7) and bx < len(constants):
                notes.append(repr(constants[bx]))
            if op in (6, 9, 11, 12, 13, 14, 15, 16, 17, 23, 24, 25):
                notes += [repr(constants[value - 256]) for value in (b, c)
                          if 256 <= value < 256 + len(constants)]
            if op in (22, 31, 32):
                notes.append(f"jump {pc + 2 + bx - 131071}")
            yield f" {pc + 1:4} {OPS[op]:10} {a:3} {b:3} {c:3} {' '.join(notes)}"
    for index, child in enumerate(function['functions']):
        yield from listing(child, f'{path}/{index}', term)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--term', default='Incoming')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = args.input.read_bytes()
    args.output.mkdir(parents=True, exist_ok=True)
    offset, chunks, matches = 0, 0, []
    while (offset := data.find(HEADER, offset)) != -1:
        reader = Reader(data, offset + len(HEADER))
        function = reader.function()
        text = '\n'.join(listing(function, f'{offset:x}/root', args.term))
        if text:
            name = f'{offset:08x}'
            (args.output / f'{name}.txt').write_text(text + '\n')
            (args.output / f'{name}.json').write_text(json.dumps(function, indent=2))
            matches.append(dict(offset=offset, end=reader.pos, file=name))
        chunks += 1
        offset = reader.pos
    (args.output / 'index.json').write_text(json.dumps(dict(chunks=chunks, matches=matches), indent=2))
    print(f'Parsed {chunks} original chunks; {len(matches)} match {args.term!r}')


if __name__ == '__main__':
    main()

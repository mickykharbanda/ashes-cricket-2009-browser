"""Validate 32-bit MSVC RTTI-backed virtual tables in the pinned game image."""
import struct


def locator_type(read, data_span, address):
    """A complete-object locator must agree with its hierarchy's first base."""
    if not data_span(address, 20):
        return None
    raw = read(address, 20)
    if len(raw) != 20:
        return None
    signature, offset, constructor_offset, descriptor, hierarchy = struct.unpack('<5I', raw)
    if signature or offset > 0x100000 or constructor_offset > 0x100000:
        return None
    if not data_span(descriptor, 12) or not data_span(hierarchy, 16):
        return None
    raw_name = read(descriptor + 8, 128)
    if b'\0' not in raw_name:
        return None
    name = raw_name.split(b'\0', 1)[0]
    if (not name.startswith((b'.?AV', b'.?AU')) or not name.endswith(b'@@')
            or not all(32 <= value < 127 for value in name)
            or not data_span(descriptor + 8, len(name) + 1)):
        return None
    raw = read(hierarchy, 16)
    if len(raw) != 16:
        return None
    signature, attributes, count, bases = struct.unpack('<4I', raw)
    if signature or attributes & ~7 or not 1 <= count <= 512 or not data_span(bases, count * 4):
        return None
    first_base = struct.unpack('<I', read(bases, 4))[0]
    if not data_span(first_base, 24):
        return None
    if struct.unpack('<I', read(first_base, 4))[0] != descriptor:
        return None
    return name.decode('ascii')


def collect_vtables(pe):
    base = pe.OPTIONAL_HEADER.ImageBase
    data = pe.get_memory_mapped_image()
    sections = [(base + sec.VirtualAddress,
                 base + sec.VirtualAddress + max(sec.Misc_VirtualSize, sec.SizeOfRawData),
                 sec.Name.rstrip(b'\0'), sec.Characteristics) for sec in pe.sections]

    def data_span(address, size):
        return any(lo <= address and address + size <= hi and flags & 0x40
                   and name in (b'.rdata', b'.data') for lo, hi, name, flags in sections)

    def code(address):
        return any(lo <= address < hi and name == b'.text' and flags & 0x20000000
                   for lo, hi, name, flags in sections)

    def read(address, size):
        offset = address - base
        return data[offset:offset + size] if 0 <= offset < len(data) else b''

    cache, rows = {}, []
    for lo, hi, name, _ in sections:
        if name != b'.rdata':
            continue
        for slot in range(lo, hi - 7, 4):
            locator, method = struct.unpack('<2I', read(slot, 8))
            if not code(method) or not data_span(locator, 20):
                continue
            if locator not in cache:
                cache[locator] = locator_type(read, data_span, locator)
            if cache[locator] is None:
                continue
            methods = []
            for index in range(256):
                raw = read(slot + 4 + index * 4, 4)
                if len(raw) != 4:
                    break
                target = struct.unpack('<I', raw)[0]
                if not code(target):
                    break
                methods.append(f'{target:08x}')
            if methods:
                rows.append(dict(table=f'{slot + 4:08x}', locator=f'{locator:08x}',
                                 type=cache[locator], methods=methods))
    return rows

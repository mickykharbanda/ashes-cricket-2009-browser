"""The game-specific wrapper audit must reject data and unrelated transfers."""
import struct
import pytest
from prepare_indirect_roots import stack_stub, payload_exits, callback_constructor, DISPATCHER


def call_stub(address, target=DISPATCHER):
    return b'\x68' + struct.pack('<I', address + 10) + b'\xe8' + struct.pack('<i', target - address - 10)


def return_stub(address, target=DISPATCHER):
    return (b'\x68' + struct.pack('<I', address + 26) + b'\x68' + struct.pack('<I', 0x401295)
            + b'\x68' + struct.pack('<I', target + 0x1e18)
            + bytes.fromhex('9c 81 6c 24 04') + struct.pack('<I', 0x1e18) + bytes.fromhex('9d c3'))


@pytest.mark.parametrize('make,size', [(call_stub, 10), (return_stub, 26)])
def test_only_audited_dispatch_and_inline_metadata_are_accepted(make, size):
    address = 0x01740000
    data = make(address)
    assert stack_stub(data, address) == address + size
    assert stack_stub(data[:-1], address) is None
    assert stack_stub(data, address + 1) is None
    assert stack_stub(make(address, DISPATCHER + 1), address) is None


def test_return_shape_requires_flag_preservation():
    data = bytearray(return_stub(0x01740000))
    data[15] = 0x90
    assert stack_stub(data, 0x01740000) is None


def test_unrelated_bytes_are_not_code_roots():
    assert stack_stub(b'\x90' * 64, 0x01740000) is None


def test_payload_returns_preserve_actual_displaced_instruction_lengths():
    base, source = 0x401000, 0x402000
    data = bytearray(24)
    for offset, target in [(0, source + 6), (6, source + 7), (12, source + 9), (18, source + 16)]:
        data[offset] = 0xe9
        struct.pack_into('<i', data, offset + 1, target - base - offset - 5)
    assert payload_exits(data, base, [source])[source] == [
        (base, source + 6), (base + 6, source + 7), (base + 12, source + 9)]


def test_payload_scan_does_not_decode_truncated_or_unrelated_branches():
    assert payload_exits(b'\x90' * 20 + b'\xe9\x01', 0x401000, [0x402000]) == {0x402000: []}


def test_callback_initializer_requires_full_instruction_and_return():
    data = b'\xc7\x81' + struct.pack('<II', 0x194, 0x68ffa0) + b'\xc3'
    assert callback_constructor(data, 0x694170) == [
        dict(instruction='00694170', field=0x194, target='0068ffa0')]
    assert callback_constructor(data[:-1], 0x694170) is None
    assert callback_constructor(b'\x90' + data, 0x694170) is None
    assert callback_constructor(b'\xc3', 0x694170) is None


@pytest.mark.parametrize('field,target', [(0x195, 0x68ffa0), (0x304, 0x68ffa0),
                                        (0x194, 0x4012950), (0x194, 0x1730000)])
def test_callback_initializer_rejects_data_and_unrelated_fields(field, target):
    data = b'\xc7\x81' + struct.pack('<II', field, target) + b'\xc3'
    assert callback_constructor(data, 0x694170) is None

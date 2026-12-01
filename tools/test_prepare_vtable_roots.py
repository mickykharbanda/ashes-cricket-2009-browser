"""RTTI evidence must establish a real C++ type and consistent hierarchy."""
import struct
import pytest
from prepare_vtable_roots import locator_type


def fixture():
    data = bytearray(4096)
    struct.pack_into('<5I', data, 0, 0, 0, 0, 0x1040, 0x1100)
    name = b'.?AVTestClass@@\0'
    data[0x48:0x48 + len(name)] = name
    struct.pack_into('<4I', data, 0x100, 0, 0, 1, 0x1140)
    struct.pack_into('<I', data, 0x140, 0x1180)
    struct.pack_into('<I', data, 0x180, 0x1040)
    return data


def resolve(data):
    def read(address, size):
        return bytes(data[address - 0x1000:address - 0x1000 + size])
    return locator_type(read, lambda address, size: 0x1000 <= address and address + size <= 0x2000,
                        0x1000)


def test_complete_locator_agrees_with_its_first_base_type():
    assert resolve(fixture()) == '.?AVTestClass@@'


@pytest.mark.parametrize('offset,value', [(0, 1), (4, 0x100001), (8, 0x100001),
                                         (12, 0x3000), (16, 0x3000), (0x100, 1),
                                         (0x104, 8), (0x108, 0), (0x108, 513),
                                         (0x10c, 0x3000), (0x140, 0x3000),
                                         (0x180, 0x1060)])
def test_unrelated_or_inconsistent_data_is_rejected(offset, value):
    data = fixture()
    struct.pack_into('<I', data, offset, value)
    assert resolve(data) is None


def test_type_name_must_be_a_terminated_class_or_struct_descriptor():
    data = fixture()
    data[0x48:0x4c] = b'nope'
    assert resolve(data) is None
    data = fixture()
    data[0x48:0xc8] = b'.?AV' + b'x' * 122 + b'@@'
    assert resolve(data) is None

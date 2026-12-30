#!/usr/bin/env python3
"""Checks for fix_equalizer_layout.py with made-up archives, without firmware."""
import io
import os
import struct
import unittest
import zipfile

from fix_equalizer_layout import EDITS, edit_archive, edit_class

EDIT = {'number': ('aabb', '1006', '103e', 2, 1)}


def jxe(body):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr('rom.classes', body)
        archive.writestr('META-INF/JXE.MF', 'test')
    return stream.getvalue()


class Pipe(io.RawIOBase):
    """An output that cannot seek: zipfile then writes the sizes after the data."""
    def __init__(self): self.data = bytearray()
    def writable(self): return True
    def write(self, data): self.data += data; return len(data)


class Checks(unittest.TestCase):
    def setUp(self):
        self.body = b'\xaa\xbb\x10\x06' + b'layout ' * 4000 + os.urandom(3000) + b'\xaa\xbb\x10\x06'

    def archive(self, stream):
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for name in ('A.jxe', 'Tsds.jxe', 'Z.jxe'):
                archive.writestr(name, jxe(self.body))

    def test_one_member_changes_and_the_size_stays(self):
        plain, pipe = io.BytesIO(), Pipe()
        self.archive(plain)
        self.archive(pipe)
        for raw in (plain.getvalue(), bytes(pipe.data)):
            flags, = struct.unpack_from('<H', raw, 6)
            with self.subTest(sizes_after_data=bool(flags & 8)):
                result = edit_archive(raw, edits=EDIT)
                self.assertEqual(len(result), len(raw))
                with zipfile.ZipFile(io.BytesIO(result)) as archive:
                    self.assertEqual(archive.read('A.jxe'), jxe(self.body))
                    inner = zipfile.ZipFile(io.BytesIO(archive.read('Tsds.jxe')))
                    self.assertEqual(inner.read('rom.classes'), self.body[:-1] + b'\x3e')

    def test_unexpected_class_is_refused(self):
        with self.assertRaises(ValueError):
            edit_class(self.body)
        once = edit_class(self.body, EDIT)
        with self.assertRaises(ValueError):
            edit_class(once, EDIT)

    def test_lengths(self):
        for name, (_, old, new, count, which) in EDITS.items():
            self.assertEqual(len(old), len(new), name)
            self.assertLess(which, count, name)


if __name__ == '__main__':
    unittest.main()

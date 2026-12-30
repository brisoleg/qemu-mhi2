#!/usr/bin/env python3
"""Correct the screen "Set equaliser manually" of P4521 in a copy of the media.

The factory layout of this screen was not fully moved from 800 to 1280 pixels:
the active slider steps 153 px while the columns are 240 px apart, an opaque
picture hides the sliders of the other columns, "+" and "-" cover the title and
the label, and the knob travels further than the printed scale.

The layout is constants in the class Tsds, stored in viewhandler.zip of the
skins 1 and 4. They are replaced with constants of the same length and every
file keeps its size, so the file system does not change. Only the copy is
written. For the emulator: this has not been tried on a real unit.
"""
import argparse
import io
import shutil
import struct
import zipfile
import zlib
from pathlib import Path

from qnx6_read import Qnx6
from sparse_copy import copy_sparse

SECTOR = 512
SKINS = (1, 4)
ENTRY = 'Tsds.jxe'
# name: (bytes before, old, new, matches in the class, the one to change)
# J9 ROM byte code: 10 xx = bipush, 11 xx xx = sipush (little endian).
EDITS = {
    'active slider: x -6,147,300,453,606 -> -6,234,474,714,954': (
        '4f5904', '1193004f5905112c014f590611c5014f5907115e024f',
        '11ea004f590511da014f590611ca024f590711ba034f', 1, 0),
    'column: no opaque plate over the slider': (
        'b6df03c04000012a', '118500b6e003', '114f05b6e003', 2, 1),
    # The slider is 478 px high, the printed scale -9..+9 is 252 px long.
    'active slider: padding 52/55 -> 113/113': (
        '06', '10341037', '10711071', 4, 1),
    'column slider: padding 52/55 -> 113/113': (
        '06', '10341037', '10711071', 4, 3),
    'active knob: value point y 77 -> 115': (
        'b6df03c0400003', '104d2a114f05', '10732a114f05', 4, 1),
    'column knob: value point y 77 -> 100': (
        'b6df03c0400003', '104d2a114f05', '10642a114f05', 4, 3),
    'active knob: height 100 -> 127': (
        'b23700', '1064010413c90013f802', '107f010413c90013f802', 1, 0),
    'active knob: x -9 -> -21': ('118c00', '10f71078', '10eb1078', 1, 0),
    'column knob: width 240 -> 120, x 0 -> 48': (
        'b2320004', '11f00003106ab83a002bb4c30307',
        '10781030106ab83a002bb4c30307', 1, 0),
    '"+": y 6 -> 62': ('11f0001028', '1006b84600d7', '103eb84600d7', 1, 0),
    '"-": y 520 -> 465': (
        '11f0001028', '110802b84600d7b4c203b4c30311',
        '11d101b84600d7b4c203b4c30311', 2, 1),
}


def edit_class(original, edits=EDITS):
    result = bytearray(original)
    for name, fields in edits.items():
        before, old, new = map(bytes.fromhex, fields[:3])
        count, which = fields[3:]
        if len(old) != len(new):
            raise ValueError(f'{name}: the length would change')
        places, at = [], original.find(before + old)
        while at >= 0:
            places.append(at + len(before))
            at = original.find(before + old, at + 1)
        if len(places) != count:
            raise ValueError(f'{name}: {len(places)} matches instead of {count}; '
                             'other firmware, or already corrected')
        result[places[which]:places[which] + len(old)] = new
    return bytes(result)


def edit_jxe(jxe, edits=EDITS):
    """The JXE is a zip with the stored member rom.classes."""
    with zipfile.ZipFile(io.BytesIO(jxe)) as archive:
        info = archive.getinfo('rom.classes')
    if info.compress_type != zipfile.ZIP_STORED:
        raise ValueError('rom.classes is compressed')
    start = info.header_offset + 30 + sum(
        struct.unpack_from('<HH', jxe, info.header_offset + 26))
    original = jxe[start:start + info.file_size]
    changed = edit_class(original, edits)
    old, new = (struct.pack('<I', zlib.crc32(data)) for data in (original, changed))
    head, tail = jxe[:start], jxe[start + info.file_size:]
    result = head.replace(old, new) + changed + tail.replace(old, new)
    with zipfile.ZipFile(io.BytesIO(result)) as archive:
        if archive.testzip() or len(result) != len(jxe):
            raise ValueError('The changed JXE is damaged')
    return result


def deflate(data, limit):
    # The rest is filled with an extra field, which needs at least four bytes.
    for level in (9, 8, 7, 6):
        for memory in (9, 8, 7):
            packer = zlib.compressobj(level, zlib.DEFLATED, -15, memory)
            packed = packer.compress(data) + packer.flush()
            if len(packed) == limit or len(packed) <= limit - 4:
                return packed
    raise ValueError('The changed class does not fit in its place')


def edit_archive(raw, entry=ENTRY, edits=EDITS):
    """Replace one deflated member, keeping the size and all other bytes."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info, directory = archive.getinfo(entry), archive.start_dir
        jxe = edit_jxe(archive.read(info), edits)
    packed, crc = deflate(jxe, info.compress_size), zlib.crc32(jxe)
    fill, result, head = info.compress_size - len(packed), bytearray(raw), info.header_offset
    flags, = struct.unpack_from('<H', raw, head + 6)
    name_size, extra_size = struct.unpack_from('<HH', raw, head + 26)
    data = head + 30 + name_size + extra_size
    if flags & 8:  # The sizes follow the data, which still ends at the same place.
        sizes = data + info.compress_size
        sizes += 4 if raw[sizes:sizes + 4] == b'PK\x07\x08' else 0
    else:
        sizes = head + 14
    before = (info.CRC, info.compress_size, info.file_size)
    if struct.unpack_from('<III', raw, sizes) != before:
        raise ValueError('Unexpected zip header')
    struct.pack_into('<III', result, sizes, crc, len(packed), len(jxe))
    struct.pack_into('<H', result, head + 28, extra_size + fill)
    extra = struct.pack('<HH', 0x4551, fill - 4) + bytes(fill - 4) if fill else b''
    result[data:data + info.compress_size] = extra + packed
    at = directory
    while raw[at:at + 4] == b'PK\x01\x02':
        name, extra, comment = struct.unpack_from('<HHH', raw, at + 28)
        if raw[at + 46:at + 46 + name] == entry.encode():
            struct.pack_into('<III', result, at + 16, crc, len(packed), len(jxe))
        at += 46 + name + extra + comment
    result = bytes(result)
    with zipfile.ZipFile(io.BytesIO(raw)) as old, zipfile.ZipFile(io.BytesIO(result)) as new:
        if new.testzip() or len(result) != len(raw) or new.namelist() != old.namelist():
            raise ValueError('The changed archive is damaged')
        if [n for n in old.namelist() if old.read(n) != new.read(n)] != [entry]:
            raise ValueError('Other members of the archive changed')
    return result


def find(files, path):
    node = 1
    for part in path.strip('/').split('/'):
        node = dict(files.listdir(node))[part]
    return node


def correct_disk(disk):
    with open(disk, 'rb') as stream:
        start, = struct.unpack_from('<I', stream.read(SECTOR), 454)
    files = Qnx6(str(disk), start * SECTOR)
    changes = []
    for skin in SKINS:  # Check everything before the first write.
        node = files.inode(find(files, f'/eso/hmi/lsd/Resources/skin{skin}/viewhandler.zip'))
        changes.append((skin, node, edit_archive(files.read_file(node['ino']))))
    with open(disk, 'r+b') as target:
        for skin, node, data in changes:
            for index, offset in enumerate(range(0, len(data), files.bs)):
                block = data[offset:offset + files.bs]
                place = files.base + (files._bmap(node, index) + files.sblks_off) * files.bs
                target.seek(place)
                if target.read(len(block)) != block:
                    target.seek(place)
                    target.write(block)
    check = Qnx6(str(disk), start * SECTOR)
    for skin, node, data in changes:
        if check.read_file(node['ino']) != data:
            raise ValueError(f'Skin {skin} was not written correctly')
        print(f'Skin {skin}: corrected and read back')


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--media', type=Path, required=True, help='Prepared P4521 media directory')
    parser.add_argument('--output', type=Path, required=True, help='New media directory')
    args = parser.parse_args()
    args.output.mkdir()
    try:
        for source in args.media.iterdir():
            if source.is_dir():
                shutil.copytree(source, args.output / source.name)
            elif source.name == 'emmc.raw':
                copy_sparse(source, args.output / source.name)
            else:
                shutil.copy2(source, args.output / source.name)
        correct_disk(args.output / 'emmc.raw')
    except BaseException:
        shutil.rmtree(args.output)  # Created above, so nothing else is in it.
        raise
    print('Ready:', args.output)


if __name__ == '__main__':
    main()

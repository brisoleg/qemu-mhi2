#!/usr/bin/env python3
"""Copy the bootstrap eMMC template with a larger app partition.

The template's app partition fits K3342. Newer trains have a larger app.img
(P4521: 400 MiB more). The partitions behind it move up unchanged; the MBR and
the chain of extended boot records are updated and every copied partition is
read back and compared.
"""
import argparse
import os
import struct
from pathlib import Path

MIB = 1 << 20
SECTOR = 512


def app_sectors(template):
    with open(template, 'rb') as stream:
        return struct.unpack_from('<I', stream.read(SECTOR), 458)[0]


def enlarge(template, app, output):
    size, need = os.path.getsize(template), os.path.getsize(app)
    if need % SECTOR:
        raise ValueError('app image is not a whole number of sectors')
    with open(template, 'rb') as source, open(output, 'xb+') as target:
        def read(sector, count=1):
            source.seek(sector * SECTOR)
            return bytearray(source.read(count * SECTOR))

        mbr = read(0)
        if [mbr[450 + 16 * i] for i in range(4)] != [177, 178, 179, 5]:
            raise ValueError('Unexpected partition types in the eMMC template')
        entries = [struct.unpack_from('<II', mbr, 454 + 16 * i) for i in range(4)]
        # Keep 1 MiB alignment for the first partition after app.
        delta = (entries[0][0] + need // SECTOR + 2047) // 2048 * 2048 - entries[1][0]
        if delta <= 0:
            raise ValueError('The app image already fits')
        extended = current = entries[3][0]
        partitions, records = [entries[1], entries[2]], []
        while True:
            record = read(current)
            if record[510:] != b'\x55\xaa':
                raise ValueError('Broken extended boot record')
            start, count = struct.unpack_from('<II', record, 454)
            partitions.append((current + start, count))
            records.append((current, record))
            following = struct.unpack_from('<I', record, 470)[0]
            if not following:
                break
            current = extended + following
        if (partitions[-1][0] + partitions[-1][1] + delta) * SECTOR > size:
            raise ValueError('The partitions no longer fit on the template disk')

        target.truncate(size)
        struct.pack_into('<I', mbr, 458, need // SECTOR)
        for i in (1, 2, 3):
            struct.pack_into('<I', mbr, 454 + 16 * i, entries[i][0] + delta)
        struct.pack_into('<I', mbr, 458 + 16 * 3, size // SECTOR - extended - delta)
        target.write(mbr)
        for sector, record in records:
            following, count = struct.unpack_from('<II', record, 470)
            if following:
                struct.pack_into('<I', record, 474, count - delta)
            target.seek((sector + delta) * SECTOR)
            target.write(record)

        def chunks():
            for start, count in partitions:
                for offset in range(0, count * SECTOR, MIB):
                    source.seek(start * SECTOR + offset)
                    data = source.read(min(MIB, count * SECTOR - offset))
                    yield (start + delta) * SECTOR + offset, data

        for position, data in chunks():
            if data.count(0) != len(data):  # stay sparse
                target.seek(position)
                target.write(data)
        for position, data in chunks():
            target.seek(position)
            if target.read(len(data)) != data:
                raise ValueError('Copied partition differs at byte %d' % position)
    print('App partition enlarged by %d MiB, %d partitions moved and verified' %
          (delta * SECTOR // MIB, len(partitions)))


def fit_app(template, app, output):
    """Return a template whose app partition holds app: the given one or a new copy."""
    if os.path.getsize(app) <= app_sectors(template) * SECTOR:
        return template
    enlarge(template, app, output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('template', type=Path)
    parser.add_argument('app', type=Path, help='app.img from the update')
    parser.add_argument('output', type=Path, help='new eMMC template')
    args = parser.parse_args()
    enlarge(args.template, args.app, args.output)

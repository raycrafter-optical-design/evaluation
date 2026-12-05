"""Read a Zemax archive (``.zar``) without Zemax.

A vendor's black-box lens comes as a Zemax archive. Zemax unpacks it with its own tool
(``zemax_archive.py``, on the Zemax PC); this module reads the same files anywhere, so that
Optiland can be tried on the lens file as authored (``blackbox/compare_zemax.py``).

The layout, found from three Thorlabs archives (OpticStudio 24.1.3, 2026-12-05) and checked by
every file unpacking to exactly the size its record states, and by each black box (``.ZBB``,
stored unpacked) having the SHA-256 that Zemax recorded when it installed it:

- The archive is a run of records, one per file, with nothing before or after.
- A record is a header of ``HEADER_BYTES`` bytes and then the file's data.
- In the header: the packed and unpacked sizes are little-endian 64-bit integers at byte 0x10
  and 0x18, and the name is UTF-16 (little-endian, zero-padded) from byte 0x30.
- A name ending in ``.LZW`` is packed with LZW (``unpack_lzw``); the file's own name is the name
  without it. Other files are stored as they are.
"""

from __future__ import annotations

import struct
from pathlib import Path

HEADER_BYTES = 0x288
SIZES_AT = 0x10
NAME_AT = 0x30
PACKED_SUFFIX = ".LZW"
FIRST_CODE_BITS, LAST_CODE_BITS = 9, 16


def unpack_lzw(packed: bytes) -> bytes:
    """Unpack Zemax's LZW: codes read most significant bit first, 9 bits wide to start, one bit
    wider each time the table fills its width, up to 16 bits; no clear or end codes.

    Parameters
    ----------
    packed : bytes
        The packed data of one file.

    Returns
    -------
    bytes
        The file.

    Raises
    ------
    ValueError
        If a code refers to an entry the table does not have yet (not this kind of LZW).
    """
    table = [bytes([value]) for value in range(256)]
    width = FIRST_CODE_BITS
    unpacked = bytearray()
    previous: bytes | None = None
    buffer = 0  # bits not yet used, the oldest at the top
    buffered = 0
    for byte in packed:
        buffer = (buffer << 8) | byte
        buffered += 8
        while buffered >= width:
            buffered -= width
            code = buffer >> buffered
            buffer &= (1 << buffered) - 1
            if code < len(table):
                entry = table[code]
            elif code == len(table) and previous is not None:
                entry = previous + previous[:1]  # the code being defined by this very step
            else:
                raise ValueError(f"LZW code {code} with {len(table)} entries: not Zemax's LZW")
            unpacked += entry
            if previous is not None and len(table) < 1 << LAST_CODE_BITS:
                table.append(previous + entry[:1])
            previous = entry
            if len(table) >= 1 << width and width < LAST_CODE_BITS:
                width += 1
    return bytes(unpacked)


def read_archive(path: Path) -> dict[str, bytes]:
    """Every file in a Zemax archive, unpacked, by its own name (``.LZW`` removed).

    Raises
    ------
    ValueError
        If a record runs past the end of the archive, or a file does not unpack to the size its
        record states.
    """
    archive = Path(path).read_bytes()
    files: dict[str, bytes] = {}
    position = 0
    while position < len(archive):
        header = archive[position : position + HEADER_BYTES]
        if len(header) < HEADER_BYTES:
            raise ValueError(f"{path}: a record header is cut short at byte {position}")
        packed_bytes, unpacked_bytes = struct.unpack_from("<QQ", header, SIZES_AT)
        name = header[NAME_AT:].decode("utf-16-le").split("\x00")[0]
        start = position + HEADER_BYTES
        data = archive[start : start + packed_bytes]
        if len(data) < packed_bytes:
            raise ValueError(f"{path}: {name} runs past the end of the archive")
        if name.endswith(PACKED_SUFFIX):
            name = name[: -len(PACKED_SUFFIX)]
            data = unpack_lzw(data)
        if len(data) != unpacked_bytes:
            raise ValueError(f"{path}: {name} unpacks to {len(data)} bytes, not {unpacked_bytes}")
        files[name] = data
        position = start + packed_bytes
    return files

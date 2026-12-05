"""Reading a Zemax archive without Zemax (``zar_file``), on archives built here.

The real archives are vendors' and not in git; on them (2026-12-05) every file unpacked to its
stated size and each black box had the SHA-256 Zemax recorded when it installed it.
"""

from __future__ import annotations

import struct

import pytest

from evaluation_tools.from_zemax import zar_file


def pack_lzw(data: bytes) -> bytes:
    """Zemax's LZW, packed (the inverse of ``zar_file.unpack_lzw``), for building test archives."""
    table = {bytes([value]): value for value in range(256)}
    codes: list[int] = []
    current = b""
    for value in data:
        extended = current + bytes([value])
        if extended in table:
            current = extended
            continue
        codes.append(table[current])
        if len(table) < 1 << zar_file.LAST_CODE_BITS:
            table[extended] = len(table)
        current = bytes([value])
    if current:
        codes.append(table[current])

    # The unpacker adds an entry after every code but the first, and widens when its table
    # fills the width, so code i is read with the width its table has after code i - 1.
    bits, buffered, packed = 0, 0, bytearray()
    entries = 256
    for index, code in enumerate(codes):
        width = zar_file.FIRST_CODE_BITS
        while entries >= 1 << width and width < zar_file.LAST_CODE_BITS:
            width += 1
        bits = (bits << width) | code
        buffered += width
        while buffered >= 8:
            buffered -= 8
            packed.append(bits >> buffered)
            bits &= (1 << buffered) - 1
        if index > 0 and entries < 1 << zar_file.LAST_CODE_BITS:
            entries += 1
    if buffered:
        packed.append(bits << (8 - buffered))
    return bytes(packed)


def record(name: str, data: bytes, packed: bytes | None = None) -> bytes:
    """One archive record: header, then the data (packed if given)."""
    stored = data if packed is None else packed
    header = bytearray(zar_file.HEADER_BYTES)
    struct.pack_into("<QQ", header, zar_file.SIZES_AT, len(stored), len(data))
    encoded = name.encode("utf-16-le")
    header[zar_file.NAME_AT : zar_file.NAME_AT + len(encoded)] = encoded
    return bytes(header) + stored


LENS = "VERS 150303 7167\r\nMODE SEQ\r\nSURF 1\r\n  TYPE BLACKBOX\r\n".encode("utf-16")


@pytest.mark.parametrize(
    "data",
    [b"", b"a", b"abababababab", LENS * 40, bytes(range(256)) * 300],
    ids=["empty", "one byte", "repeats", "a lens file", "past 16-bit codes"],
)
def test_lzw_round_trip(data):
    assert zar_file.unpack_lzw(pack_lzw(data)) == data


def test_an_archive_is_read_file_by_file(tmp_path):
    box = bytes(range(200))
    path = tmp_path / "lens.zar"
    path.write_bytes(record("Lens_BB.ZMX.LZW", LENS, pack_lzw(LENS)) + record("Lens.ZBB", box))

    assert zar_file.read_archive(path) == {"Lens_BB.ZMX": LENS, "Lens.ZBB": box}


def test_a_wrong_size_or_a_cut_archive_is_refused(tmp_path):
    path = tmp_path / "lens.zar"
    wrong = bytearray(record("Lens_BB.ZMX.LZW", LENS, pack_lzw(LENS)))
    struct.pack_into("<Q", wrong, zar_file.SIZES_AT + 8, len(LENS) + 1)
    path.write_bytes(bytes(wrong))
    with pytest.raises(ValueError, match="unpacks to"):
        zar_file.read_archive(path)

    path.write_bytes(record("Lens.ZBB", b"box")[:-1])
    with pytest.raises(ValueError, match="past the end"):
        zar_file.read_archive(path)

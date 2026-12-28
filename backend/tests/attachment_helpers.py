"""Byte-built fixtures for Phase 29 tests: tiny valid JPEG and PNG files with metadata to strip."""
import struct
import zlib

GPS = b"GPSLatitude-UNIQUE-MARKER"


def seg(marker: int, payload: bytes) -> bytes:
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload


def exif(orientation: int | None = 6, big: bool = False) -> bytes:
    e = ">" if big else "<"
    entries = b""
    n = 0
    if orientation is not None:
        entries += struct.pack(e + "HHIHH", 0x0112, 3, 1, orientation, 0)
        n = 1
    tiff = (b"MM\x00\x2a" if big else b"II\x2a\x00") + struct.pack(e + "I", 8) + struct.pack(e + "H", n) + entries + struct.pack(e + "I", 0)
    return b"Exif\x00\x00" + tiff + GPS


def jpeg(*, orientation: int | None = None, xmp=False, com=False, app13=False, trailing=False, icc=False, jfif=True, exif_gps=True) -> bytes:
    out = b"\xff\xd8"
    if jfif:
        out += seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    if exif_gps:
        out += seg(0xE1, exif(orientation))
    if xmp:
        out += seg(0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x><exif:GPSLatitude>1</exif:GPSLatitude></x>")
    if icc:
        out += seg(0xE2, b"ICC_PROFILE\x00\x01\x01profile")
    out += seg(0xE2, b"MPF\x00mpfdata")
    if app13:
        out += seg(0xED, b"Photoshop 3.0\x00IPTC-SECRET")
    if com:
        out += seg(0xFE, b"COMMENT-SECRET")
    out += seg(0xDB, b"\x00" + bytes(range(64)))
    out += seg(0xC0, b"\x08\x00\x08\x00\x08\x01\x01\x11\x00")
    out += seg(0xC4, b"\x00" + bytes(16) + b"\x00")
    out += seg(0xDA, b"\x01\x01\x00\x00\x3f\x00")
    out += b"\x12\xff\x00\x34\xff\xd0\x56"  # entropy data with a stuffed FF00 and an RST marker
    out += b"\xff\xd9"
    if trailing:
        out += b"TRAILING-SECRET"
    return out


def chunk(ctype: bytes, data: bytes, bad_crc=False) -> bytes:
    crc = zlib.crc32(ctype + data) ^ (1 if bad_crc else 0)
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def png(*, metadata=False, bad_crc=False) -> bytes:
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    out += chunk(b"gAMA", struct.pack(">I", 45455)) + chunk(b"iCCP", b"p\x00\x00" + zlib.compress(b"icc"))
    if metadata:
        out += chunk(b"eXIf", exif(1) + GPS) + chunk(b"tEXt", b"Comment\x00" + GPS)
        out += chunk(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00<exif:GPSLatitude>1</exif:GPSLatitude>")
        out += chunk(b"tIME", bytes(7))
    out += chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00"), bad_crc=bad_crc) + chunk(b"IEND", b"")
    return out


PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\n%%EOF\n"

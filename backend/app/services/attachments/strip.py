"""Magic-byte typing and whitelist metadata removal for JPEG and PNG (spec D3, D8). Stdlib only, no image decode."""
import struct
import zlib

JPEG, PNG, PDF = "image/jpeg", "image/png", "application/pdf"
PNG_SIG = b"\x89PNG\r\n\x1a\n"
PNG_KEEP = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"sBIT", b"pHYs", b"bKGD"}


class ParseError(Exception):
    """The file structure cannot be read; the message is fixed and carries no content."""

    def __init__(self):
        super().__init__("The file could not be read as a valid image.")


def sniff(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return JPEG
    if head.startswith(PNG_SIG):
        return PNG
    if head.startswith(b"%PDF-"):
        return PDF
    return None


def _exif_orientation(seg: bytes) -> int | None:
    """Orientation (1 to 8) from an APP1 payload that starts with Exif; None when absent or malformed."""
    if not seg.startswith(b"Exif\x00\x00") or len(seg) < 14:
        return None
    t = seg[6:]
    fmt = "<" if t[:2] == b"II" else ">" if t[:2] == b"MM" else None
    if fmt is None:
        return None
    try:
        (off,) = struct.unpack_from(fmt + "I", t, 4)
        (count,) = struct.unpack_from(fmt + "H", t, off)
        for n in range(min(count, 64)):
            tag, typ, cnt, val = struct.unpack_from(fmt + "HHIH", t, off + 2 + 12 * n)
            if tag == 0x0112:
                return val if typ == 3 and cnt == 1 and 1 <= val <= 8 else None
    except struct.error:
        return None
    return None


def _keep_jpeg_segment(marker: int, payload: bytes) -> bool:
    if marker == 0xE0:
        return payload.startswith(b"JFIF\x00")
    if marker == 0xE2:
        return payload.startswith(b"ICC_PROFILE\x00")
    if 0xC0 <= marker <= 0xCF:
        return marker not in (0xC8,)  # C4 DHT and CC DAC are kept; C8 is reserved
    return marker in (0xDB, 0xDD, 0xDC)  # DQT, DRI, DNL


def strip_jpeg(data: bytes) -> tuple[bytes, int | None]:
    if not data.startswith(b"\xff\xd8"):
        raise ParseError
    out = bytearray(b"\xff\xd8")
    orientation: int | None = None
    i, n, saw_sos = 2, len(data), False
    while True:
        while i < n and data[i] == 0xFF and i + 1 < n and data[i + 1] == 0xFF:
            i += 1  # fill bytes
        if i + 1 >= n or data[i] != 0xFF:
            raise ParseError
        marker = data[i + 1]
        i += 2
        if marker == 0xD9:
            if not saw_sos:
                raise ParseError
            out += b"\xff\xd9"
            return bytes(out), orientation
        if marker == 0x01 or 0xD0 <= marker <= 0xD8 or marker == 0x00:
            raise ParseError  # standalone markers are not valid between segments
        if i + 2 > n:
            raise ParseError
        (length,) = struct.unpack_from(">H", data, i)
        if length < 2 or i + length > n:
            raise ParseError
        payload = data[i + 2 : i + length]
        i += length
        if marker == 0xE1 and orientation is None:
            orientation = _exif_orientation(payload)
        if _keep_jpeg_segment(marker, payload) or marker == 0xDA:
            out += b"\xff" + bytes([marker]) + struct.pack(">H", length) + payload
        if marker == 0xDA:
            saw_sos = True
            start = i  # entropy-coded data runs to the next real marker
            while True:
                j = data.find(b"\xff", i)
                if j < 0 or j + 1 >= n:
                    raise ParseError
                nxt = data[j + 1]
                if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                    i = j + 2
                elif nxt == 0xFF:
                    i = j + 1
                else:
                    i = j
                    break
            out += data[start:i]


def strip_png(data: bytes) -> bytes:
    if not data.startswith(PNG_SIG):
        raise ParseError
    out = bytearray(PNG_SIG)
    i, n, first = len(PNG_SIG), len(data), True
    while True:
        if i + 12 > n:
            raise ParseError
        (length,) = struct.unpack_from(">I", data, i)
        ctype = data[i + 4 : i + 8]
        end = i + 12 + length
        if end > n or (first and ctype != b"IHDR"):
            raise ParseError
        first = False
        if ctype in PNG_KEEP:
            (crc,) = struct.unpack_from(">I", data, end - 4)
            if zlib.crc32(data[i + 4 : end - 4]) != crc:
                raise ParseError
            out += data[i:end]
        i = end
        if ctype == b"IEND":
            return bytes(out)

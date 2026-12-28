"""REQ-3002, REQ-3006: magic bytes and whitelist metadata removal (D8)."""
import struct
import zlib

import pytest

from app.services.attachments.strip import JPEG, PDF, PNG, ParseError, sniff, strip_jpeg, strip_png
from tests.attachment_helpers import GPS, jpeg, png


def test_sniff_by_magic_bytes():
    assert sniff(b"\xff\xd8\xff\xe0") == JPEG
    assert sniff(b"\x89PNG\r\n\x1a\n") == PNG
    assert sniff(b"%PDF-1.7") == PDF
    assert sniff(b"<svg") is None and sniff(b"") is None and sniff(b"MZ\x90") is None


def test_jpeg_exif_gps_removed_and_orientation_read():
    out, orientation = strip_jpeg(jpeg(orientation=6))
    assert orientation == 6
    assert b"Exif" not in out and GPS not in out and b"MPF" not in out
    assert out.startswith(b"\xff\xd8") and out.endswith(b"\xff\xd9")
    assert b"JFIF\x00" in out and b"\x12\xff\x00\x34\xff\xd0\x56" in out  # APP0 and scan data intact


@pytest.mark.parametrize("value,expected", [(1, 1), (8, 8), (9, None), (0, None)])
def test_orientation_range(value, expected):
    assert strip_jpeg(jpeg(orientation=value))[1] == expected


def test_jpeg_xmp_com_app13_and_trailing_removed():
    out, _ = strip_jpeg(jpeg(xmp=True, com=True, app13=True, trailing=True, exif_gps=False))
    for needle in (b"GPSLatitude", b"xap", b"COMMENT-SECRET", b"IPTC-SECRET", b"TRAILING-SECRET", b"Photoshop"):
        assert needle not in out


def test_jpeg_icc_and_jfif_survive():
    out, _ = strip_jpeg(jpeg(icc=True))
    assert b"ICC_PROFILE\x00" in out and b"JFIF\x00" in out


@pytest.mark.parametrize("data", [jpeg()[:-10], jpeg()[:30], b"\xff\xd8\xff\xe1\xff\xff", b"\xff\xd8"])
def test_jpeg_truncated_or_bad_is_rejected(data):
    with pytest.raises(ParseError):
        strip_jpeg(data)


def _chunks(data: bytes) -> list[bytes]:
    i, found = 8, []
    while i < len(data):
        (n,) = struct.unpack_from(">I", data, i)
        found.append(data[i + 4 : i + 8])
        assert zlib.crc32(data[i + 4 : i + 8 + n]) == struct.unpack_from(">I", data, i + 8 + n)[0]
        i += 12 + n
    return found


def test_png_text_chunks_removed_and_still_valid():
    out = strip_png(png(metadata=True))
    assert _chunks(out) == [b"IHDR", b"gAMA", b"iCCP", b"IDAT", b"IEND"]
    assert GPS not in out and b"GPSLatitude" not in out


def test_png_bad_crc_or_truncated_rejected():
    with pytest.raises(ParseError):
        strip_png(png(bad_crc=True))
    with pytest.raises(ParseError):
        strip_png(png()[:-5])

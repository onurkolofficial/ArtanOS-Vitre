# -*- coding: utf-8 -*-
"""
Lightweight Zero-Dependency EXIF Metadata Reader
Extracts camera, exposure, lens, and date information from image files (JPEG, TIFF).
"""

import os
import struct
from pathlib import Path
from typing import Dict, Any, Optional


TAG_NAMES = {
    0x010E: "ImageDescription",
    0x010F: "Make",
    0x0110: "Model",
    0x0112: "Orientation",
    0x011A: "XResolution",
    0x011B: "YResolution",
    0x0131: "Software",
    0x0132: "DateTime",
    0x013B: "Artist",
    0x8298: "Copyright",
    0x829A: "ExposureTime",
    0x829D: "FNumber",
    0x8822: "ExposureProgram",
    0x8827: "ISOSpeedRatings",
    0x9000: "ExifVersion",
    0x9003: "DateTimeOriginal",
    0x9004: "DateTimeDigitized",
    0x9201: "ShutterSpeedValue",
    0x9202: "ApertureValue",
    0x9204: "ExposureBiasValue",
    0x9207: "MeteringMode",
    0x9208: "LightSource",
    0x9209: "Flash",
    0x920A: "FocalLength",
    0xA002: "PixelXDimension",
    0xA003: "PixelYDimension",
    0xA405: "FocalLengthIn35mmFilm",
    0xA432: "LensSpecification",
    0xA433: "LensMake",
    0xA434: "LensModel",
}


def read_exif(filepath: Path) -> Dict[str, Any]:
    """Reads EXIF metadata from a file without external dependencies."""
    if not filepath.exists() or not filepath.is_file():
        return {}

    try:
        with open(filepath, "rb") as f:
            header = f.read(2)
            if header != b"\xFF\xD8":  # Not a JPEG
                return {}

            # Scan markers for APP1 (EXIF)
            while True:
                marker = f.read(2)
                if len(marker) < 2:
                    break
                if marker[0] != 0xFF:
                    break
                # Standalone markers without length
                if marker[1] in (0xD8, 0xD9, 0x00):
                    continue

                length_bytes = f.read(2)
                if len(length_bytes) < 2:
                    break
                length = struct.unpack(">H", length_bytes)[0]
                if length < 2:
                    break

                data = f.read(length - 2)

                if marker == b"\xFF\xE1" and data.startswith(b"Exif\x00\x00"):
                    return _parse_tiff_header(data[6:])
    except Exception:
        pass
    return {}


def _parse_tiff_header(tiff_bytes: bytes) -> Dict[str, Any]:
    """Parses TIFF block within APP1."""
    if len(tiff_bytes) < 8:
        return {}

    endian = tiff_bytes[:2]
    if endian == b"II":
        byte_order = "<"
    elif endian == b"MM":
        byte_order = ">"
    else:
        return {}

    magic = struct.unpack(f"{byte_order}H", tiff_bytes[2:4])[0]
    if magic != 42:
        return {}

    offset = struct.unpack(f"{byte_order}I", tiff_bytes[4:8])[0]
    tags: Dict[str, Any] = {}

    def _read_ifd(ifd_offset: int):
        if ifd_offset + 2 > len(tiff_bytes):
            return
        num_entries = struct.unpack(f"{byte_order}H", tiff_bytes[ifd_offset:ifd_offset + 2])[0]
        curr = ifd_offset + 2
        for _ in range(num_entries):
            if curr + 12 > len(tiff_bytes):
                break
            tag, tag_type, count, val_or_offset = struct.unpack(f"{byte_order}HHI I", tiff_bytes[curr:curr + 12])
            curr += 12

            val = _parse_val(tag_type, count, val_or_offset, tiff_bytes, byte_order)
            tag_name = TAG_NAMES.get(tag, f"Tag_0x{tag:04X}")
            if val is not None:
                tags[tag_name] = val

            # SubIFD (Exif Offset)
            if tag == 0x8769 and isinstance(val, int):
                _read_ifd(val)

    _read_ifd(offset)
    return tags


def _parse_val(tag_type: int, count: int, val_offset: int, data: bytes, order: str) -> Any:
    # 1=BYTE, 2=ASCII, 3=SHORT, 4=LONG, 5=RATIONAL
    try:
        if tag_type == 2:  # ASCII
            if count <= 4:
                # Value stored directly in val_offset
                raw = struct.pack(f"{order}I", val_offset)[:count]
            else:
                raw = data[val_offset:val_offset + count]
            return raw.decode("latin1", errors="ignore").rstrip("\x00").strip()

        elif tag_type == 3:  # SHORT
            if count == 1:
                return val_offset & 0xFFFF
            res = []
            offset = val_offset
            for _ in range(count):
                res.append(struct.unpack(f"{order}H", data[offset:offset + 2])[0])
                offset += 2
            return res

        elif tag_type == 4:  # LONG
            return val_offset

        elif tag_type == 5:  # RATIONAL (two LONGs: numerator, denominator)
            if val_offset + 8 <= len(data):
                num, den = struct.unpack(f"{order}II", data[val_offset:val_offset + 8])
                if den != 0:
                    val = num / den
                    return round(val, 2) if val != int(val) else int(val)
                return num
    except Exception:
        pass
    return None


def format_exif_summary(exif: Dict[str, Any]) -> Dict[str, str]:
    """Formats raw EXIF tags into clean, human-readable strings."""
    res = {}
    camera = ""
    make = exif.get("Make", "")
    model = exif.get("Model", "")
    if make and model:
        if make in model:
            camera = model
        else:
            camera = f"{make} {model}"
    elif model:
        camera = model
    elif make:
        camera = make
    if camera:
        res["Camera"] = camera

    lens = exif.get("LensModel") or exif.get("LensSpecification")
    if lens:
        res["Lens"] = str(lens)

    exp = exif.get("ExposureTime")
    if exp is not None:
        if isinstance(exp, (int, float)) and exp > 0 and exp < 1:
            res["Shutter"] = f"1/{round(1 / exp)}s"
        else:
            res["Shutter"] = f"{exp}s"

    fnum = exif.get("FNumber") or exif.get("ApertureValue")
    if fnum is not None:
        res["Aperture"] = f"f/{fnum}"

    iso = exif.get("ISOSpeedRatings")
    if iso is not None:
        res["ISO"] = f"ISO {iso}"

    focal = exif.get("FocalLength")
    if focal is not None:
        focal_35 = exif.get("FocalLengthIn35mmFilm")
        if focal_35:
            res["Focal Length"] = f"{focal}mm ({focal_35}mm eq.)"
        else:
            res["Focal Length"] = f"{focal}mm"

    date = exif.get("DateTimeOriginal") or exif.get("DateTime")
    if date:
        res["Date Taken"] = str(date)

    return res

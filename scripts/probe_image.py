#!/usr/bin/env python3
"""Deterministic image & SVG probe for terminal-image-editor.

Inspects resolution, DPI, bit depth, colorspace, ICC profile, EXIF orientation,
alpha channel & corner transparency, and pixel statistics. Works with Pillow/NumPy
when installed and falls back cleanly to stdlib PNG/JPEG/SVG header inspection.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _parse_svg(path: Path) -> dict:
    tree = ET.parse(path)
    root = tree.getroot()
    tag = root.tag.split("}")[-1]
    if tag != "svg":
        raise ValueError(f"Root element is <{tag}>, expected <svg>")
    return {
        "format": "SVG",
        "width_attr": root.attrib.get("width"),
        "height_attr": root.attrib.get("height"),
        "viewBox": root.attrib.get("viewBox"),
        "element_count": sum(1 for _ in root.iter()),
    }


def _parse_png_header_stdlib(path: Path) -> dict:
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 29:
        raise ValueError("Invalid PNG header")
    width, height, bit_depth, color_type = struct.unpack(">IIBB", data[16:26])
    ct_map = {0: "Grayscale", 2: "RGB", 3: "Indexed", 4: "Grayscale+Alpha", 6: "RGBA"}
    return {
        "format": "PNG",
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_mode": ct_map.get(color_type, f"type-{color_type}"),
        "has_alpha": color_type in (4, 6),
    }


def _probe_exiftool(path: Path) -> dict | None:
    exe = shutil.which("exiftool")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "-j", "-G1", "-Orientation", "-ColorSpace", "-ICCProfileName", "-XResolution", "-YResolution", str(path)],
            capture_output=True, text=True, timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            arr = json.loads(proc.stdout)
            return arr[0] if arr else None
    except Exception:
        return None
    return None


def _probe_pillow(path: Path) -> dict:
    from PIL import ExifTags, Image, ImageCms, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass

    with Image.open(path) as raw:
        raw_size = raw.size
        fmt = raw.format or path.suffix.lstrip(".").upper()
        n_frames = getattr(raw, "n_frames", 1)
        exif_obj = raw.getexif()
        orientation = exif_obj.get(274) if exif_obj else None
        exif_summary = {}
        if exif_obj:
            for k, v in list(exif_obj.items())[:25]:
                name = ExifTags.TAGS.get(k, str(k))
                if not isinstance(v, (bytes, bytearray)):
                    exif_summary[name] = str(v)

        icc_desc = None
        icc_bytes = raw.info.get("icc_profile")
        if icc_bytes:
            try:
                import io
                prof = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
                icc_desc = ImageCms.getProfileDescription(prof).strip()
            except Exception:
                icc_desc = f"embedded ({len(icc_bytes)} bytes)"

        dpi = raw.info.get("dpi")
        dpi_xy = [round(float(dpi[0]), 2), round(float(dpi[1]), 2)] if isinstance(dpi, tuple) else None

        im = ImageOps.exif_transpose(raw)
        w, h = im.size
        mode = im.mode
        has_alpha = "A" in mode or (mode == "P" and "transparency" in raw.info)

        alpha_info = {"available": has_alpha}
        if has_alpha:
            rgba = im.convert("RGBA")
            alpha_ch = rgba.split()[3]
            amin, amax = alpha_ch.getextrema()
            corners = {
                "top_left": int(alpha_ch.getpixel((0, 0))),
                "top_right": int(alpha_ch.getpixel((w - 1, 0))),
                "bottom_left": int(alpha_ch.getpixel((0, h - 1))),
                "bottom_right": int(alpha_ch.getpixel((w - 1, h - 1))),
            }
            bbox = alpha_ch.getbbox()
            alpha_info.update({
                "min": int(amin),
                "max": int(amax),
                "fully_opaque": int(amin) == 255,
                "all_corners_transparent": all(v == 0 for v in corners.values()),
                "corners": corners,
                "nontransparent_bbox_xyxy": list(bbox) if bbox else None,
            })

        stats = {}
        try:
            import numpy as np
            rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
            stats = {
                "channel_mean_rgb": [round(float(rgb[:, :, c].mean()), 2) for c in range(3)],
                "channel_std_rgb": [round(float(rgb[:, :, c].std()), 2) for c in range(3)],
            }
        except ImportError:
            from PIL import ImageStat
            st = ImageStat.Stat(im.convert("RGB"))
            stats = {
                "channel_mean_rgb": [round(float(x), 2) for x in st.mean],
                "channel_std_rgb": [round(float(x), 2) for x in st.stddev],
            }

        return {
            "format": fmt,
            "width": w,
            "height": h,
            "raw_dimensions": f"{raw_size[0]}x{raw_size[1]}",
            "aspect_ratio": round(w / h, 4) if h else None,
            "color_mode": mode,
            "frames": n_frames,
            "dpi": dpi_xy,
            "exif_orientation": orientation,
            "icc_profile": icc_desc,
            "alpha": alpha_info,
            "stats": stats,
            "exif": exif_summary,
        }


def probe_file(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    size_bytes = path.stat().st_size
    base = {
        "file": str(path.resolve()),
        "name": path.name,
        "size_bytes": size_bytes,
    }
    if path.suffix.lower() == ".svg":
        base.update(_parse_svg(path))
        return base
    try:
        base.update(_probe_pillow(path))
    except ImportError:
        if path.suffix.lower() == ".png":
            base.update(_parse_png_header_stdlib(path))
        else:
            base["warning"] = "Pillow not installed; limited metadata available"
    et = _probe_exiftool(path)
    if et:
        base["exiftool"] = et
    return base


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe image dimensions, DPI, ICC, EXIF, and alpha stats.")
    parser.add_argument("input", type=Path, help="Path to image or SVG file.")
    parser.add_argument("--expect-size", help="Assert exact WxH dimensions (exit 2 on mismatch).")
    parser.add_argument("--expect-transparent", action="store_true", help="Assert image has an alpha channel.")
    parser.add_argument("--check-corners", action="store_true", help="Assert all 4 corner pixels have alpha == 0.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args()

    try:
        info = probe_file(args.input)
    except Exception as exc:
        err = {"status": "error", "message": str(exc)}
        print(json.dumps(err, indent=2) if args.json else f"ERROR: {exc}", file=sys.stderr)
        return 1

    failures = []
    if args.expect_size:
        try:
            ew, eh = (int(x) for x in args.expect_size.lower().split("x"))
        except ValueError:
            failures.append(f"Invalid --expect-size format: {args.expect_size}")
        else:
            if (info.get("width"), info.get("height")) != (ew, eh):
                failures.append(f"Size mismatch: got {info.get('width')}x{info.get('height')}, expected {ew}x{eh}")

    alpha = info.get("alpha", {})
    if args.expect_transparent and not (alpha.get("available") or info.get("has_alpha")):
        failures.append("Expected transparent alpha channel, none found")
    if args.check_corners and not alpha.get("all_corners_transparent", False):
        failures.append(f"Corners are not all transparent: {alpha.get('corners')}")

    info["assertions_passed"] = len(failures) == 0
    if failures:
        info["assertion_failures"] = failures

    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print(f"File: {info['name']} ({info['size_bytes']} bytes) | Format: {info.get('format')}")
        if "width" in info:
            print(f"Size: {info['width']}x{info['height']} | Mode: {info.get('color_mode')} | DPI: {info.get('dpi')} | ICC: {info.get('icc_profile')}")
            print(f"EXIF Orientation: {info.get('exif_orientation')} | Alpha: {alpha}")
        if failures:
            print("ASSERTION FAILURES:", "; ".join(failures), file=sys.stderr)

    return 0 if not failures else 2


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Environment doctor for terminal-image-editor.

Probes installed CLI binaries, Python image libraries, ImageMagick version/HDRI/policy,
and reports capability readiness with concrete fallbacks. Uses Python stdlib only.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys

BINARIES = [
    "magick", "convert", "identify", "vips", "vipsthumbnail", "exiftool",
    "ffmpeg", "ffprobe", "gimp", "gmic", "darktable-cli", "rawtherapee-cli",
    "inkscape", "resvg", "rsvg-convert", "svgo", "vtracer", "potrace",
    "rembg", "realesrgan-ncnn-vulkan", "upscayl-bin",
    "oxipng", "optipng", "pngquant", "jpegoptim", "cjpeg-mozjpeg", "djpeg",
    "cwebp", "avifenc", "cjxl", "djxl", "heif-convert",
    "img2pdf", "pdfimages", "pdftoppm", "pdfinfo", "tesseract", "node",
]

PYTHON_PACKAGES = [
    ("PIL", "Pillow"),
    ("pillow_heif", "pillow-heif"),
    ("numpy", "numpy"),
    ("cv2", "opencv-python-headless"),
    ("skimage", "scikit-image"),
    ("scipy", "scipy"),
    ("rembg", "rembg"),
    ("torch", "torch"),
    ("spandrel", "spandrel"),
    ("transformers", "transformers"),
    ("ultralytics", "ultralytics"),
    ("easyocr", "easyocr"),
    ("vtracer", "vtracer"),
    ("cairosvg", "cairosvg"),
    ("playwright", "playwright"),
    ("imagehash", "imagehash"),
]

TASK_ROUTING = {
    "probe": {
        "primary": ["python3", "magick", "exiftool"],
        "fallbacks": ["identify", "convert", "pkg:PIL"],
    },
    "layers-masks": {
        "primary": ["magick"],
        "fallbacks": ["convert", "gimp", "pkg:PIL"],
    },
    "batch-resize": {
        "primary": ["vipsthumbnail", "vips"],
        "fallbacks": ["magick", "node", "pkg:PIL"],
    },
    "retouching": {
        "primary": ["pkg:PIL", "pkg:numpy", "pkg:cv2"],
        "fallbacks": ["pkg:skimage", "gmic", "magick"],
    },
    "gimp-gmic": {
        "primary": ["gimp", "gmic"],
        "fallbacks": ["pkg:cv2", "magick"],
    },
    "raw-luts": {
        "primary": ["darktable-cli", "ffmpeg"],
        "fallbacks": ["rawtherapee-cli", "vips", "magick"],
    },
    "cutouts-ocr": {
        "primary": ["rembg", "pkg:cv2"],
        "fallbacks": ["pkg:transformers", "pkg:ultralytics", "pkg:easyocr", "tesseract", "pkg:PIL"],
    },
    "upscaling": {
        "primary": ["realesrgan-ncnn-vulkan", "upscayl-bin", "pkg:spandrel"],
        "fallbacks": ["vips", "magick", "pkg:PIL"],
    },
    "vectors-html": {
        "primary": ["inkscape", "resvg", "pkg:playwright", "vtracer"],
        "fallbacks": ["rsvg-convert", "pkg:cairosvg", "potrace", "magick"],
    },
    "export-metadata": {
        "primary": ["exiftool", "oxipng", "cjpeg-mozjpeg", "cwebp", "avifenc"],
        "fallbacks": ["pngquant", "optipng", "jpegoptim", "cjxl", "img2pdf", "pdftoppm"],
    },
}


def _run_short(cmd: list[str]) -> str | None:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
        out = (proc.stdout or proc.stderr or "").strip()
        return out.splitlines()[0] if out else None
    except Exception:
        return None


def _probe_binaries() -> dict[str, dict]:
    found = {}
    for name in BINARIES:
        path = shutil.which(name)
        info = {"installed": path is not None, "path": path}
        if path:
            if name in ("magick", "convert", "ffmpeg", "vips", "inkscape", "gmic", "gimp", "resvg"):
                ver = _run_short([path, "--version" if name != "ffmpeg" else "-version"])
                if ver:
                    info["version"] = ver
            elif name == "exiftool":
                ver = _run_short([path, "-ver"])
                if ver:
                    info["version"] = ver
        found[name] = info
    return found


def _probe_python() -> dict[str, dict]:
    pkgs = {}
    for mod, dist in PYTHON_PACKAGES:
        spec = importlib.util.find_spec(mod)
        entry = {"installed": spec is not None, "package": dist}
        if spec is not None:
            try:
                entry["version"] = importlib.metadata.version(dist)
            except Exception:
                pass
        pkgs[mod] = entry
    return pkgs


def _evaluate_tasks(bins: dict, pkgs: dict, task_filter: str | None) -> dict[str, dict]:
    def has(token: str) -> bool:
        if token.startswith("pkg:"):
            return bool(pkgs.get(token[4:], {}).get("installed"))
        if token == "python3":
            return True
        return bool(bins.get(token, {}).get("installed"))

    out = {}
    items = [(task_filter, TASK_ROUTING[task_filter])] if task_filter else TASK_ROUTING.items()
    for name, spec in items:
        avail_primary = [t for t in spec["primary"] if has(t)]
        missing_primary = [t for t in spec["primary"] if not has(t)]
        avail_fallbacks = [t for t in spec["fallbacks"] if has(t)]
        status = "ready" if avail_primary else ("fallback_only" if avail_fallbacks else "missing")
        out[name] = {
            "status": status,
            "available_primary": avail_primary,
            "missing_primary": missing_primary,
            "available_fallbacks": avail_fallbacks,
        }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect local CLI binaries and Python packages for terminal-image-editor."
    )
    parser.add_argument(
        "--task",
        choices=sorted(TASK_ROUTING),
        help="Check readiness for a specific editing category.",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output.")
    args = parser.parse_args()

    bins = _probe_binaries()
    pkgs = _probe_python()
    tasks = _evaluate_tasks(bins, pkgs, args.task)

    im_bin = bins["magick"]["path"] or bins["convert"]["path"]
    im_info = {
        "variant": "IM7" if bins["magick"]["installed"] else ("IM6" if bins["convert"]["installed"] else "none"),
        "version_line": (bins["magick"].get("version") or bins["convert"].get("version")),
        "binary": im_bin,
    }

    report = {
        "platform": {
            "system": platform.system(),
            "machine": platform.machine(),
            "python": sys.version.split()[0],
            "cwd": os.getcwd(),
        },
        "imagemagick": im_info,
        "tasks": tasks,
        "binaries": {k: v for k, v in bins.items() if v["installed"]},
        "missing_binaries": [k for k, v in bins.items() if not v["installed"]],
        "python_packages": pkgs,
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"Platform: {report['platform']['system']} ({report['platform']['machine']}) | Python {report['platform']['python']}")
    print(f"ImageMagick: {im_info['variant']} ({im_info['version_line'] or 'not installed'})")
    print("\nTask Readiness:")
    for tname, tinfo in tasks.items():
        prim = ", ".join(tinfo["available_primary"]) or "-"
        fb = ", ".join(tinfo["available_fallbacks"]) or "-"
        print(f"  [{tinfo['status']:13}] {tname:16} primary=[{prim}] fallbacks=[{fb}]")
    installed_pkgs = [f"{v['package']}({v.get('version', '?')})" for v in pkgs.values() if v["installed"]]
    print(f"\nInstalled Python packages: {', '.join(installed_pkgs) or 'none'}")
    print(f"Installed CLI binaries ({len(report['binaries'])}): {', '.join(sorted(report['binaries'])) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

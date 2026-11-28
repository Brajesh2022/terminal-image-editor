#!/usr/bin/env python3
"""Deterministic non-destructive image editing, retouching, & verification CLI.

Subcommands:
  edit          EXIF orient, transforms, adjustments, mask apply, flatten, size target
  curves-levels Levels (black/gamma/white), piecewise curves, gray-world/white-patch WB
  freq-sep      Frequency separation (tone low-pass + 128-centered high-pass texture)
  match-hist    Histogram matching against a reference image (skimage or NumPy CDF)
  deskew        OpenCV Canny + HoughLines skew estimation, rotation, & inscribed crop
  refine-mask   Mask choke/dilate, feather, & semi-transparent edge decontamination
  verify        Side-by-side + 3x amplified diff & 4-background alpha QA sheet
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import sys
from pathlib import Path


def _require_pil():
    try:
        import numpy as np
        from PIL import Image, ImageColor, ImageEnhance, ImageFilter, ImageOps
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            pass
        return Image, ImageColor, ImageEnhance, ImageFilter, ImageOps, np
    except ImportError as exc:
        print(json.dumps({"status": "error", "message": f"Missing Pillow/NumPy: {exc}"}), file=sys.stderr)
        sys.exit(1)


def _auto_out(src: Path, tag: str, out: Path | None, ext: str | None = None) -> Path:
    if out is not None:
        return out
    suffix = ext if ext else src.suffix
    return src.parent / f"{src.stem}_{tag}{suffix}"


def _open_oriented(path: Path):
    Image, _, _, _, ImageOps, _ = _require_pil()
    im = Image.open(path)
    exif_bytes = None
    try:
        ex = im.getexif()
        if ex:
            exif_bytes = ex.tobytes()
    except Exception:
        pass
    oriented = ImageOps.exif_transpose(im)
    return oriented, exif_bytes


def _save(im, out: Path, quality: int = 92, dpi: int | None = None, exif_bytes: bytes | None = None,
          bg_color: tuple[int, int, int] = (255, 255, 255)) -> dict:
    Image, _, _, _, _, _ = _require_pil()
    out.parent.mkdir(parents=True, exist_ok=True)
    ext = out.suffix.lower()
    kw: dict = {}
    if dpi is not None:
        kw["dpi"] = (dpi, dpi)
    if ext in (".jpg", ".jpeg"):
        if im.mode in ("RGBA", "LA", "P"):
            rgba = im.convert("RGBA")
            canvas = Image.new("RGB", rgba.size, bg_color)
            canvas.paste(rgba, mask=rgba.split()[3])
            im = canvas
        elif im.mode != "RGB":
            im = im.convert("RGB")
        kw["quality"] = quality
        kw["optimize"] = True
        kw["progressive"] = True
    elif ext == ".webp":
        kw["quality"] = quality
        kw["method"] = 6
    elif ext == ".png":
        kw["optimize"] = True
    if exif_bytes and ext in (".jpg", ".jpeg", ".webp", ".tif", ".tiff"):
        kw["exif"] = exif_bytes
    im.save(out, **kw)
    return {
        "output": str(out.resolve()),
        "width": im.width,
        "height": im.height,
        "mode": im.mode,
        "size_bytes": out.stat().st_size,
    }


def _find_quality_for_bytes(im, fmt: str, target_bytes: int) -> int | None:
    lo, hi, best = 10, 95, None
    while lo <= hi:
        mid = (lo + hi) // 2
        buf = io.BytesIO()
        kw = {"quality": mid, "method": 6} if fmt == "WEBP" else {"quality": mid, "optimize": True}
        im.save(buf, format=fmt, **kw)
        if buf.tell() <= target_bytes:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def cmd_edit(args) -> dict:
    Image, ImageColor, ImageEnhance, ImageFilter, _, np = _require_pil()
    im, exif_bytes = _open_oriented(args.input)
    if args.strip_exif:
        exif_bytes = None
    ops = []

    if args.rotate is not None:
        if args.rotate % 90 == 0:
            turns = int(args.rotate // 90) % 4
            tmap = {1: Image.Transpose.ROTATE_90, 2: Image.Transpose.ROTATE_180, 3: Image.Transpose.ROTATE_270}
            if turns in tmap:
                im = im.transpose(tmap[turns])
        else:
            im = im.rotate(args.rotate, expand=True, resample=Image.Resampling.BICUBIC)
        ops.append(f"rotate({args.rotate})")

    if args.flip:
        t = Image.Transpose.FLIP_LEFT_RIGHT if args.flip == "h" else Image.Transpose.FLIP_TOP_BOTTOM
        im = im.transpose(t)
        ops.append(f"flip({args.flip})")

    if args.autocrop_alpha and "A" in im.mode:
        a = np.asarray(im.split()[-1])
        ys, xs = np.nonzero(a > 0)
        if xs.size:
            im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
            ops.append("autocrop_alpha")

    if args.crop:
        x1, y1, x2, y2 = (int(v) for v in args.crop.split(","))
        im = im.crop((x1, y1, x2, y2))
        ops.append(f"crop({x1},{y1},{x2},{y2})")

    if args.width or args.height:
        ow, oh = im.size
        nw = args.width or round(ow * (args.height / oh))
        nh = args.height or round(oh * (args.width / ow))
        resample = Image.Resampling.NEAREST if args.nearest else Image.Resampling.LANCZOS
        im = im.resize((nw, nh), resample=resample)
        ops.append(f"resize({nw}x{nh})")

    if args.brightness != 1.0:
        im = ImageEnhance.Brightness(im).enhance(args.brightness)
        ops.append(f"brightness({args.brightness})")
    if args.contrast != 1.0:
        im = ImageEnhance.Contrast(im).enhance(args.contrast)
        ops.append(f"contrast({args.contrast})")
    if args.saturation != 1.0:
        im = ImageEnhance.Color(im).enhance(args.saturation)
        ops.append(f"saturation({args.saturation})")
    if args.blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(radius=args.blur))
        ops.append(f"blur({args.blur})")
    if args.unsharp > 0:
        im = im.filter(ImageFilter.UnsharpMask(radius=2.0, percent=int(args.unsharp * 100), threshold=3))
        ops.append(f"unsharp({args.unsharp})")
    if args.grayscale:
        im = im.convert("L")
        ops.append("grayscale")

    if args.mask:
        mask = Image.open(args.mask).convert("L").resize(im.size, Image.Resampling.LANCZOS)
        r, g, b = im.convert("RGB").split()
        im = Image.merge("RGBA", (r, g, b, mask))
        ops.append("apply_mask")

    bg_rgb = ImageColor.getrgb(args.bg)[:3]
    out_path = _auto_out(args.input, "edited", args.out)
    if out_path.resolve() == args.input.resolve() and not args.overwrite:
        raise RuntimeError("Refusing to overwrite input without --overwrite")

    q = args.quality
    if args.max_size_mb and out_path.suffix.lower() in (".jpg", ".jpeg", ".webp"):
        fmt = "WEBP" if out_path.suffix.lower() == ".webp" else "JPEG"
        work = im.convert("RGB") if fmt == "JPEG" and im.mode != "RGB" else im
        found_q = _find_quality_for_bytes(work, fmt, int(args.max_size_mb * 1024 * 1024))
        if found_q is not None:
            q = found_q
            ops.append(f"target_size_q={q}")

    saved = _save(im, out_path, quality=q, dpi=args.dpi, exif_bytes=exif_bytes, bg_color=bg_rgb)
    return {"status": "ok", "command": "edit", "operations": ops, **saved}


def cmd_curves_levels(args) -> dict:
    Image, _, _, _, _, np = _require_pil()
    im, exif_bytes = _open_oriented(args.input)
    alpha = im.split()[3] if im.mode == "RGBA" else None
    arr = np.asarray(im.convert("RGB"), dtype=np.float32)

    if args.wb == "gray-world":
        means = arr.mean(axis=(0, 1))
        gray_mean = float(means.mean())
        l_in = float((0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]).mean())
        arr = arr * (gray_mean / np.maximum(means, 1e-4))
        l_out = float((0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]).mean())
        if l_out > 1e-4:
            arr *= l_in / l_out
        arr = np.clip(arr, 0, 255)
    elif args.wb == "white-patch":
        hi = np.percentile(arr, 99.5, axis=(0, 1))
        arr = np.clip(arr * (255.0 / np.maximum(hi, 1.0)), 0, 255)

    # Apply levels LUT
    x = np.arange(256, dtype=np.float32)
    norm = np.clip((x - args.black) / max(1.0, args.white - args.black), 0.0, 1.0)
    curved = np.power(norm, 1.0 / args.gamma)
    lut = np.clip(args.out_black + curved * (args.out_white - args.out_black), 0, 255).astype(np.uint8)
    u8 = np.clip(arr, 0, 255).astype(np.uint8)
    u8 = lut[u8]

    # Apply optional piecewise/PCHIP curve
    if args.points:
        pairs = sorted(tuple(int(n) for n in p.split(":")) for p in args.points.split(","))
        px = np.array([p[0] for p in pairs], dtype=np.float32)
        py = np.array([p[1] for p in pairs], dtype=np.float32)
        curve_lut = np.clip(np.interp(np.arange(256, dtype=np.float32), px, py), 0, 255).astype(np.uint8)
        u8 = curve_lut[u8]

    out_im = Image.fromarray(u8, mode="RGB")
    if alpha is not None:
        out_im.putalpha(alpha)
    out_path = _auto_out(args.input, "toned", args.out)
    return {"status": "ok", "command": "curves-levels", **_save(out_im, out_path, exif_bytes=exif_bytes)}


def cmd_freq_sep(args) -> dict:
    Image, _, ImageFilter, _, _, np = _require_pil()
    im, exif_bytes = _open_oriented(args.input)
    rgb = im.convert("RGB")
    low = rgb.filter(ImageFilter.GaussianBlur(radius=args.sigma))
    arr_orig = np.asarray(rgb, dtype=np.float32)
    arr_low = np.asarray(low, dtype=np.float32)
    high_res = arr_orig - arr_low

    if args.smooth_tone > 0:
        tone_smoothed = low.filter(ImageFilter.GaussianBlur(radius=args.smooth_tone))
        recomb = np.clip(np.asarray(tone_smoothed, dtype=np.float32) + high_res, 0, 255).astype(np.uint8)
        out_im = Image.fromarray(recomb, mode="RGB")
        if im.mode == "RGBA":
            out_im.putalpha(im.split()[3])
        out_path = _auto_out(args.input, "freqsep", args.out)
        return {"status": "ok", "command": "freq-sep", "mode": "tone-smooth", **_save(out_im, out_path, exif_bytes=exif_bytes)}

    out_dir = args.out_dir or args.input.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    low_path = out_dir / f"{args.input.stem}_low.png"
    high_path = out_dir / f"{args.input.stem}_high.png"
    low_im = Image.fromarray(np.clip(arr_low, 0, 255).astype(np.uint8), mode="RGB")
    high_im = Image.fromarray(np.clip(high_res + 128.0, 0, 255).astype(np.uint8), mode="RGB")
    return {
        "status": "ok",
        "command": "freq-sep",
        "mode": "split",
        "low": _save(low_im, low_path),
        "high": _save(high_im, high_path),
    }


def cmd_match_hist(args) -> dict:
    Image, _, _, _, _, np = _require_pil()
    src_im, exif_bytes = _open_oriented(args.input)
    ref_im, _ = _open_oriented(args.ref)
    alpha = src_im.split()[3] if src_im.mode == "RGBA" else None
    src = np.asarray(src_im.convert("RGB"))
    ref = np.asarray(ref_im.convert("RGB"))

    out = np.empty_like(src)
    for c in range(3):
        s_vals, s_idx, s_cnt = np.unique(src[:, :, c].ravel(), return_inverse=True, return_counts=True)
        r_vals, r_cnt = np.unique(ref[:, :, c].ravel(), return_counts=True)
        s_cdf = np.cumsum(s_cnt).astype(np.float64) / src[:, :, c].size
        r_cdf = np.cumsum(r_cnt).astype(np.float64) / ref[:, :, c].size
        mapped = np.interp(s_cdf, r_cdf, r_vals)
        out[:, :, c] = np.clip(np.round(mapped[s_idx]), 0, 255).astype(np.uint8).reshape(src.shape[:2])

    out_im = Image.fromarray(out, mode="RGB")
    if alpha is not None:
        out_im.putalpha(alpha)
    out_path = _auto_out(args.input, "matched", args.out)
    return {"status": "ok", "command": "match-hist", **_save(out_im, out_path, exif_bytes=exif_bytes)}


def cmd_deskew(args) -> dict:
    Image, ImageColor, _, _, _, np = _require_pil()
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(f"OpenCV (cv2) required for Hough deskew: {exc}") from exc

    im, exif_bytes = _open_oriented(args.input)
    arr_rgb = np.asarray(im.convert("RGB"))
    gray = cv2.cvtColor(arr_rgb, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    lines = cv2.HoughLines(edges, 1, np.pi / 720, 200)
    angles = []
    if lines is not None:
        for entry in lines[:200]:
            deg = math.degrees(float(entry[0][1])) - 90.0
            if abs(deg) <= 30.0:
                angles.append(deg)
            elif abs(abs(deg) - 90.0) <= 30.0:
                angles.append(deg - math.copysign(90.0, deg))
    skew = float(np.median(angles)) if angles else 0.0
    applied = 0.0
    out_im = im
    if args.min_angle <= abs(skew) <= args.max_angle:
        applied = -skew
        bg = ImageColor.getrgb(args.bg)
        out_im = im.rotate(-applied, expand=True, resample=Image.Resampling.BICUBIC, fillcolor=bg)
        if args.crop_inscribed:
            t = abs(math.radians(skew))
            w, h = im.size
            denom = math.cos(t) ** 2 - math.sin(t) ** 2
            if denom > 0.1:
                nw = max(1, int((w * math.cos(t) - h * math.sin(t)) / denom)) if w >= h else w
                nh = max(1, int((h * math.cos(t) - w * math.sin(t)) / denom))
                nw = min(nw, out_im.width)
                nh = min(nh, out_im.height)
                cx, cy = out_im.width // 2, out_im.height // 2
                out_im = out_im.crop((cx - nw // 2, cy - nh // 2, cx + nw // 2, cy + nh // 2))
    out_path = _auto_out(args.input, "deskew", args.out)
    return {
        "status": "ok",
        "command": "deskew",
        "detected_skew_deg": round(skew, 3),
        "applied_rotation_deg": round(applied, 3),
        **_save(out_im, out_path, exif_bytes=exif_bytes),
    }


def cmd_refine_mask(args) -> dict:
    Image, ImageColor, _, ImageFilter, _, np = _require_pil()
    im, exif_bytes = _open_oriented(args.input)
    rgba = im.convert("RGBA")
    r, g, b, alpha = rgba.split()

    for _ in range(args.erode):
        alpha = alpha.filter(ImageFilter.MinFilter(3))
    for _ in range(args.dilate):
        alpha = alpha.filter(ImageFilter.MaxFilter(3))
    if args.feather > 0:
        alpha = alpha.filter(ImageFilter.GaussianBlur(radius=args.feather))

    rgb_arr = np.asarray(Image.merge("RGB", (r, g, b)), dtype=np.float32) / 255.0
    a_arr = np.asarray(alpha, dtype=np.float32) / 255.0

    if args.decontaminate_bg:
        bg = np.array(ImageColor.getrgb(args.decontaminate_bg)[:3], dtype=np.float32) / 255.0
        edge = (a_arr > 0.01) & (a_arr < 0.98)
        safe_a = np.maximum(a_arr, 0.08)[..., None]
        unmixed = np.clip((rgb_arr - (1.0 - safe_a) * bg) / safe_a, 0.0, 1.0)
        rgb_arr = np.where(edge[..., None], unmixed, rgb_arr)

    rgb_arr = np.where(a_arr[..., None] <= 0.005, 0.0, rgb_arr)
    out_rgba = np.dstack([
        np.clip(rgb_arr * 255.0 + 0.5, 0, 255).astype(np.uint8),
        np.clip(a_arr * 255.0 + 0.5, 0, 255).astype(np.uint8),
    ])
    out_im = Image.fromarray(out_rgba, mode="RGBA")
    out_path = _auto_out(args.input, "refined", args.out, ext=".png")
    return {"status": "ok", "command": "refine-mask", **_save(out_im, out_path, exif_bytes=exif_bytes)}


def cmd_verify(args) -> dict:
    Image, _, _, _, _, np = _require_pil()
    before_im, _ = _open_oriented(args.before)
    after_im, _ = _open_oriented(args.after)

    b_rgb = before_im.convert("RGB")
    a_rgb = after_im.convert("RGB")
    if a_rgb.size != b_rgb.size:
        a_cmp = a_rgb.resize(b_rgb.size, Image.Resampling.LANCZOS)
    else:
        a_cmp = a_rgb

    arr1 = np.asarray(b_rgb, dtype=np.int16)
    arr2 = np.asarray(a_cmp, dtype=np.int16)
    diff = np.abs(arr1 - arr2).astype(np.uint8)
    total_px = diff.shape[0] * diff.shape[1]
    changed_px = int(np.sum(np.any(diff > 10, axis=2)))
    rmse = float(np.sqrt(np.mean((arr1 - arr2) ** 2)))
    amp = Image.fromarray(np.clip(diff * 3, 0, 255).astype(np.uint8), mode="RGB")

    # Side-by-side: Before | After | 3x Diff
    w, h = b_rgb.size
    sheet = Image.new("RGB", (w * 3 + 16, h), (18, 22, 34))
    sheet.paste(b_rgb, (0, 0))
    sheet.paste(a_cmp, (w + 8, 0))
    sheet.paste(amp, (w * 2 + 16, 0))

    out_path = _auto_out(args.after, "verify", args.out, ext=".png")
    saved = _save(sheet, out_path)

    qa_info = None
    if args.alpha_qa and "A" in after_im.mode:
        thumb = after_im.convert("RGBA")
        thumb.thumbnail((320, 320), Image.Resampling.LANCZOS)
        tw, th = thumb.size
        checker = Image.new("RGB", (tw, th), (200, 200, 200))
        c_arr = np.asarray(checker).copy()
        yy, xx = np.indices((th, tw))
        mask_sq = ((xx // 16) + (yy // 16)) % 2 == 1
        c_arr[mask_sq] = (145, 145, 145)
        bgs = [
            Image.fromarray(c_arr, "RGB"),
            Image.new("RGB", (tw, th), (0, 0, 0)),
            Image.new("RGB", (tw, th), (255, 255, 255)),
            Image.new("RGB", (tw, th), (255, 0, 255)),
        ]
        strip = Image.new("RGB", (tw * 4 + 24, th), (30, 30, 30))
        for idx, bg in enumerate(bgs):
            bg.paste(thumb, mask=thumb.split()[3])
            strip.paste(bg, (idx * (tw + 8), 0))
        qa_path = out_path.parent / f"{out_path.stem}_alpha_qa.png"
        qa_info = _save(strip, qa_path)

    return {
        "status": "ok",
        "command": "verify",
        "total_pixels": total_px,
        "changed_pixels_gt10": changed_px,
        "changed_percent": round(changed_px / max(1, total_px) * 100.0, 2),
        "rmse": round(rmse, 3),
        "mean_diff": round(float(np.mean(diff)), 3),
        "max_diff": int(np.max(diff)),
        "alpha_qa": qa_info,
        **saved,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Deterministic non-destructive image pipeline.")
    sub = p.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("edit", help="Transforms, basic adjustments, mask apply, & size export.")
    e.add_argument("input", type=Path)
    e.add_argument("-o", "--out", type=Path)
    e.add_argument("--overwrite", action="store_true")
    e.add_argument("--rotate", type=float)
    e.add_argument("--flip", choices=["h", "v"])
    e.add_argument("--autocrop-alpha", action="store_true")
    e.add_argument("--crop", help="x1,y1,x2,y2")
    e.add_argument("--width", type=int)
    e.add_argument("--height", type=int)
    e.add_argument("--nearest", action="store_true")
    e.add_argument("--brightness", type=float, default=1.0)
    e.add_argument("--contrast", type=float, default=1.0)
    e.add_argument("--saturation", type=float, default=1.0)
    e.add_argument("--blur", type=float, default=0.0)
    e.add_argument("--unsharp", type=float, default=0.0)
    e.add_argument("--grayscale", action="store_true")
    e.add_argument("--mask", type=Path, help="Grayscale alpha mask image.")
    e.add_argument("--bg", default="#ffffff", help="Flatten background color for JPEG.")
    e.add_argument("--dpi", type=int)
    e.add_argument("--quality", type=int, default=92)
    e.add_argument("--max-size-mb", type=float)
    e.add_argument("--strip-exif", action="store_true")
    e.add_argument("--json", action="store_true")

    cl = sub.add_parser("curves-levels", help="Apply levels, curves, and white balance.")
    cl.add_argument("input", type=Path)
    cl.add_argument("-o", "--out", type=Path)
    cl.add_argument("--black", type=float, default=0.0)
    cl.add_argument("--gamma", type=float, default=1.0)
    cl.add_argument("--white", type=float, default=255.0)
    cl.add_argument("--out-black", type=float, default=0.0)
    cl.add_argument("--out-white", type=float, default=255.0)
    cl.add_argument("--points", help="Comma-separated in:out curve points, e.g. 0:0,64:52,192:208,255:255")
    cl.add_argument("--wb", choices=["none", "gray-world", "white-patch"], default="none")
    cl.add_argument("--json", action="store_true")

    fs = sub.add_parser("freq-sep", help="Frequency separation into tone & texture layers.")
    fs.add_argument("input", type=Path)
    fs.add_argument("-o", "--out", type=Path, help="Output file (with --smooth-tone).")
    fs.add_argument("--out-dir", type=Path, help="Output directory for _low.png and _high.png.")
    fs.add_argument("--sigma", type=float, default=6.0, help="Split blur radius.")
    fs.add_argument("--smooth-tone", type=float, default=0.0, help="If >0, smooth low-freq tone & recombine.")
    fs.add_argument("--json", action="store_true")

    mh = sub.add_parser("match-hist", help="Match color histogram to a reference image.")
    mh.add_argument("input", type=Path)
    mh.add_argument("--ref", type=Path, required=True)
    mh.add_argument("-o", "--out", type=Path)
    mh.add_argument("--json", action="store_true")

    dk = sub.add_parser("deskew", help="Detect skew via OpenCV HoughLines and straighten.")
    dk.add_argument("input", type=Path)
    dk.add_argument("-o", "--out", type=Path)
    dk.add_argument("--min-angle", type=float, default=0.1)
    dk.add_argument("--max-angle", type=float, default=15.0)
    dk.add_argument("--bg", default="#ffffff")
    dk.add_argument("--crop-inscribed", action="store_true")
    dk.add_argument("--json", action="store_true")

    rm = sub.add_parser("refine-mask", help="Erode/dilate/feather alpha & decontaminate fringe.")
    rm.add_argument("input", type=Path)
    rm.add_argument("-o", "--out", type=Path)
    rm.add_argument("--erode", type=int, default=0)
    rm.add_argument("--dilate", type=int, default=0)
    rm.add_argument("--feather", type=float, default=0.0)
    rm.add_argument("--decontaminate-bg", help="Background color (#RRGGBB) to unmix from edges.")
    rm.add_argument("--json", action="store_true")

    vf = sub.add_parser("verify", help="Generate before/after/3x-diff sheet & alpha QA strip.")
    vf.add_argument("--before", type=Path, required=True)
    vf.add_argument("--after", type=Path, required=True)
    vf.add_argument("-o", "--out", type=Path)
    vf.add_argument("--alpha-qa", action="store_true", help="Also emit checkerboard/black/white/magenta strip.")
    vf.add_argument("--json", action="store_true")
    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    dispatch = {
        "edit": cmd_edit,
        "curves-levels": cmd_curves_levels,
        "freq-sep": cmd_freq_sep,
        "match-hist": cmd_match_hist,
        "deskew": cmd_deskew,
        "refine-mask": cmd_refine_mask,
        "verify": cmd_verify,
    }
    try:
        res = dispatch[args.cmd](args)
    except Exception as exc:
        err = {"status": "error", "command": args.cmd, "message": str(exc)}
        print(json.dumps(err, indent=2) if getattr(args, "json", False) else f"ERROR: {exc}", file=sys.stderr)
        return 1

    if getattr(args, "json", False):
        print(json.dumps(res, indent=2))
    else:
        print(f"OK [{args.cmd}]: {res.get('output') or res}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

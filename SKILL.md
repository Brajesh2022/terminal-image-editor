---
name: terminal-image-editor
description: "Edit, composite, retouch, inspect, color-grade, cut out, upscale, vectorize, and export images via local CLI tools (ImageMagick 7, Python Pillow/NumPy/OpenCV/scikit-image, libvips/sharp, GIMP, G'MIC, darktable-cli, FFmpeg, rembg, Real-ESRGAN, Inkscape, resvg, vtracer, Playwright, ExifTool) without Photoshop or paid cloud APIs — plus optional, permission-gated AI + Terminal Hybrid compositing and Candid Photo Rescue (preserving 100% real faces/proportions and everyday smartphone realism). Use whenever a task involves photo retouching, layer compositing, Photoshop blend modes, alpha masks, background/bystander removal, candid photo rescue, face/half-body locking, frequency separation, curves/levels, LUT color grading, RAW development, OCR/object-grounded selections, perspective/lens correction, print DPI upscaling, crisp typography/CSS compositing, sprite slicing, or batch format optimization."
license: MIT
compatibility: "Requires local CLI image tools (ImageMagick 7/6, Python 3 with Pillow/NumPy, ExifTool, and task-specific tools such as OpenCV, scikit-image, libvips, sharp, GIMP, G'MIC, darktable-cli, FFmpeg, rembg, Real-ESRGAN, Inkscape, resvg, vtracer, or Playwright). Optional AI image generation/editing tools may be used only with explicit user permission."
---

# Terminal Image Editor

Execute deterministic, Photoshop-grade image editing through local CLI engines. This skill specifies technical mechanics, tool routing, pipeline ordering, and verification gates—never unrequested aesthetic flair.

## 1. Non-Destructive Layer & Workspace Protocol

Never overwrite original inputs. Stage all work inside an isolated temp/working directory (e.g. `work_XXXXXX/`) and keep source files read-only:
- Save numbered intermediate raster layers (`work/01_oriented.png`, `work/02_base.miff`, `work/03_mask.png`, `work/04_composite.png`) so any stage can be re-run or inspected without re-decoding from lossy sources.
- Prefer lossless 8/16-bit intermediates (`PNG`, `MIFF`, `TIFF`, or `EXR` for HDRI math) between steps; encode to lossy delivery formats (`JPEG`, `WebP`, `AVIF`) only at final export.
- In `ImageMagick`, use `-write mpr:reg` for in-memory layer reuse within one command and `+clone` / `\( ... \)` stacks to isolate per-layer transforms.

## 2. Deterministic Pipeline Order

Run operations in this sequence to prevent compounding color, geometry, and resampling artifacts:

1. **Doctor & Probe First** — Run `scripts/doctor.py` if tool availability is unknown, then always inspect inputs via `scripts/probe_image.py <file> --json` (or `magick identify -verbose` + `exiftool -j`) before choosing commands.
2. **EXIF Orient & Source Decode** — Bake EXIF orientation into pixel coordinates (`magick -auto-orient` or `PIL.ImageOps.exif_transpose`) *before* reading `WxH` or computing crop/mask coordinates. Decode RAW (`.cr2`, `.nef`, `.arw`, `.dng`) via `darktable-cli` to 16-bit TIFF first.
3. **Geometry & Raster Super-Resolution** — Deskew, perspective-rectify, lens-undistort, crop (`+repage`), and **upscale raster bases first** (`Real-ESRGAN` / `vips`). Never upscale a base *after* compositing sharp text or vectors.
4. **Global Color & Tone** — Convert/normalize ICC profile (`sRGB` or target), apply white balance *before* tone curves/levels (not order-equivalent), and do linear-light math where physically required.
5. **Local Retouch, Cutouts & Selections** — Run grounded detection/OCR (`find`/`detect`/`ocr`) before local edits; compute/refine alpha masks, frequency separation, healing/inpainting, and edge color decontamination.
6. **Compositing & Crisp Overlays** — Composite layers with blend modes/masks; render sharp typography, gradients, shadows, `mix-blend-mode`, or `backdrop-filter` via `Inkscape`/`resvg`/headless `Playwright` (`scripts/render_html_asset.py`) on top of the final-sized raster base.
7. **Final Resize & Output Sharpen** — Downscale in linear light (`-colorspace RGB -resize ... -colorspace sRGB`) or sigmoidal space; apply output unsharp mask at target pixel dimensions.
8. **Alpha Handling, Metadata & Export** — Flatten alpha onto an explicit background (`-background "#ffffff" -alpha remove -alpha off`) before saving JPEG; preserve or selectively scrub metadata with `exiftool`; run lossless/lossy encoders (`oxipng`, `cjpeg-mozjpeg`, `cwebp`, `avifenc`, `cjxl`).
9. **Visual Verification** — Visually inspect output and diff/matte checks before finishing.

## 3. Probe-First Checklist

Run before every edit:
```bash
python3 scripts/probe_image.py input.jpg --json
# Or directly:
magick identify -format '%f|%m|%wx%h|%z-bit|%[colorspace]|%[channels]|%[opaque]|%x x %y|%[orientation]\n' input.jpg
exiftool -j -G1 -ColorSpace -ICCProfileName -Orientation -ImageWidth -ImageHeight input.jpg
```
Verify: true oriented pixel dimensions, DPI/density, bit depth (`8`/`16`/`32`), colorspace & ICC profile (do not double-apply source profiles), alpha presence + corner alpha, and frame count (`%n` for GIF/WebP/TIFF).

## 4. Tool-Routing Decision Matrix

Route each operation to its primary engine and use the fallback only when the primary is absent (verify availability with `scripts/doctor.py --task <category>`):

| Edit Category | Primary Engine | Fallback(s) | Reference Guide |
| :--- | :--- | :--- | :--- |
| **Probe & dependency check** | `scripts/probe_image.py`, `scripts/doctor.py` | `magick identify -verbose`, `exiftool -j` | This file |
| **Compositing, blend modes, masks, morphology, perspective/lens distort** | `ImageMagick 7` (`magick`) | IM6 (`convert`/`identify`/`composite`), `GIMP` | `references/imagemagick-layers-masks.md` |
| **Fast batch resize & thumbnails** | `libvips` (`vipsthumbnail`, `vips`) | `sharp` (Node), `magick` | `references/python-opencv-retouching.md` |
| **Pixel math, curves/levels, LAB/HSV/CMYK split, frequency separation, histogram match, Hough deskew** | `Python` (`Pillow`, `NumPy`, `OpenCV`, `scikit-image`, `scripts/img_pipeline.py`) | `magick` (`-fx`, `-level`, `-colorspace`), `gmic` | `references/python-opencv-retouching.md` |
| **Multi-layer `.xcf`/`.psd`, healing/inpainting, complex filters** | `GIMP` batch (`--no-interface --batch`) & `gmic` CLI | `OpenCV` (`inpaint`), `magick` | `references/gimp-gmic-upscaling.md` |
| **RAW development, highlight recovery, `.xmp` sidecars** | `darktable-cli` | `rawtherapee-cli`, `vips copy` | `references/color-grading-raw-luts.md` |
| **`.cube` 3D LUTs, color balance, animated frames/GIFs** | `FFmpeg` (`lut3d`, `curves`, `colorbalance`, `palettegen`) | `magick` (`-hald-clut`), `gmic` | `references/color-grading-raw-luts.md` |
| **Subject/hair cutouts, mattes, object/OCR bounding boxes** | `rembg` (BiRefNet) + `OpenCV`/`YOLO`/`EasyOCR`/`tesseract` | OpenCV color-line hair matte + decontamination; chroma-key despill | `references/cutouts-selections-ocr.md` |
| **Super-resolution & print DPI upscaling** | `Real-ESRGAN` (`realesrgan-ncnn-vulkan`, `upscayl-bin`, `spandrel`) | `vips resize --kernel lanczos3`, `magick` | `references/gimp-gmic-upscaling.md` |
| **Vector export, tracing, crisp typography, CSS `mix-blend-mode`/`backdrop-filter`** | `Inkscape` CLI, `resvg`/`cairosvg`, `vtracer`, `scripts/render_html_asset.py` (Playwright) | `potrace` (B/W trace), `magick -annotate` | `references/vectors-html-typography.md` |
| **Metadata, ICC, PDF extract/pack, web compression** | `exiftool`, `oxipng`, `pngquant`, `cjpeg-mozjpeg`, `jpegoptim`, `cwebp`, `avifenc`, `cjxl`, `img2pdf`, `pdftoppm` | `magick -define ...`, `Pillow` | `references/color-grading-raw-luts.md` |
| **Generative reconstruction / identity-locked hybrid edits** *(optional, permission-gated)* | Agent AI image tool + `OpenCV` (`SIFT` + `ECC` pure similarity lock) | Pure CLI crop/inpaint when AI is unavailable or declined | `references/ai-terminal-hybrid.md` |
| **Candid photo rescue ("anti-AI-look" social photo cleanup)** *(optional, permission-gated)* | Subject-First Half-Body Lock + everyday smartphone realism rules | Local crop, tone balance, & background cleanup | `references/candid-photo-rescue.md` |

## 5. Critical Traps & Safeguards

- **IM7 vs IM6 & Windows**: Use `magick` in IM7 (`convert` collides with NTFS `convert.exe` on Windows; IM6 Linux uses `convert`/`identify`/`composite`). In IM7, pre-input settings (`-density 300`, `-size WxH -depth 8`) MUST precede the input filename.
- **Virtual canvas & missed crops**: Always add `+repage` after `-crop` or `-trim` so stale virtual-canvas offsets do not shift downstream composites; guard against `1x1` "missed crop" outputs.
- **Mask polarity & `CopyOpacity`**: Binary morphology assumes **white foreground on black** (wrap black-ink masks in `-negate ... -negate`). When applying a grayscale mask via `-compose CopyOpacity -composite`, pass `-alpha off` on inputs so intensity (not an all-opaque alpha channel) becomes alpha.
- **`-write-mask` blur leak**: ImageMagick `-write-mask` protects pixel writes but still reads protected foreground RGB during `-blur`, causing color halos. Separate foreground/background via inverse alpha masks, blur background `RGBA`, and composite sharp foreground back over it.
- **Never feather on high-contrast boundaries**: Putting a soft Gaussian seam directly on top of a high-contrast edge (e.g., white sleeve against dark foliage, leg against a foreground prop, jaw against bright sky) causes grey blur smears or thin white "membrane" rims. Move splice seams `25–40px` inward into a uniform-texture zone (plain cloth/sky) so the actual edge stays `alpha = 1.0`, or use outward RGB extrapolation + edge-aware `multiply` tinting (`references/python-opencv-retouching.md` §6b).
- **Pure similarity for real anatomy/face swaps**: Never shear or non-uniformly stretch a real head/body to fit an AI silhouette—enforce strict orthonormal uniform scale + rotation (`estimateAffinePartial2D` + `MOTION_EUCLIDEAN` ECC) and preserve full hair/jaw/neck proportions.
- **Gamma & colorspace traps**: `-colorspace RGB` converts to linear light (use around photographic `-resize`, then `-colorspace sRGB`); `-set colorspace` only re-tags metadata without converting pixels. Never apply a second source `-profile` to an image that already has an embedded ICC profile—convert directly with `-profile target.icc`.
- **`-strip` drops ICC**: `magick -strip` deletes color profiles along with EXIF; use `exiftool -all= -tagsFromFile @ -Orientation -ColorSpace` or `+profile exif +profile xmp` when color accuracy matters.
- **Never guess `(x, y)` coordinates**: For localized edits (blurring faces/text, replacing objects, cropping subjects), run `YOLO`/`YOLOE`/`EasyOCR`/`tesseract`/OpenCV contour detection or inspect a coordinate-gridded preview first.
- **Upscale order**: Always upscale raster photography before compositing crisp SVG/HTML/Inkscape text or logos on top.

## 6. Mandatory Visual Verification Loop

Never treat `exit code 0` as visual correctness. After any non-trivial edit (compositing, cutout, retouch, typography, perspective, or color grade):

1. **Programmatic sanity check**: Run `scripts/probe_image.py <output> --json` to confirm target dimensions, DPI, mode, bit depth, ICC, and 0-alpha corners (for transparent cutouts).
2. **Generate diagnostic views** when checking edges, alignment, or subtle tone changes:
   ```bash
   # Side-by-side + 3x amplified diff (via Python pipeline):
   python3 scripts/img_pipeline.py verify --before input.png --after output.png --out work/verify_diff.png --json

   # Alpha fringe/halo check across checkerboard, black, white, and magenta:
   magick output.png -resize '320x320>' -write mpr:s +delete \
     \( -size 320x320 pattern:checkerboard mpr:s -gravity center -composite \) \
     \( -size 320x320 xc:black mpr:s -gravity center -composite \) \
     \( -size 320x320 xc:white mpr:s -gravity center -composite \) \
     \( -size 320x320 xc:magenta mpr:s -gravity center -composite \) \
     +append work/alpha_qa.png
   ```
3. **Inspect with vision (`Read` tool)**: Open the output image, `verify_diff.png` / `alpha_qa.png`, and `200%–400%` zoomed crops of critical edges (jawline, collar, sleeves, hands, prop overlaps) to check for edge halos, membrane rims, spill, seam misalignment, clipped highlights/shadows, or font clipping. Iterate until clean.

## 7. Optional AI + Terminal Hybrid & Candid Photo Rescue

Default to **100% local CLI tools**. Only enter hybrid mode if **both** conditions hold:
1. Your agent runtime has access to an AI image generation/editing tool.
2. The task genuinely needs generative reconstruction (removing occluded bystanders/clutter, replacing an entire messy background, outpainting missing limbs/clothing, or rescuing a messy candid photo).

**Mandatory Protocol before invoking AI:**
- **Ask explicit user permission first** — never run AI image generation silently.
- **Clarify direction with 2–4 concise multiple-choice questions** (using your interactive MCQ/question tool if available, or short numbered options): realism level, desired setting/background, framing/posture, and locking real face/body pixels via terminal swap.
- **Load the linked guides**:
  - Read `references/ai-terminal-hybrid.md` for the **Subject-First Half-Body Lock** pipeline, `SIFT` + `ECC` pure-similarity identity transplant, uniform-zone splicing, LAB exposure & CMOS grain matching, and `200%–400%` microscope QA.
  - Read `references/candid-photo-rescue.md` whenever the user asks to rescue a real smartphone photo for posting without an obvious "fake / royal / overly polished AI" look (works together with `references/ai-terminal-hybrid.md`).

## 8. Bundled Scripts & Reference Loading Guide

Run scripts with `--help` for full options; all scripts emit machine-readable JSON with `--json` and never overwrite inputs by default.

- `scripts/doctor.py` — Detect installed CLI binaries, Python packages, ImageMagick features/policy, and missing-tool fallbacks (`--task <name>`, `--json`).
- `scripts/probe_image.py` — Extract oriented dimensions, DPI, bit depth, ICC profile, EXIF, alpha bounds, and channel stats (`--json`, `--check-corners`).
- `scripts/img_pipeline.py` — Non-destructive Pillow/NumPy/OpenCV pipeline (`edit`, `curves-levels`, `freq-sep`, `match-hist`, `deskew`, `refine-mask`, `verify`).
- `scripts/render_html_asset.py` — Render HTML/CSS/SVG via headless Playwright/Chromium with `omit_background=True`, DPR scaling, and font-ready synchronization.

Load the specific reference file below only when executing that domain:
- Read `references/imagemagick-layers-masks.md` for ImageMagick 7 layer stacks, Porter-Duff/blend modes, masking, morphology, `-distort`, linear-light resize, and `-define` flags.
- Read `references/python-opencv-retouching.md` for channel math, curves/levels, frequency separation, histogram matching, Hough deskew, mask edge refinement, high-contrast uniform-zone splicing, `libvips`, and `sharp`.
- Read `references/cutouts-selections-ocr.md` for `rembg` (BiRefNet), `RMBG-2.0`, YOLO/OpenCV/EasyOCR grounded selections, zero-dependency OpenCV color-line hair matting + decontamination, chroma-key despill, and sprite/frame slicing.
- Read `references/color-grading-raw-luts.md` for `darktable-cli` RAW, `.cube` 3D LUTs via `FFmpeg`, Hald CLUTs, `ExifTool`, PDF tools, and lossless/lossy export encoders.
- Read `references/vectors-html-typography.md` for `Inkscape` CLI, `resvg`/`cairosvg`, `svgo`, `vtracer`/`potrace` tracing, favicons, and Playwright HTML/CSS/SVG asset rendering.
- Read `references/gimp-gmic-upscaling.md` for `GIMP` batch (Script-Fu & Python-Fu), `gmic` CLI retouching/inpainting, and `Real-ESRGAN` print DPI upscaling.
- Read `references/ai-terminal-hybrid.md` for permission-gated AI + Terminal Hybrid compositing, Subject-First Half-Body Lock, `SIFT` + `ECC` pure-similarity identity restoration, and local patch splicing.
- Read `references/candid-photo-rescue.md` for the Anti-AI-Look candid smartphone photo rescue playbook, MCQ discovery prompts, everyday realism guardrails, and authenticity audit.

# RAW Development, `.cube` 3D LUTs, FFmpeg Grading, Metadata, & Export

## Table of Contents
1. [Non-Destructive RAW Development (`darktable-cli`)](#1-non-destructive-raw-development-darktable-cli)
2. [3D `.cube` LUTs & Color Grading (`FFmpeg` & Hald CLUT)](#2-3d-cube-luts--color-grading-ffmpeg--hald-clut)
3. [FFmpeg Frame Extraction, Compositing, & Palette GIFs](#3-ffmpeg-frame-extraction-compositing--palette-gifs)
4. [Metadata & ICC Profiles (`ExifTool`)](#4-metadata--icc-profiles-exiftool)
5. [PDF Extraction & Lossless Assembly](#5-pdf-extraction--lossless-assembly)
6. [Web & Print Format Optimization](#6-web--print-format-optimization)
7. [Verification](#7-verification)

---

## 1. Non-Destructive RAW Development (`darktable-cli`)

Never feed RAW files (`.cr2`, `.nef`, `.arw`, `.dng`, `.orf`, `.raf`) directly into lossy compressors. Develop to 16-bit TIFF first:

```bash
# Develop using companion .xmp sidecar (non-destructive edits + highlight recovery):
darktable-cli input.ARW input.ARW.xmp work/developed_16bit.tif \
  --core --conf plugins/imageio/format/tiff/bpp=16

# Develop without explicit .xmp (uses darktable default scene-referred pipeline + embedded camera profile):
darktable-cli input.CR2 work/developed_16bit.tif
```
- **Highlight recovery & white balance**: Store `highlights` (reconstruct in LCh/color) and `temperature` (`as shot` or Kelvin) inside the `.xmp` sidecar or pass `--apply-custom-presets true`.
- **Fallback chain**: `darktable-cli` -> `rawtherapee-cli -t -b16 -o work/developed.tif -c input.RAW` -> `vips copy input.RAW work/developed.tif` (basic libraw fallback) -> `heif-convert input.heic work/decoded.png` (for HEIC/HEIF).

## 2. 3D `.cube` LUTs & Color Grading (`FFmpeg` & Hald CLUT)

`FFmpeg` natively applies `.cube`, `.3dl`, `.dat`, `.m3d`, and `.csp` 3D LUTs to single images or video sequences without Photoshop:

```bash
# Apply 3D .cube LUT (trilinear/tetrahedral interpolation):
ffmpeg -y -i input.png -vf "lut3d=grade.cube:interp=tetrahedral" -pix_fmt rgb48be work/graded_16bit.png

# Blend LUT at 60% strength over original (using split + blend):
ffmpeg -y -i input.png -filter_complex \
  "[0:v]split=2[orig][lut];[lut]lut3d=grade.cube:interp=tetrahedral[g];[orig][g]blend=all_expr='A*0.4+B*0.6'" \
  work/graded_60pct.png

# FFmpeg parametric color balance, curves, & exposure/contrast/saturation:
ffmpeg -y -i input.png -vf \
  "eq=brightness=0.02:contrast=1.08:saturation=1.1,colorbalance=rs=-0.03:bs=0.04:rh=0.02,curves=master='0/0 0.25/0.22 0.75/0.79 1/1'" \
  work/graded.png
```
- **ImageMagick Hald CLUT workflow** (apply any Photoshop/GIMP/FFmpeg grade to an identity Hald CLUT, then replay on batches):
  ```bash
  # 1) Generate 512x512 level-8 identity Hald image:
  magick hald:8 work/hald_identity.png
  # 2) Apply a .cube LUT to the identity Hald via FFmpeg once:
  ffmpeg -y -i work/hald_identity.png -vf "lut3d=grade.cube:interp=tetrahedral" work/hald_grade.png
  # 3) Apply Hald CLUT in ImageMagick (NEVER resize, crop, or JPEG-compress a Hald CLUT!):
  magick input.png work/hald_grade.png -hald-clut graded.png
  ```

## 3. FFmpeg Frame Extraction, Compositing, & Palette GIFs

```bash
# Extract frame at exact timestamp (-ss before -i for fast seek; -pix_fmt rgba if needed):
ffmpeg -y -ss 00:00:04.500 -i clip.mp4 -frames:v 1 -q:v 2 frame.png

# Extract frames at fixed FPS:
ffmpeg -y -i clip.mp4 -vf "fps=12:start_time=0" frames/frame_%04d.png

# Chroma-key + overlay composite:
ffmpeg -y -i bg.png -i greenscreen.png -filter_complex \
  "[1:v]chromakey=0x00ff00:0.12:0.08[fg];[0:v][fg]overlay=(W-w)/2:(H-h)/2" out.png

# High-quality 2-pass palette GIF (prevents per-frame dithering flicker):
ffmpeg -y -i frames/frame_%04d.png -vf "fps=12,scale=800:-1:flags=lanczos,palettegen=stats_mode=diff" work/palette.png
ffmpeg -y -i frames/frame_%04d.png -i work/palette.png -lavfi \
  "fps=12,scale=800:-1:flags=lanczos [x]; [x][1:v] paletteuse=dither=bayer:bayer_scale=3" out.gif
```

## 4. Metadata & ICC Profiles (`ExifTool`)

Prefer `exiftool` over `magick -strip` whenever ICC profiles or selective tags must survive (`magick -strip` wipes ICC profiles and misses XMP sidecars or dual iPhone HEIC EXIF containers):

```bash
# Inspect all metadata as JSON:
exiftool -j -G1 -a -s input.jpg

# Strip all private/GPS/camera EXIF while preserving Orientation and ColorSpace/ICC:
exiftool -all= -tagsFromFile @ -Orientation -ColorSpace -ICC_Profile -overwrite_original work/staged.jpg

# Verify zero GPS remains:
exiftool -GPS:all work/staged.jpg

# Copy metadata across format conversion (e.g. PNG/TIFF -> AVIF/WebP):
exiftool -tagsFromFile source.jpg -all:all -overwrite_original output.avif

# Write copyright/creator tags (including PNG XMP):
exiftool -Artist="Author" -Copyright="2026 Author" -XMP:Rights="All Rights Reserved" -overwrite_original out.png
```

## 5. PDF Extraction & Lossless Assembly

- **Extract raw embedded images from PDF at native resolution** (`poppler-utils`):
  ```bash
  pdfimages -list doc.pdf
  pdfimages -all doc.pdf work/extracted   # native JPEG/JBIG2/PNG without re-sampling
  ```
- **Rasterize PDF pages at target DPI**:
  ```bash
  pdfinfo doc.pdf
  pdftoppm -r 300 -png -f 1 -l 5 doc.pdf work/page
  ```
- **Lossless image-to-PDF assembly** (`img2pdf` embeds JPEG/PNG/TIFF streams without JPEG recompression; convert WebP/HEIC/AVIF to PNG via `vipsthumbnail` first):
  ```bash
  img2pdf --pagesize A4 --imgsize 190mmx277mm --fit into --auto-orient -o out.pdf page1.jpg page2.png
  ```

## 6. Web & Print Format Optimization

Always guard against file-size inflation (keep original if compressed size >= input). Flatten alpha onto an explicit background *before* JPEG encoding.

- **PNG (lossless -> optional lossy palette)**:
  ```bash
  pngquant --quality 65-85 --skip-if-larger --strip --output work/q.png in.png
  oxipng -o 4 --strip safe --out out.png work/q.png   # fallback: optipng -o5
  ```
- **JPEG (`mozjpeg` / `jpegoptim`)**:
  ```bash
  djpeg in.jpg | cjpeg-mozjpeg -quality 82 -progressive -optimize > out.jpg
  jpegoptim --strip-all --all-progressive --max=85 out.jpg
  ```
- **WebP (`cwebp`)**:
  ```bash
  cwebp -q 85 -m 6 input.png -o output.webp
  cwebp -lossless -z 9 input.png -o lossless.webp
  ```
- **AVIF (`avifenc`)**:
  ```bash
  avifenc -q 60 -s 6 --jobs 4 input.png output.avif   # add --lossless or --depth 10
  ```
- **JPEG XL (`cjxl` / `djxl`) — including bit-exact lossless JPEG transcode (~15-25% smaller)**:
  ```bash
  cjxl -d 1.0 -e 7 input.png output.jxl          # visually lossless (-d 0 for mathematical lossless)
  cjxl -d 0 -e 7 photo.jpg photo.jxl             # lossless JPEG DCT transcode
  djxl --jpeg photo.jxl recovered.jpg            # bit-exact JPEG recovery
  ```

## 7. Verification

```bash
python3 scripts/probe_image.py output.avif --json
exiftool -j -ICCProfileName -ColorSpace -Orientation -GPS:all output.jpg
magick compare -define compare:frequency-domain=false -metric SSIM before.png graded.png null: 2>&1 || true
```
Visually inspect `graded.png` side-by-side with `before.png` to confirm shadow/highlight headroom, skin/neutral balance, and zero banding.

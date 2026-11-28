# ImageMagick 7 Layers, Blend Modes, Masks, Morphology, & Distortions

## Table of Contents
1. [IM7 vs IM6 Resolution & Evaluation Model](#1-im7-vs-im6-resolution--evaluation-model)
2. [Layer Stack, `mpr:`, & Drop Shadows](#2-layer-stack-mpr--drop-shadows)
3. [Porter-Duff Compositing & Blend Modes](#3-porter-duff-compositing--blend-modes)
4. [Alpha Channels, Masks, & Blur-Leak Workaround](#4-alpha-channels-masks--blur-leak-workaround)
5. [Geometry, Crops, Virtual Canvas, & `-distort`](#5-geometry-crops-virtual-canvas--distort)
6. [Morphology, Convolution, & `-fx` Alternatives](#6-morphology-convolution--fx-alternatives)
7. [Linear-Light Color, ICC Profiles, `-define`, & `policy.xml`](#7-linear-light-color-icc-profiles--define--policyxml)
8. [Verification](#8-verification)

---

## 1. IM7 vs IM6 Resolution & Evaluation Model

- **Resolution order**: Prefer IM7 `magick`; fall back to IM6 `convert`/`identify`/`composite`/`montage`/`compare` only on legacy Linux. Never invoke `convert` on Windows (collides with NTFS `convert.exe`).
- **Evaluation pipeline**: `read settings -> read input(s) -> image operators -> sequence operators -> write settings -> output`.
- **Pre-input settings**: `-density 300` (for PDF/SVG), `-size WxH -depth 8` (for raw `rgb:`/`rgba:`), `-define jpeg:size=WxH` (DCT shrink-on-load), and `-define png:swap-bytes=true` MUST precede the input filename.
- **Persistent settings**: `-gravity`, `-background`, `-channel`, `-compose`, `-fuzz`, `-virtual-pixel`, and `-filter` stay active until explicitly reset (`+channel`, `-gravity None`, `-respect-parentheses`).
- **Shell quoting**:
  - Bash/zsh: escape `\(` `\)`; single-quote geometry modifiers (`'1920x1080!'`, `'1080x1080^'`, `'800x>'`), `-fx`, and `%[...]` format strings.
  - PowerShell: pass `"("` `")"` as separate string arguments in an array `@args` and invoke `& $magick @args`.

## 2. Layer Stack, `mpr:`, & Drop Shadows

- **Stack operators**:
  - `-clone 0` (first image), `-clone -1` / `+clone` (last image), `-duplicate N`
  - `-delete 0`, `-swap 0,1` / `+swap`, `-insert 0`, `-reverse`
  - `mpr:name`: named in-memory register within a single `magick` invocation (`-write mpr:base +delete ... mpr:base`) to avoid temp disk I/O.
- **Layer flattening & merging**:
  - `-flatten`: composites onto the first image's canvas size (clips anything outside).
  - `-mosaic`: expands canvas from `(0,0)` to positive extents.
  - `-layers merge +repage`: expands canvas to fit all layers including negative `-page` / `-geometry` offsets.
- **Isolated drop shadow**:
  ```bash
  magick subject.png \
    \( +clone -background black -shadow 60x8+12+12 \) \
    +swap -background none -layers merge +repage out_shadow.png
  ```
- **Panel assembly**: `+append` (horizontal), `-append` (vertical), or `magick montage *.png -tile 3x -geometry +8+8 -background '#111827' sheet.png`.

## 3. Porter-Duff Compositing & Blend Modes

Order is strictly `magick destination.png source.png -compose <Op> [-geometry +X+Y] -composite result.png`.

- **Porter-Duff alpha operators**:
  - `Over` (standard alpha-over), `DstOver` (source behind dest)
  - `DstIn` (keep dest inside source alpha), `DstOut` (cut source alpha out of dest)
  - `SrcIn`, `SrcOut`, `Atop`, `Xor`, `Copy`, `Clear`
- **Photoshop-style blend modes**:
  `Multiply`, `Screen`, `Overlay`, `SoftLight`, `HardLight`, `ColorDodge`, `ColorBurn`, `LinearDodge`, `LinearBurn`, `Difference`, `Exclusion`, `Lighten`, `Darken`, `Plus`, `Divide`, `DivideSrc`.
- **Layer opacity / crossfade**:
  ```bash
  # Opacity 35% on overlay layer:
  magick base.png \( overlay.png -alpha set -channel A -evaluate multiply 0.35 +channel \) \
    -gravity center -compose Over -composite out.png

  # Dissolve / Blend via compose:args:
  magick base.png overlay.png -compose dissolve -define compose:args=35 -composite out.png
  magick a.png b.png -compose blend -define compose:args=40,60 -composite crossfade.png
  ```
- **Pure channel math without alpha weighting**: add `-define compose:compose=off` (and optionally `-define compose:clamp=on`).

## 4. Alpha Channels, Masks, & Blur-Leak Workaround

- **Extract alpha**: `magick input.png -alpha extract mask.png` (invert polarity with `-negate`).
- **Apply grayscale mask as alpha** (white = opaque, black = transparent):
  ```bash
  magick color_layer.png mask.png -alpha off -compose CopyOpacity -composite masked.png
  ```
  Always pass `-alpha off` on inputs before `CopyOpacity` so the mask's grayscale intensity is copied into alpha rather than an all-opaque alpha channel.
- **Solid color through mask**:
  ```bash
  magick -size 1200x800 xc:'#e11d48' mask.png -alpha off -compose CopyOpacity -composite tinted.png
  ```
- **Alpha state controls**:
  - `-alpha set`: enable alpha (opaque if missing).
  - `-alpha off`: ignore alpha while retaining hidden RGB under transparent pixels.
  - `-alpha remove`: composite transparency onto `-background` (required before saving JPEG: `-background white -alpha remove -alpha off`).
- **Neighbourhood blur-leak trap with `-write-mask`**:
  `-write-mask` stops pixels from being overwritten, NOT from being sampled by neighbourhood ops (`-blur`). Blurring a masked background leaks sharp foreground RGB into the blur halo. Fix by separating layers first:
  ```bash
  # 1) Cut out foreground and background independently:
  magick src.png mask.png -alpha off -compose CopyOpacity -composite work/fg.png
  magick src.png \( mask.png -negate \) -alpha off -compose CopyOpacity -composite work/bg.png
  # 2) Blur RGBA background (transparent foreground pixels contribute 0 weight), then composite fg on top:
  magick work/bg.png -channel RGBA -blur 0x14 +channel work/fg.png -compose Over -composite work/dof.png
  ```
- **Region edits**: Instead of `-region WxH+X+Y` (which has virtual-canvas quirks), clone, crop, edit, and composite back:
  ```bash
  magick src.png \( +clone -crop 300x200+120+80 +repage -blur 0x10 \) \
    -geometry +120+80 -compose Over -composite redacted.png
  ```

## 5. Geometry, Crops, Virtual Canvas, & `-distort`

- **Orientation & `+repage`**: Always run `-auto-orient` before geometry on photos; always append `+repage` after `-crop` or `-trim` so stale virtual-canvas offsets don't shift composites.
- **Resize flags**: `WxH` (fit inside), `WxH!` (force exact), `WxH^` + `-gravity center -extent WxH` (cover+crop), `WxH>` (shrink only), `WxH<` (enlarge only), `'2MP@'` (max pixel budget). Use `-filter point -resize 800%` or `-sample` for pixel art.
- **Trimming**:
  ```bash
  magick in.png -fuzz 2% -trim +repage out.png
  # Trim specific edges or detect box on blurred clone:
  magick in.png -define trim:edges=north,south -fuzz 1% -trim +repage out.png
  BBOX=$(magick in.png -colorspace Gray -blur 0x2 -fuzz 3% -trim -format '%@' info:)
  magick in.png -crop "$BBOX" +repage out.png
  ```
- **`-distort` vs `+distort`**: `-distort` keeps source viewport; `+distort` auto-expands viewport (`-define distort:viewport=WxH+X+Y` overrides; `-define distort:scale=4 ... -resize 25%` supersamples). Always set `-virtual-pixel` (`transparent`, `white`, `edge`, `mirror`, `tile`) first.
  ```bash
  # 4-point Perspective rectification (sx,sy dx,dy pairs):
  magick page.jpg -virtual-pixel white +distort Perspective \
    '120,80 0,0  1820,140 1700,0  1760,2350 1700,2200  160,2290 0,2200' \
    -crop 1700x2200+0+0 +repage rectified.png

  # SRT (Scale Rotate Translate: 'srcX,srcY scale angle dstX,dstY'):
  magick layer.png -virtual-pixel transparent +distort SRT '200,150 1.2 15 400,300' +repage out.png

  # Lens Barrel distortion ('A B C D', D = 1 - A - B - C):
  magick photo.jpg -virtual-pixel edge -distort Barrel '0.02 -0.06 0.0 1.04' undistorted.png

  # Displacement map (50% gray = 0 shift; X,Y max pixels in args):
  magick base.png map.png -virtual-pixel edge -compose Displace -define compose:args='30x15' -composite displaced.png
  ```

## 6. Morphology, Convolution, & `-fx` Alternatives

- **Polarity rule**: Binary morphology operates on **white foreground on black background**. Wrap dark-ink masks with `-negate ... -negate`.
- **Common kernels**:
  ```bash
  # Despeckle / close pinholes / outline / skeleton / Euclidean distance:
  magick mask.png -morphology Open Disk:2 clean.png
  magick mask.png -morphology Close Disk:5 filled.png
  magick mask.png -morphology EdgeOut Diamond:1 outline.png
  magick mask.png -morphology Thinning:-1 Skeleton skel.png
  magick mask.png -depth 32 -morphology Distance Euclidean:4 dist.miff
  ```
- **Zero-sum convolutions** (Sobel, Laplacian): use `-bias 50%` on non-HDRI builds or stage in `-depth 32` `MIFF`/`EXR` before clamping.
- **Fast math before `-fx`**: Use `-evaluate`, `-evaluate-sequence`, `-function`, `-level`, and `-color-matrix` whenever possible; reserve `-fx` for per-pixel spatial formulas (`u[0]`, `u[1]`, `i,j`, `w,h`, `p{x,y}`).

## 7. Linear-Light Color, ICC Profiles, `-define`, & `policy.xml`

- **Linear-light resize** (prevents dark gamma-averaging fringes):
  ```bash
  magick in.jpg -colorspace RGB -resize 25% -colorspace sRGB out.jpg
  # Sigmoidal resize for crisp high-contrast edges:
  magick in.jpg -colorspace RGB +sigmoidal-contrast 11.6933 -resize 25% -sigmoidal-contrast 11.6933 -colorspace sRGB out.jpg
  ```
  Append `-clamp` before 8/16-bit output when using HDRI builds with Lanczos/sinc filters.
- **Tagging vs converting**: `-colorspace RGB` converts pixels; `-set colorspace sRGB` only re-tags metadata. Force RGB output when gray-looking images auto-collapse: `-define colorspace:auto-grayscale=off -type truecolor` (or `PNG24:` / `PNG32:`).
- **ICC profiles**:
  - Input has embedded profile -> convert with single `-profile sRGB.icc`.
  - Input lacks profile -> assign then convert: `-profile input.icc -profile sRGB.icc`.
  - `-strip` removes ICC profiles too! Use `+profile exif +profile xmp +comment` or `exiftool` instead.
- **Useful `-define` keys**:
  - `png:format=png32|png24|png8`, `png:preserve-iCCP=true`, `png:compression-level=9`
  - `webp:lossless=true`, `webp:method=6`
  - `trim:edges=...`, `trim:percent-background=95%`, `trim:minSize=WxH`
  - `compare:frequency-domain=false` (spatial RMSE/SSIM), `registry:temporary-path=/tmp/im`
- **Resource & `policy.xml` limits**: Pass `-limit area 100MP -limit memory 256MiB -limit map 512MiB -limit disk 4GiB -limit thread 1` when running parallel batches (`xargs -P`). If PDF/SVG raises `not authorized`, render via `pdftoppm` or `Inkscape`/`resvg` instead of weakening global `policy.xml`.

## 8. Verification

```bash
# Confirm final pixel format, bit depth, channels, and alpha bounds:
magick identify -format '%f|%m|%wx%h|%z-bit|%[colorspace]|%[channels]|opaque=%[opaque]\n' out.png

# Quantitative difference against baseline (metric prints to stderr; exit code 1 when images differ):
magick compare -define compare:frequency-domain=false -metric RMSE before.png after.png diff.png 2>&1 || true
```
Always visually inspect `diff.png` or an alpha checkerboard/black/white/magenta montage before finishing.

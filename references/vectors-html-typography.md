# Vector Paths, Tracing, Crisp Typography, & HTML/CSS/SVG Rendering

## Table of Contents
1. [HTML/CSS/SVG Rendering via Headless Playwright (`render_html_asset.py`)](#1-htmlcsssvg-rendering-via-headless-playwright-render_html_assetpy)
2. [`Inkscape` CLI Export, Layer Isolation, & Path Operations](#2-inkscape-cli-export-layer-isolation--path-operations)
3. [`resvg`, `cairosvg`, & `svgo` SVG Pipelines](#3-resvg-cairosvg--svgo-svg-pipelines)
4. [Raster-to-Vector Tracing (`vtracer` & `potrace`)](#4-raster-to-vector-tracing-vtracer--potrace)
5. [Multi-Resolution Icons & Favicons](#5-multi-resolution-icons--favicons)
6. [Verification](#6-verification)

---

## 1. HTML/CSS/SVG Rendering via Headless Playwright (`render_html_asset.py`)

When an edit requires crisp multi-font typography, subpixel kerning, CSS gradients, `backdrop-filter: blur(...)`, `mix-blend-mode`, complex shadows, or layered UI cards, render a temporary self-contained HTML/CSS/SVG file in headless Chromium rather than fighting ImageMagick `-annotate` or GIMP text tools:

```bash
# Render transparent PNG overlay at 2x Retina DPR:
python3 scripts/render_html_asset.py \
  --html work/overlay.html \
  --out work/overlay_2x.png \
  --width 1200 --height 630 --scale 2 --transparent --json
```
Key mechanics implemented in `scripts/render_html_asset.py`:
- Serves `overlay.html` from a local `127.0.0.1` HTTP server (prevents `file://` CORS failures on local fonts/images).
- Waits for `networkidle` (with `load` fallback), `await document.fonts.ready`, and decoded `<img>` elements plus optional `--wait-ms`.
- Sets `omit_background=True` when `--transparent` is passed (and make sure `html, body { background: transparent; }` is set in CSS).
- Supports `--selector "#card"` to screenshot a tightly cropped element bounding box with transparent alpha!
- Composite the resulting transparent overlay over an already-upscaled raster background:
  ```bash
  magick base_upscaled.png work/overlay_2x.png -gravity center -compose Over -composite final.png
  ```

## 2. `Inkscape` CLI Export, Layer Isolation, & Path Operations

Use Inkscape 1.1+ CLI flags (`--export-type`, `--export-filename`):

```bash
# Render SVG to exact pixel width/height PNG:
inkscape input.svg --export-type=png --export-filename=out.png --export-width=1200 --export-height=630

# Render at print DPI (e.g. 300 DPI):
inkscape input.svg --export-type=png --export-filename=print.png --export-dpi=300

# Export only a specific SVG id/layer (hides everything else):
inkscape input.svg --export-type=png --export-filename=badge.png --export-id=layer_badge --export-id-only

# Convert fonts to outlines/paths for portable SVG/PDF distribution:
inkscape input.svg --export-text-to-path --export-plain-svg --export-filename=outlined.svg

# Export vector PDF:
inkscape input.svg --export-type=pdf --export-filename=print.pdf
```

## 3. `resvg`, `cairosvg`, & `svgo` SVG Pipelines

For fast headless SVG rasterization without launching Inkscape:
- **`resvg`** (Rust, accurate CSS/filters/text):
  ```bash
  resvg --width 1200 --height 630 input.svg output.png
  resvg --dpi 300 --zoom 2 input.svg output_2x.png
  ```
- **`rsvg-convert`** (`librsvg`):
  ```bash
  rsvg-convert -w 1200 -h 630 -o output.png input.svg
  ```
- **`cairosvg`** (Python):
  ```python
  import cairosvg
  cairosvg.svg2png(url="input.svg", write_to="output.png", output_width=1200, output_height=630, scale=1.0)
  ```
- **`svgo`** optimization (preserve `viewBox`!):
  ```bash
  svgo input.svg -o optimized.svg --config='{"plugins":[{"name":"preset-default","params":{"overrides":{"removeViewBox":false}}}]}'
  ```
- **SVG structural hygiene**: Always define explicit `viewBox="0 0 W H"`, avoid external `<image href="http...">` dependencies when targeting offline renderers, and never reference unresolved `url(#id)` definitions.

## 4. Raster-to-Vector Tracing (`vtracer` & `potrace`)

- **`vtracer`** (color & binary spline/polygon vectorization via Python wheel or CLI):
  ```python
  import vtracer

  # Logo / flat icon preset (crisp corners, minimal speckles):
  vtracer.convert_image_to_svg_py(
      "logo.png", "logo.svg",
      colormode="color", color_precision=6, layer_difference=16,
      filter_speckle=4, corner_threshold=60, length_threshold=4.0,
      splice_threshold=45, path_precision=8,
  )

  # Binary line-art scan preset:
  vtracer.convert_image_to_svg_py(
      "sketch.png", "sketch.svg",
      colormode="binary", filter_speckle=10,
      corner_threshold=60, length_threshold=4.0, path_precision=8,
  )
  ```
  Verify path count (`grep -c '<path' out.svg`): if path count explodes (`>2000` for an icon), raise `layer_difference` (`24..32`) and `filter_speckle` (`8..16`) or reduce `color_precision` (`3..4`).
- **`potrace` (monochrome fallback)**:
  Preprocess to clean PGM/BMP threshold first (use `-negate` if tracing white-on-black):
  ```bash
  magick sketch.png -colorspace Gray -threshold 50% work/bw.pgm
  potrace work/bw.pgm -s -o sketch.svg --turdsize 8 --alphamax 1.0
  ```

## 5. Multi-Resolution Icons & Favicons

```bash
# Multi-resolution favicon.ico (16x16 + 32x32 + 48x48 embedded RGBA frames):
magick favicon.svg -define icon:auto-resize=16,32,48 favicon.ico

# iOS Apple Touch Icon (180x180, NO transparency—transparent PNGs render black on iOS):
magick icon.svg -resize 180x180 -background "#ffffff" -alpha remove -alpha off apple-touch-icon.png

# Transparent PWA icons:
resvg -w 192 -h 192 icon.svg icon-192.png
resvg -w 512 -h 512 icon.svg icon-512.png
```

## 6. Verification

```bash
# Confirm multi-frame ICO contents:
magick identify -format '%f[%s]: %wx%h %[channels]\n' favicon.ico

# Inspect rendered typography / overlay PNG:
python3 scripts/probe_image.py work/overlay_2x.png --expect-transparent --json
```
Open rendered PNGs visually to verify webfont loading (not fallback system sans), zero text clipping at container bounds, crisp `backdrop-filter`/`mix-blend-mode` compositing, and clean alpha edges.

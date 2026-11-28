# GIMP Batch, G'MIC CLI, & Real-ESRGAN Print/DPI Super-Resolution

## Table of Contents
1. [GIMP Batch Mode (Script-Fu & Python-Fu, `.xcf` / `.psd`)](#1-gimp-batch-mode-script-fu--python-fu-xcf--psd)
2. [`gmic` CLI (Inpainting, Frequency Filters, & Color Math)](#2-gmic-cli-inpainting-frequency-filters--color-math)
3. [`Real-ESRGAN` Super-Resolution & Print DPI Pipeline](#3-real-esrgan-super-resolution--print-dpi-pipeline)
4. [Strict Raster-First / Vector-Last Compositing Rule](#4-strict-raster-first--vector-last-compositing-rule)
5. [Verification](#5-verification)

---

## 1. GIMP Batch Mode (Script-Fu & Python-Fu, `.xcf` / `.psd`)

Use GIMP batch mode for multi-layer `.xcf`/`.psd` inspection/editing, layer blend modes, curves, and plugin-based healing (`resynthesizer`).

- **Rules**:
  - Always pass **absolute file paths** inside GIMP batch strings (no `~/`).
  - Always end the batch expression with `(gimp-quit 0)`.
  - GIMP 2.10 uses `gimp -i -b '...'` (or `--no-interface --batch '...'`) with Script-Fu by default or `--batch-interpreter python-fu-eval` for Python-Fu; GIMP 3.0 uses `--batch-interpreter plug-in-script-fu-eval` / `python-fu-eval` and `Gimp.*` GI APIs (`gimp --version` first).

### GIMP 2.10 Script-Fu Multi-Layer Composite & Color Example
```bash
gimp --no-interface --batch '(let* (
  (img (car (gimp-file-load RUN-NONINTERACTIVE "/abs/base.xcf" "/abs/base.xcf")))
  (over (car (gimp-file-load RUN-NONINTERACTIVE "/abs/overlay.png" "/abs/overlay.png")))
  (over-drw (car (gimp-image-get-active-drawable over)))
  (layer (car (gimp-layer-new-from-drawable over-drw img))))
  (gimp-image-insert-layer img layer 0 -1)
  (gimp-layer-set-opacity layer 65)
  (gimp-layer-set-mode layer LAYER-MODE-MULTIPLY)
  (gimp-layer-set-offsets layer 40 40)
  (let* ((flat (car (gimp-image-flatten img))))
    (file-png-save RUN-NONINTERACTIVE img flat "/abs/out.png" "/abs/out.png" 0 9 1 1 1 1 1))
  (gimp-image-delete over)
  (gimp-image-delete img))' --batch '(gimp-quit 0)'
```

### GIMP Batch Python-Fu (Multi-Layer `.psd`/`.xcf` Export + Curves)
```bash
gimp -i --batch-interpreter python-fu-eval -b '
from gimpfu import *
img = pdb.gimp_file_load("/abs/layered.psd", "/abs/layered.psd")
for layer in img.layers:
    if layer.name == "Watermark":
        layer.visible = False
flat = pdb.gimp_image_merge_visible_layers(img, CLIP_TO_IMAGE)
pdb.gimp_drawable_curves_spline(flat, HISTOGRAM_VALUE, 6, [0, 0, 64, 54, 192, 206, 255, 255])
pdb.file_png_save(img, flat, "/abs/merged.png", "/abs/merged.png", 0, 9, 1, 1, 1, 1, 1)
pdb.gimp_image_delete(img)
pdb.gimp_quit(0)
'
```
*(GIMP 3.0 uses `gi.repository.Gimp` + `Gio.File.new_for_path(...)` + `Gimp.file_load` / `Gimp.file_save`; check `gimp --version` before choosing API.)*

## 2. `gmic` CLI (Inpainting, Frequency Filters, & Color Math)

`gmic` processes 32-bit float pipelines natively from the terminal (`gmic input.png <operators> -o output.png`):

```bash
# Object/blemish inpainting using a binary white-on-black mask image:
# Load base (index 0) and binary mask (index 1); run patch-based inpainting on [0] using [1]:
gmic input.png mask.png -inpaint_patchmatch[0] [1],0 -keep[0] -o healed.png

# Fast PDE diffusion inpainting (scratches, thin wires, small dust):
gmic input.png mask.png -inpaint_pde[0] [1],0.75,0.5,200 -keep[0] -o healed_pde.png

# Edge-preserving anisotropic smoothing (noise/skin tone cleanup without blurring edges):
gmic input.png -smooth 40,0.7,0.3,0.6,1.1,0.8,30,2,0,1,1,0 -o smooth.png

# Frequency decomposition into N scales (inspect/edit texture bands):
gmic input.png -split_freq 3 -o[-1] high_detail.png

# Richardson-Lucy deconvolution sharpening (deblur mild motion/focus softness):
gmic input.png -deconvolve_richardsonlucy 1.2,10 -cut 0,255 -o crisp.png

# Unsharp / local contrast (Freaky Details / local contrast):
gmic input.png -fx_LCE 80,0.5,1,1,0 -cut 0,255 -o microcontrast.png
```
- **OpenCV fallback for inpainting** (when `gmic` is absent):
  `cv2.inpaint(bgr, mask_u8, inpaintRadius=3, flags=cv2.INPAINT_TELEA)` (or `cv2.INPAINT_NS`).

## 3. `Real-ESRGAN` Super-Resolution & Print DPI Pipeline

### Print Pixel Math
Compute exact target pixels before upscaling:
- `target_w = round(inches_w * dpi)`, `target_h = round(inches_h * dpi)` (standard print `300 DPI`; large viewing-distance banners `150 DPI`).
- Required 4x passes: `passes = max(1, ceil(log(max(target_w / src_w, target_h / src_h), 4)))` (cap at 3 passes; overshoot and downsample with `LANCZOS` for sharper edges than upscaling past native grid).
- Prefer lossless inputs (`PNG`, `TIFF`, `PSD` composite) over JPEG—JPEG compression blocking gets amplified by super-resolution.

### CLI Engines
1. **`realesrgan-ncnn-vulkan` / `upscayl-bin`** (fast Vulkan GPU binary; run sequentially—never parallel GPU jobs):
   ```bash
   realesrgan-ncnn-vulkan -i input.png -o work/upscaled_4x.png -s 4 -n realesrgan-x4plus
   # Anime / illustration / line art:
   realesrgan-ncnn-vulkan -i art.png -o work/upscaled_4x.png -s 4 -n realesrgan-x4plus-anime
   # If Vulkan OOM on >4000px input, force smaller tile size:
   realesrgan-ncnn-vulkan -i huge.png -o work/upscaled_4x.png -s 4 -t 100 -n realesrgan-x4plus
   ```
2. **PyTorch `spandrel` tiled + feathered inference** (avoid `basicsr`/`realesrgan` pip packages on `torchvision >= 0.17`; use `spandrel.ModelLoader`):
   - Tile `512` with `32px` overlap and 2D linear pyramid feathering eliminates tile seams.
   - Auto-select device `cuda -> mps -> cpu`.
3. **Downsample overshoot to exact print dimensions + tag DPI + LZW TIFF**:
   ```bash
   magick work/upscaled_4x.png -colorspace RGB -resize 7200x10800^ -gravity center -extent 7200x10800 \
     -colorspace sRGB -density 300 -units PixelsPerInch -compress LZW print_24x36_300dpi.tif
   ```
4. **Non-AI fallback** (if no GPU/weights): `vips resize in.png out.png <factor> --kernel lanczos3` or `magick in.png -colorspace RGB -filter Lanczos -resize ... -colorspace sRGB out.png`.

## 4. Strict Raster-First / Vector-Last Compositing Rule

**Never run super-resolution on an image that already contains text, UI, or vector logos**—AI upscalers hallucinate warped glyph serifs and distort thin strokes. Always follow this order:
1. Upscale the raw raster photo/background to full target print resolution (`7200x10800` at 300 DPI).
2. Render crisp vector artwork (`Inkscape` / `resvg` at `300 DPI` or target `WxH`) and typography (`scripts/render_html_asset.py` at target dimensions).
3. Composite the crisp vector/text layer over the upscaled raster base with `magick ... -compose Over -composite`.

## 5. Verification

```bash
python3 scripts/probe_image.py print_24x36_300dpi.tif --expect-size 7200x10800 --json
# Generate 1:1 native-pixel crop proof at center + edges to inspect artifacts/halos without downscaling blur:
magick print_24x36_300dpi.tif -gravity center -crop 800x800+0+0 +repage work/crop_100pct.png
```
Visually inspect `work/crop_100pct.png` (and a scaled proof) to confirm zero tile seams, no over-smoothed skin/halos, and razor-sharp overlaid typography.

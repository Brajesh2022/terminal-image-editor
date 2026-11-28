# Cutouts, Semantic/OCR Selections, & Sprite/Frame Slicing

## Table of Contents
1. [Grounded Spatial Selection (No Blind `(x, y)` Guessing)](#1-grounded-spatial-selection-no-blind-x-y-guessing)
2. [`rembg` Local Cutout Models & Alpha Matting](#2-rembg-local-cutout-models--alpha-matting)
3. [Transformers `RMBG-2.0` / `BiRefNet` + Shadow Recovery](#3-transformers-rmbg-20--birefnet--shadow-recovery)
4. [Chroma-Key Removal & Edge Despill](#4-chroma-key-removal--edge-despill)
5. [Sprite-Sheet & Video-Frame Slicing](#5-sprite-sheet--video-frame-slicing)
6. [Visual QA & Cutout Acceptance Gates](#6-visual-qa--cutout-acceptance-gates)

---

## 1. Grounded Spatial Selection (No Blind `(x, y)` Guessing)

Never estimate pixel coordinates from memory before cropping, blurring, redacting, or masking an object or text region. Derive exact `[x1, y1, x2, y2]` boxes or binary PNG masks programmatically:

1. **Probe dimensions first** (`scripts/probe_image.py input.png --json`).
2. **Object / open-vocabulary detection (`YOLO` / `YOLOE` + `CLIP`)**:
   - Fixed classes (`yolo11*-seg.pt` / `yoloe-11l-seg-pf.pt`): extract `results.masks.data[i]` scaled `* 255` to `<stem>_mask_i.png` and `boxes.xyxy`.
   - Open-vocabulary text query (`yoloe-11l-seg.pt`):
     ```python
     from ultralytics import YOLO
     model = YOLO("models/yoloe-11l-seg.pt")
     pe = model.get_text_pe(["license plate", "person"])
     model.set_classes(["license plate", "person"], pe)
     res = model.predict("input.jpg", conf=0.5)[0]
     ```
3. **OCR text localization (`EasyOCR` or `tesseract` TSV)**:
   ```bash
   # Tesseract TSV returns exact pixel bboxes (left, top, width, height, conf, text):
   tesseract input.png stdout --psm 11 tsv
   ```
   ```python
   import cv2, easyocr
   gray = cv2.cvtColor(cv2.imread("input.png"), cv2.COLOR_BGR2GRAY)
   for bbox, text, conf in easyocr.Reader(["en"]).readtext(gray):
       xs = [p[0] for p in bbox]; ys = [p[1] for p in bbox]
       box = [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))]
   ```
4. **OpenCV contour / color-range masks**:
   Use `cv2.inRange(hsv, low, high)` + `cv2.morphologyEx(..., cv2.MORPH_CLOSE, k)` + `cv2.findContours` to isolate distinct shapes, UI boxes, or colored regions.
5. **Apply edit using grounded mask/bbox**:
   Invert mask to erase background (`invert_areas`), blur/pixelate `[x1:x2, y1:y2]` for PII redaction, or pass mask to `scripts/img_pipeline.py refine-mask`.

## 2. `rembg` Local Cutout Models & Alpha Matting

`rembg` runs local ONNX models cached under `${U2NET_HOME:-$HOME/.u2net}/`.

- **Model routing**:
  - `birefnet-general` — highest-detail general objects, edges, fine structures (default for quality)
  - `birefnet-general-lite` — faster general segmentation
  - `birefnet-portrait` — human portraits & hair
  - `isnet-general-use` — fast general-purpose fallback
  - `isnet-anime` — anime, illustration, line art
  - `u2net` / `u2netp` / `silueta` — lightweight/legacy fallbacks
  - `u2net_human_seg` / `u2net_cloth_seg` — human or clothing parsing
  - `sam` — point/box prompt-driven (`-x '{"sam_prompt":[{"type":"point","data":[x,y],"label":1}]}'`)
- **CLI usage**:
  ```bash
  # Single file with BiRefNet:
  rembg i -m birefnet-general input.png output.png

  # Directory batch:
  rembg p -m birefnet-general input_dir/ output_dir/

  # Mask-only output (for downstream Photoshop-style layer masking):
  rembg i -m birefnet-general -om input.png mask.png

  # Post-process mask cleanup (specks/holes):
  rembg i -m birefnet-general -ppm input.png output.png

  # Hair/fur/fuzz alpha matting + tuning:
  rembg i -m birefnet-portrait -a -af 220 -ab 20 -ae 4 input.png output.png

  # Solid background fill (R G B A):
  rembg i -m birefnet-general -bgc 255 255 255 255 input.png white_bg.png
  ```
- **Matting tuning order**: Try `-ppm` first -> switch model (`birefnet-*`) -> enable `-a` (`--alpha-matting`), lowering `-ae` (`3..5`, default `10`) to reduce edge halos, lowering `-af` (`220`, default `240`) if foreground is eaten, raising `-ab` (`20`, default `10`) if background residue remains.

## 3. Transformers `RMBG-2.0` / `BiRefNet` + Shadow Recovery

When running PyTorch/Transformers segmentation directly (`briaai/RMBG-2.0` or `ZhengPeng7/BiRefNet`):
- Always call `.float().eval().to(device)` (avoids Apple MPS half/float bias errors).
- Resize to `1024x1024`, normalize with ImageNet mean/std, run `.sigmoid()`, resize mask back with `Image.LANCZOS`.
- **Uniform-background validation**: Sample 4 corner `8%` blocks; if corner medians agree within tolerance, you have a true background RGB for **color decontamination** (`fg = (rgb - (1 - a) * bg) / max(a, 0.08)`).
- **Drop-shadow preservation**: Compute dilated foreground proximity map (`MaxFilter` + `GaussianBlur`), estimate subtle shadow alpha from `max(|rgb - bg|)` inside proximity, and merge with `np.maximum(alpha, shadow_alpha)` rather than discarding soft studio shadows.

## 4. Chroma-Key Removal & Edge Despill

Chroma-keying works only when the subject does not share the key hue and does not rely on translucent hair/smoke/glass:

1. **Key estimation**: Sample median RGB across 4 `12x12` corners or a 6px border band (or pass explicit `#RRGGBB`).
2. **Chebyshev distance + channel dominance**:
   `dist = max(|r-kr|, |g-kg|, |b-kb|)`; `dominance = min(spill_channels) - max(non_spill_channels)`.
   Compute soft matte with `smoothstep(dist, t_low=12, t_high=96)` combined with dominance ramp. Snap `0 < alpha <= 8` to `0` and zero RGB on fully transparent pixels.
3. **Despill**: For semi-transparent edge pixels (`alpha < 252`) matching the key hue, clamp spill channels to `max(0, max(other_channels) - 1)`.
4. **Morphology cleanup**: Apply `MinFilter(3)` to alpha (`1px` contract) if outer matte fringe persists, followed by subtle `GaussianBlur(0.4)` on alpha.
5. **Mipmap bleed prevention**: For game textures, extrude edge RGB into adjacent `alpha == 0` texels (`-dilate` RGB while preserving `alpha == 0`) so bilinear filtering never samples black `(0,0,0,0)` edges.

### 4b. Zero-Dependency OpenCV + NumPy Color-Line Hair Matting Fallback

When `rembg`, `BiRefNet`, `magick`, and `gimp` are unavailable in a bare cloud VM and a portrait stands against a relatively uniform colored wall (e.g., painted plaster, sky, or backdrop), extract wispy hair cleanly using only `opencv-python-headless` + `numpy`:

1. **Border-connected background & trimap**:
   Sample background LAB/BGR from border corners, threshold chromaticity distance + channel dominance, apply `MORPH_CLOSE` to bridge minor wall cracks, keep border-connected background components (`cv2.connectedComponentsWithStats`), and isolate the single largest foreground component (`main_fg`). Erode background to `sure_bg`, erode foreground to `sure_fg`, leaving a generous `15–25px` unknown band around hair.
2. **Continuous color-line alpha projection**:
   Smoothly extrapolate local foreground `F_local` and local background `B_local` into the unknown band via normalized Gaussian blurs, then project each observed pixel `P` onto the `(B_local -> F_local)` color line:
   ```python
   B_local = cv2.GaussianBlur(P * bg_f[..., None], (0, 0), 28) / (cv2.GaussianBlur(bg_f, (0, 0), 28)[..., None] + 1e-6)
   F_local = cv2.GaussianBlur(P * fg_f[..., None], (0, 0), 10) / (cv2.GaussianBlur(fg_f, (0, 0), 10)[..., None] + 1e-6)
   diff_FB = F_local - B_local
   alpha = np.clip(np.sum((P - B_local) * diff_FB, axis=2) / (np.sum(diff_FB * diff_FB, axis=2) + 1e-3), 0.0, 1.0)
   ```
3. **Foreground color decontamination (un-premultiplication) + outer-edge despill**:
   Remove background wall tint from semi-transparent wispy hair pixels (`0 < alpha < 0.98`) by inverting alpha compositing stably, then apply gentle chroma despill strictly within a `~10px` outer edge band (never inside face/hair interiors):
   ```python
   a3 = alpha[..., None]
   unpremult = np.clip((P - (1.0 - a3) * B_local) / np.maximum(a3, 0.20), 0, 255)
   w = np.clip((a3 - 0.14) / 0.45, 0.0, 1.0)
   F_clean = np.where(a3 >= 0.98, P, w * unpremult + (1.0 - w) * F_local)
   ```
4. **Detached speck cleanup**: Keep only the main connected component of `(alpha > 0.25)` opened with a `5×5` ellipse, dilated by `5–9px` for outer hair wisps, and verify on pale sky, white, black, and `#ff00ff` magenta.

## 5. Sprite-Sheet & Video-Frame Slicing

- **Video frame extraction (`ffmpeg` + `ffprobe`)**:
  - Probe decoded timestamps via `ffprobe -show_frames` when extracting exact N frames so seeking snaps to distinct source frames.
  - Extract PNGs with `-pix_fmt rgba` (use `-ss T` before `-i` for fast seek or `-vf fps=R:start_time=0` for constant rate).
- **Sprite-sheet grid & separator detection**:
  - Detect separator lines using **both** uniformity (low RGB variance along row/col) AND local neighborhood contrast (separates true dividers from uniform dark margins).
  - For irregular non-uniform sprite strips, compute 1D vertical alpha projection (`sum(alpha, axis=0)`), box-smooth, and use dynamic programming (`min sum(proj[cut] + w * (seg_w - ideal_w)^2)`) to cut between limbs/props cleanly.
- **Anchor & palette normalization**:
  - Remove edge-touching noise specks via 8-connected components (`< 1%` of largest component).
  - Align frames by bottom-center foot band (`bottom 8%` of foreground bbox) so tails/weapons do not jitter horizontal alignment.
  - Quantize animation sequences using ONE shared global palette (255 colors + index `255` transparency, `Dither.NONE` or ordered dither) to prevent per-frame palette shimmer.

## 6. Visual QA & Cutout Acceptance Gates

```bash
# Assert RGBA mode and 0-alpha corners:
python3 scripts/probe_image.py cutout.png --expect-transparent --check-corners --json
```
Always composite cutouts onto **checkerboard**, **pure black**, **pure white**, and **saturated magenta (`#ff00ff`)** in a montage and inspect visually—dark-only previews hide translucent background holes, while white-only previews hide light-colored edge halos. For animated GIFs, re-open the saved `.gif` and composite decoded frames onto checkerboard to verify `disposal=2` transparency.

# Python (Pillow / NumPy / OpenCV / scikit-image), libvips, & sharp

## Table of Contents
1. [Channel Splitting & Merging (RGB / LAB / HSV / CMYK)](#1-channel-splitting--merging-rgb--lab--hsv--cmyk)
2. [Custom Tone Curves & Levels](#2-custom-tone-curves--levels)
3. [Frequency Separation (Texture vs Tone Retouching)](#3-frequency-separation-texture-vs-tone-retouching)
4. [Histogram Matching & Auto White Balance / Auto Tone](#4-histogram-matching--auto-white-balance--auto-tone)
5. [Hough Deskew & Inscribed Crop](#5-hough-deskew--inscribed-crop)
6. [Mask Edge Refinement & Color Decontamination](#6-mask-edge-refinement--color-decontamination)
7. [High-Throughput `libvips` & `sharp` Pipelines](#7-high-throughput-libvips--sharp-pipelines)
8. [Verification](#8-verification)

---

## 1. Channel Splitting & Merging (RGB / LAB / HSV / CMYK)

Always call `ImageOps.exif_transpose(im)` on Pillow inputs before reading `.size` or manipulating arrays. Operate in `float32` (`0.0..1.0` or `0.0..255.0`) to prevent `uint8` wraparound/truncation.

- **Pillow RGBA**:
  ```python
  from PIL import Image, ImageOps
  im = ImageOps.exif_transpose(Image.open("in.png")).convert("RGBA")
  r, g, b, a = im.split()
  merged = Image.merge("RGBA", (r, g, b, a))
  ```
- **OpenCV LAB / HSV** (note: OpenCV uses `BGR` channel order; in 8-bit `LAB`, `L` is `0..255`, `a`/`b` are offset by `+128`; in 8-bit `HSV`, `H` is `0..179`, `S`/`V` are `0..255`):
  ```python
  import cv2
  bgr = cv2.imread("in.png", cv2.IMREAD_COLOR)
  lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
  L, a, b = cv2.split(lab)
  # Apply CLAHE only to luminance L (preserves hue/saturation):
  clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
  L2 = clahe.apply(L)
  out = cv2.cvtColor(cv2.merge([L2, a, b]), cv2.COLOR_LAB2BGR)
  ```
- **CMYK conversion via ICC (`PIL.ImageCms`)**:
  ```python
  from PIL import Image, ImageCms
  im = Image.open("in.png").convert("RGB")
  srgb = ImageCms.createProfile("sRGB")
  # Pass an actual CMYK ICC profile path (e.g. CoatedFOGRA39.icc / USWebCoatedSWOP.icc):
  out_cmyk = ImageCms.profileToProfile(im, srgb, "/path/to/CMYK.icc", renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC, outputMode="CMYK")
  ```

## 2. Custom Tone Curves & Levels

Use `scripts/img_pipeline.py curves-levels` or build a 256-entry LUT in NumPy:

- **Photoshop-style Levels (`black`, `gamma`, `white`, `out_black`, `out_white`)**:
  ```python
  import numpy as np
  def apply_levels_lut(black=0, gamma=1.0, white=255, out_black=0, out_white=255):
      x = np.arange(256, dtype=np.float32)
      norm = np.clip((x - black) / max(1.0, white - black), 0.0, 1.0)
      curved = np.power(norm, 1.0 / gamma)
      return np.clip(out_black + curved * (out_white - out_black), 0, 255).astype(np.uint8)
  ```
- **Spline / Piecewise Tone Curve (e.g. S-curve `[(0,0), (64,52), (192,208), (255,255)]`)**:
  ```python
  from scipy.interpolate import PchipInterpolator  # or np.interp for piecewise linear
  pts = np.array([(0, 0), (64, 52), (128, 128), (192, 208), (255, 255)])
  lut = np.clip(PchipInterpolator(pts[:, 0], pts[:, 1])(np.arange(256)), 0, 255).astype(np.uint8)
  # Apply to RGB only (preserving alpha): rgb_out = lut[rgb]
  ```

## 3. Frequency Separation (Texture vs Tone Retouching)

Separates an image into a smooth low-frequency **tone/color** layer and a zero-centered high-frequency **texture/detail** layer (`8-bit` linear-light midpoint `128`, or exact `float32` residual):

```python
import cv2, numpy as np

# Exact float32 decomposition (zero quantization loss):
img = cv2.imread("portrait.png", cv2.IMREAD_COLOR).astype(np.float32)
low = cv2.GaussianBlur(img, (0, 0), sigmaX=8.0)   # tone / shading layer
high = img - low                                   # texture / pore detail residual

# For export/editing as 8-bit PNG layers (Photoshop Linear Light midpoint = 128):
low_u8 = np.clip(low, 0, 255).astype(np.uint8)
high_u8 = np.clip(high + 128.0, 0, 255).astype(np.uint8)

# Recombine after smoothing `low` or healing `high`:
recombined = np.clip(low_edited + (high_edited - 128.0), 0, 255).astype(np.uint8)
```
Use `scripts/img_pipeline.py freq-sep` to split into `<stem>_low.png` and `<stem>_high.png` or apply bilateral/Gaussian tone smoothing while preserving crisp high-frequency texture.

## 4. Histogram Matching & Auto White Balance / Auto Tone

- **Histogram matching (`scikit-image` or pure NumPy CDF)**:
  ```python
  from skimage.exposure import match_histograms
  matched = match_histograms(source_rgb, reference_rgb, channel_axis=-1)
  ```
  Pure NumPy fallback (`scripts/img_pipeline.py match-hist`) maps per-channel CDFs (`np.searchsorted(ref_cdf, src_cdf)`).
- **Gray-World White Balance with Luminance Preservation**:
  Compute per-channel means `mR, mG, mB`, scale each channel by `(mean_gray / mC)` in `float32`, then re-normalize overall luminance `L_out` back to `L_in` (`gain = L_in / L_out`) before clamping `[0, 255]`. Run white balance *before* auto-tone.
- **Hue-Preserving Auto-Tone**: Convert to `LAB` or `HSL`, stretch `L` (`1%..99%` percentile clip) while leaving chroma channels untouched.

## 5. Hough Deskew & Inscribed Crop

For photos/scans where edge lines determine tilt (`scripts/img_pipeline.py deskew`):
```python
import cv2, numpy as np

gray = cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2GRAY)
edges = cv2.Canny(gray, 50, 150, apertureSize=3)
lines = cv2.HoughLines(edges, 1, np.pi / 720, 200)
angles = []
for line in (lines or [])[:200]:
    theta_deg = np.degrees(line[0][1]) - 90.0
    if abs(theta_deg) <= 30.0:
        angles.append(theta_deg)
    elif abs(abs(theta_deg) - 90.0) <= 30.0:
        angles.append(theta_deg - np.sign(theta_deg) * 90.0)
skew_deg = float(np.median(angles)) if angles else 0.0
# Rotate by -skew_deg when |skew_deg| >= 0.1 and <= 15.0
```
To crop out rotated corner wedges without hardcoding ratios (`|theta|` in radians on `W x H` with `W >= H`):
`new_w = (W * abs(cos(t)) - H * abs(sin(t))) / (cos(t)**2 - sin(t)**2)` and `new_h = (H * abs(cos(t)) - W * abs(sin(t))) / (cos(t)**2 - sin(t)**2)`.

## 6. Mask Edge Refinement & Color Decontamination

Use `scripts/img_pipeline.py refine-mask` for hairline/cutout edge cleanup:
- **Choke / Expand**: `cv2.erode` / `cv2.dilate` with elliptical kernel (`cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))`), or Pillow `ImageFilter.MinFilter(3)` / `MaxFilter(3)`.
- **Feather**: `cv2.GaussianBlur(alpha, (0, 0), sigma)` (optionally inward-only by intersecting with original mask so halos don't expand outward).
- **Alpha Color Decontamination** (removes white/green/dark background bleed inside semi-transparent edge pixels `0 < alpha < 0.98`):
  ```python
  safe_a = np.maximum(alpha, 0.08)[..., None]
  fg_rgb = np.clip((rgb - (1.0 - safe_a) * bg_rgb) / safe_a, 0.0, 1.0)
  ```
- **Chroma-Key Despill**: For edge pixels (`alpha < 252`) where the key channel (e.g. green) exceeds the max of the other two channels, clamp the spill channel to `max(other_channels) - 1`.

### 6b. Never Feather on High-Contrast Boundaries (Uniform-Zone Splicing)

Placing a soft Gaussian feather directly on top of a high-contrast silhouette boundary (white sleeve against dark trees, trouser leg against a dark foreground pot, jawline against bright sky) causes two classic composite artifacts:
- **Grey/dark blur bleed**: Background pixels bleed across the feather kernel into the foreground object (or vice versa).
- **Thin white "membrane" rims**: Eroding a color-transfer mask inward by `1–2px` leaves an un-colored rim right along the subject's outer edge.

**Fixes:**
1. **Move the splice seam `25–40px` inward into a uniform-texture zone** (plain cloth, smooth sky, flat wall) where source and target pixels already match (`ECC > 0.99`), keeping `alpha = 1.0` completely solid across the actual high-contrast edge.
2. **Extrapolate foreground RGB outward before frequency-separation blurs**: When running `GaussianBlur` on a masked object (e.g., transferring color onto a shirt), extrapolate inner object pixels `3–5px` outward using a normalized Gaussian weight before blurring so adjacent dark foliage/background never contaminates the blur kernel.
3. **Edge-aware continuous alpha + `multiply` tinting on outer rims**: On anti-aliased `2–3px` outer edges, use physical multiplicative tinting (`base * (target_low / base_low)`) gated by smooth luminance/chroma distance rather than hard-eroding the mask inward.

## 7. High-Throughput `libvips` & `sharp` Pipelines

Prefer `libvips` (`vipsthumbnail` / `vips`) or Node `sharp` over ImageMagick/Pillow for multi-megapixel or >50-file resize/convert batches (streaming tile memory + shrink-on-load):
- **`vipsthumbnail`** (strips ICC by default—pass `--export-profile` if color accuracy is needed):
  ```bash
  vipsthumbnail in.jpg --size 1920x1080 --output out.webp[Q=85]
  vipsthumbnail in.jpg --size 512x512 --export-profile /usr/share/color/icc/colord/sRGB.icc --output thumb.jpg[Q=82]
  vips resize in.png out.png 2.0 --kernel lanczos3
  ```
- **`sharp` (Node.js)**:
  ```js
  import sharp from 'sharp';
  await sharp(inputPath, { limitInputPixels: false })
    .rotate() // EXIF auto-orient
    .resize(1920, 1080, { fit: 'inside', withoutEnlargement: true, kernel: sharp.kernel.lanczos3 })
    .webp({ quality: 85, effort: 6, smartSubsample: true })
    .toFile(outputPath);
  ```
  For JPEG output from transparent sources via `sharp`, call `.flatten({ background: '#ffffff' }).jpeg({ quality: 90, chromaSubsampling: '4:4:4', mozjpeg: true, progressive: true })`.

## 8. Verification

```bash
python3 scripts/probe_image.py output.png --json
python3 scripts/img_pipeline.py verify --before input.png --after output.png --out work/verify_diff.png --json
```
Inspect `verify_diff.png` visually to confirm tone shifts, frequency-separation texture retention, deskew alignment, and clean mask edges.

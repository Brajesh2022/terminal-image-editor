# AI + Terminal Hybrid Precision Compositing

Use this playbook **only** when (1) your agent runtime has access to AI image generation/editing tools, (2) the task genuinely requires generative reconstruction (removing occluded people/clutter, replacing backgrounds, outpainting missing limbs/clothing, or rescuing messy candid photos), and (3) **the user has explicitly granted permission to use AI**.

> **Cross-link:** When the user wants a messy everyday photo rescued for social posting without looking fake or AI-edited, pair this mechanical compositing workflow with [`references/candid-photo-rescue.md`](candid-photo-rescue.md).

## Table of Contents
1. [Mandatory User Permission Gate & MCQ Discovery](#1-mandatory-user-permission-gate--mcq-discovery)
2. [Why Subject-First Half-Body Lock Beats Face-Only Swaps](#2-why-subject-first-half-body-lock-beats-face-only-swaps)
3. [The Subject-First Half-Body Lock Pipeline](#3-the-subject-first-half-body-lock-pipeline)
4. [Sub-Pixel Alignment (`SIFT` + `ECC` + Pure Similarity)](#4-sub-pixel-alignment-sift--ecc--pure-similarity)
5. [Seamless Restoration, Tone Matching & Uniform-Zone Splicing](#5-seamless-restoration-tone-matching--uniform-zone-splicing)
6. [Single-Pass Cloth/Scene Edits vs. Pigment Transfer](#6-single-pass-clothscene-edits-vs-pigment-transfer)
7. [Microscope QA Checklist (200%–400% Zoom)](#7-microscope-qa-checklist-200400-zoom)

---

## 1. Mandatory User Permission Gate & MCQ Discovery

Never invoke an AI image generation or cloud editing tool silently inside a terminal-image-editor task:

1. **Ask explicit permission first**: Briefly explain *why* pure CLI tools alone cannot reconstruct occluded anatomy/background cleanly and ask whether the user wants you to use an AI image tool combined with deterministic terminal restoration.
2. **Align on direction with concise MCQs** (use your agent's interactive multiple-choice question tool if available, or 2–4 short numbered questions):
   - **Identity lock**: Restore 100% real unmodified face/hair/neck/upper body via terminal tools (Recommended), or allow AI retouching?
   - **Realism & vibe**: Raw everyday candid smartphone realism (see `references/candid-photo-rescue.md`), clean editorial/portrait, or stylized?
   - **Setting / background**: What environment fits naturally (e.g., everyday rooftop/balcony, clean street, indoor wall, outdoor park)?
   - **Pose / framing**: Keep exact original posture/crop, gently straighten posture, or reframe (e.g., 3:4 / 4:5 portrait)?

---

## 2. Why Subject-First Half-Body Lock Beats Face-Only Swaps

Generating an AI body first and pasting only an inner face oval back onto it fails in two predictable ways:
1. **Identity drift at the head silhouette**: AI alters jawline width, cheek fullness, ears, neck width, and hair crown volume. Clipping a real inner face inside an AI jawline/hairline still feels like a different person.
2. **Head-to-body proportion mismatch & neck seams**: AI subtly widens shoulders or shrinks head scale; blending across human neck skin almost always looks pasted or uncanny.

**Fix:** Work **subject-first**: extract the user's continuous **real upper/half body** (full head + full hair + ear + neck + collar + shoulders + un-occluded torso/arms) *before* generating the scene, anchor AI generation directly to that real guide canvas, and restore real unmodified pixels at 0.0px offset (`ECC > 0.98`).

---

## 3. The Subject-First Half-Body Lock Pipeline

1. **Probe & inspect with a coordinate grid**:
   Run `scripts/probe_image.py` and save a full-resolution coordinate-gridded preview of the subject (`step1_grid.png`) so every mask point is grounded—never guessed.
2. **Extract the real continuous half-body**:
   Matte the un-occluded head, full hair, ears, neck, collar, shoulders, torso, and un-occluded arms using `rembg` (BiRefNet) or the zero-dependency OpenCV color-line matte + foreground decontamination in `references/cutouts-selections-ocr.md` (Section 4b). Verify on pale sky, black, white, and `#ff00ff` magenta.
3. **Optional gentle posture fix via PURE rigid rotation**:
   Measure the shoulder slope (`atan2(dy, dx)`). If the subject is leaning awkwardly, apply a **single rigid rotation** (e.g., `+6°` to `+10°` CCW) to the *entire* continuous real half-body as one unit—never warp or stretch face/neck relative to shoulders.
4. **Stage on a clean neutral guide canvas (`work/guide_canvas.png`)**:
   Place the real straightened half-body at the exact target aspect ratio and framing (e.g., `1080×1440` for 3:4 portrait) on a clean neutral backdrop.
5. **Single-pass AI scene & occlusion completion**:
   Pass `guide_canvas.png` to the AI image editor with explicit instructions:
   - Lock the subject's exact position, scale, posture, and proportions.
   - Complete **only** occluded limbs/lower clothing and build the requested scene/lighting around the locked subject.
   - Match the original photo's exact lighting direction and camera optics (see `references/candid-photo-rescue.md` for anti-AI realism prompts).
6. **Sub-pixel lock & terminal restoration**:
   Align the full-resolution clean real cutout back onto the generated output in a **single Lanczos pass** (no double resampling) and composite cleanly.

---

## 4. Sub-Pixel Alignment (`SIFT` + `ECC` + Pure Similarity)

Always lock geometric restoration to a **pure similarity transform** (uniform scale + rotation + translation — **zero shear, zero non-uniform stretch**) so facial structure and proportions stay 100.00% true:

```python
import cv2, numpy as np

# 1. Estimate initial pure similarity (scale + rot + trans) via SIFT + RANSAC:
sift = cv2.SIFT_create(nfeatures=5000)
kp1, des1 = sift.detectAndCompute(gray_real, real_fg_mask)
kp2, des2 = sift.detectAndCompute(gray_gen, cv2.dilate(real_fg_mask, np.ones((41, 41), np.uint8)))
matches = cv2.BFMatcher(cv2.NORM_L2).knnMatch(des1, des2, k=2)
good = [m for m, n in matches if m.distance < 0.72 * n.distance]
pts1 = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
pts2 = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
M_sim, inliers = cv2.estimateAffinePartial2D(pts1, pts2, method=cv2.RANSAC, ransacReprojThreshold=4.0)

# 2. Sub-pixel Euclidean refinement with ECC over core subject ROI:
warped_init = cv2.warpAffine(real_bgr, M_sim, (vw, vh), flags=cv2.INTER_LANCZOS4)
warp_ecc = np.eye(2, 3, dtype=np.float32)
cc, warp_ecc = cv2.findTransformECC(
    gray_gen[y0:y1, x0:x1],
    cv2.cvtColor(warped_init[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY),
    warp_ecc, cv2.MOTION_EUCLIDEAN,
    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6),
    inputMask=core_mask[y0:y1, x0:x1],
)

# 3. Combine into ONE single-pass orthonormal similarity matrix (zero double resample, zero shear):
# Enforce scale_x == scale_y == 0.5 * (hypot(a00, a10) + hypot(a01, a11)) before final cv2.warpAffine!
```

**Verification gate:** Always inspect a `50/50` alpha overlay and checkerboard montage before compositing. Expect `ECC >= 0.98` when anchored to a subject-first guide canvas (or `>= 0.80` on a head-only match).

---

## 5. Seamless Restoration, Tone Matching & Uniform-Zone Splicing

- **Where to place the blend seam (CRITICAL)**:
  - **Best:** Blend inside a **uniform-texture zone** (plain cotton fabric on mid-torso/mid-sleeve, or open plain sky) where both frames match (`ECC > 0.99`).
  - **When restoring head + neck onto an already-proportion-locked body:** Cut cleanly *inside* the open collar V-line (protecting bright collar fabric via LAB `L*` threshold) so zero pixels of outer clothes borders are disturbed.
  - **NEVER feather across a high-contrast boundary** (e.g., white sleeve against dark foliage, leg against a foreground object, jaw against bright sky)—doing so creates visible grey blur smears or thin white membrane rims. Move the seam 25–40px inward into uniform texture so the actual high-contrast edge stays `alpha = 1.0` crisp!
- **LAB Illumination & White-Balance Match**:
  Measure mean LAB `(L*, a*, b*)` strictly over the skin or cloth junction ring (excluding dark sunglasses, hair, or background). Apply a gentle shift (`strength_L ≈ 0.35–0.75`, `strength_ab ≈ 0.35–0.55`) so outdoor daylight matches without darkening the face or washing out real colors.
- **Optical Sharpness & Sensor Grain Harmonization**:
  Compare `cv2.Laplacian(gray, cv2.CV_32F).var()` between real restored pixels and generated surroundings. Apply light unsharp matching if needed (`amount <= 0.22`, `sigma = 1.0`), then add subtle uniform zero-mean Gaussian CMOS micro-grain (`sigma = 0.9–1.15`) across the final composite so the whole frame shares one cohesive camera sensor texture.
- **Targeted Local Patch Splices (Zero Global Degradation)**:
  When fixing a small background object (e.g., moving a prop, cleaning a collar smudge) after a master image is approved:
  1. Never replace the entire master with a re-encoded AI pass.
  2. ECC-align the patch pass to the master (`align_mask` excluding the edited region), splice **strictly** inside the local region (placing seam edges inside uniform adjacent texture), and programmatically assert `max(absdiff(out, master)) == 0` over the untouched face, hair, hands, and hero regions!

---

## 6. Single-Pass Cloth/Scene Edits vs. Pigment Transfer

- **Prefer single-pass generation for heavy clothing changes** (adding vivid Holi gulal, changing fabric color/patterns) while restoring **only** the unmodified real head/hair/neck inside the collar. Overlaying a newly colored cloth onto a slightly shifted (`1–3px`) original white cloth via opacity masks causes double-cloth blur and thin translucent membrane rims.
- **If frequency-separated color/pigment transfer is required**, extrapolate the inner cloth color outward by `3–5px` *before* Gaussian blurring (so adjacent dark trees/walls never bleed into the blur kernel), and use edge-aware `multiply` tinting on the outer anti-aliased boundary instead of inward mask erosion.

---

## 7. Microscope QA Checklist (200%–400% Zoom)

Before delivering any hybrid composite, visually inspect zoomed crops (`200%–400%` `INTER_NEAREST`) of every critical zone:
1. **Hair & crown edge against sky/trees**: Zero chroma spill, zero detached 2px wall specks, zero AI ghost hair peeking behind real hair.
2. **Jawline, ear, and inner collar corners**: Zero sky bleed, zero leftover original collar flap, zero notch/smudge where neck meets collar.
3. **Hands & fingers**: Exact 5 natural fingers, anatomically plausible grip on props/railings, zero cuff bleed.
4. **High-contrast object overlaps** (sleeves vs. foliage, legs vs. foreground props): Razor-sharp native edge with zero grey feather blur or thin white membrane rim.
5. **Identity proof**: Side-by-side crop comparing original photo vs. final output confirming identical facial structure, hair volume, expression, and proportions.
6. **Zero-degradation check**: Print max pixel diff over protected regions when splicing local patches onto an approved master.

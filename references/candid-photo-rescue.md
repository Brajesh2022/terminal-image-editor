# Candid Photo Rescue ("Anti-AI-Look" Playbook)

Use this playbook when a user wants to rescue a messy real-world smartphone photo for social posting (removing bystanders/crowds, fixing cluttered or unattractive backgrounds, improving posture/framing, or adding natural event touches) **without anyone being able to tell it was edited**.

> **Cross-link:** Execute all geometric locking, real-identity restoration, uniform-zone splicing, and 200%–400% zoom QA using [`references/ai-terminal-hybrid.md`](ai-terminal-hybrid.md).

## Table of Contents
1. [The Core Philosophy: Stealth Realism Over AI Glamour](#1-the-core-philosophy-stealth-realism-over-ai-glamour)
2. [Pre-Edit MCQ Discovery Protocol](#2-pre-edit-mcq-discovery-protocol)
3. [Anti-AI Realism Rules (Prompt & Grade Guardrails)](#3-anti-ai-realism-rules-prompt--grade-guardrails)
4. [Natural Pose, Hands & Grounded Props](#4-natural-pose-hands--grounded-props)
5. [Real-World Smartphone Camera Matching](#5-real-world-smartphone-camera-matching)
6. [Final Authenticity Audit](#6-final-authenticity-audit)

---

## 1. The Core Philosophy: Stealth Realism Over AI Glamour

Default AI image editors ruin candid photos by making them look **too polished, too cinematic, and too royal**—immediately exposing the edit to friends and followers.

The goal of Candid Photo Rescue is the exact opposite:
- Preserve **100% of the subject's real identity, proportions, skin texture, and authentic imperfections** (via Subject-First Half-Body Lock in `references/ai-terminal-hybrid.md`).
- Replace messy elements with **clean, relatable, everyday real-world surroundings** that match the original photo's exact time of day, weather, and phone camera optics.
- Make the final image look like a genuinely good candid shot taken on the user's own smartphone—never like a studio portrait, stock photo, or movie poster.

---

## 2. Pre-Edit MCQ Discovery Protocol

Before editing (and **while asking explicit permission to use AI tools** per `references/ai-terminal-hybrid.md`), clarify direction with 2–4 fast multiple-choice questions so you do not guess wrong:

1. **Permission & identity lock**:
   - *"Can I use an AI image tool for the background/cleanup, then use local terminal tools (OpenCV) to lock and transplant your exact real face/hair/upper body back so your expression and proportions stay 100% real?"*
2. **Target vibe / setting**:
   - Everyday home terrace / balcony / clean neighborhood backdrop *(Recommended for candid realism)*
   - Clean outdoor park / street / cafe background
   - Simple clean painted indoor/outdoor wall
3. **Posture & framing**:
   - 3:4 or 4:5 vertical portrait (mid-thigh/knees up — best for social feeds, avoids awkward barefoot/shoe reconstruction)
   - Full-body standing shot
   - Keep exact original crop & posture
4. **Occasion / natural touches** (when relevant, e.g., festivals, travel, events):
   - Keep outfit/colors completely as-is
   - Lightly enhance natural occasion details (e.g., organic Holi gulal dust, slightly clearer natural sky) without overdoing it

---

## 3. Anti-AI Realism Rules (Prompt & Grade Guardrails)

### Always Include (What Makes a Photo Look 100% Real)
- **Relatable everyday architecture**: Clean modern middle-class house rooftop/terrace, normal painted concrete/plaster with subtle real-world micro-texture, standard iron/steel railings, ordinary terracotta/ceramic potted plants, neighborhood buildings/trees in the distance.
- **Exact lighting match**: Read the original photo's timestamp/EXIF and shadows first! Match flat overcast/late-afternoon diffused daylight, open shade, or indoor fluorescent lighting faithfully—never invent dramatic directional sunlight that contradicts the shadows on the subject's face and clothes.
- **Realistic smartphone depth of field**: Deep focus typical of a `f/1.8–f/2.2` phone sensor—only gentle natural distance softness on far buildings/trees, **never** heavy creamy `f/1.2` DSLR bokeh.
- **Everyday candid colors**: Slightly flat-ish, natural smartphone color science with authentic muted tones and subtle CMOS sensor grain.

### Strictly Ban (Instant "Fake AI" Giveaways)
- Royal palaces, carved stone havelis, luxury resorts, immaculate architectural renders.
- Dramatic golden-hour sunset rim lighting or artificial lens flares when the source is diffused afternoon daylight.
- Heavy cinematic teal-and-orange color grading, HDR haloing, or neon oversaturation.
- Floating/exploding powder clouds, fairy-light bokeh explosions, studio spotlights, or airbrushed plastic skin.
- Crisp clipart-like patterns (e.g., neat stamped handprints on Holi clothes instead of organically rubbed, patchy dry powder).

---

## 4. Natural Pose, Hands & Grounded Props

Removing a bystander often leaves an awkward floating arm (e.g., a hand that was resting on someone's shoulder or a chair):
- **Follow the subject's existing arm vector**: Place a natural waist/chest-high support right where the arm already reaches (a sleek iron terrace railing, concrete parapet corner, balcony ledge, or veranda pillar) so the resting hand looks effortless and physically motivated.
- **Fix leaning posture rigidly**: If the subject leaned toward a removed person, apply a single gentle rigid rotation (`5°–10°`) to the entire extracted real half-body before outpainting so shoulders level naturally without distorting proportions.
- **Respect physical geometry & foreground/background depth**:
  - Props must sit solidly on real floors/surfaces with soft ambient contact shadows—never awkwardly perched on narrow railing curbs or floating in midair.
  - Use depth overlap intentionally (e.g., placing a floor potted plant tucked slightly *behind* a leg against a wall, naturally cropped at the bottom edge of the frame) to justify natural standing distance and ground the subject inside the scene.
- **Protect clothing continuity**: Explicitly specify full lower garments (e.g., matching white cotton pajama trousers below a kurta hem) so generative models never invent bare legs or mismatched shoes.

---

## 5. Real-World Smartphone Camera Matching

After restoring the subject's real head/half-body via `references/ai-terminal-hybrid.md`:
1. **Exposure & color harmony**: Match subtle global LAB `(L*, a*, b*)` bias gently so the real subject matches the scene's ambient light without crushing highlights or darkening the face.
2. **Subtle sky realism**: If an overcast sky feels too washed-out grey, grade *only* the border-connected sky above the treeline/rooftops into a gentle, pale natural afternoon blue gradient (preserving cloud brightness variations and protecting dark hair wisps via luminance gating).
3. **Cohesive micro-sharpness & CMOS grain**: Match Laplacian acutance between real and generated regions, then add tiny uniform zero-mean Gaussian sensor noise (`sigma = 0.8–1.1`) across the entire deliverable so no single region looks smoother or sharper than the rest.
4. **Social-ready export**: Export at clean `1080×1440` (3:4) or `1080×1350` (4:5) high-quality JPEG (`quality=95`, `subsampling=0` / 4:4:4) so social platforms don't upscale or smear fine details.

---

## 6. Final Authenticity Audit

Pass all 5 checks before handing off the photo:
1. **The "Friend Test"**: Would a close friend who knows the user in real life immediately recognize them as 100% themselves without pausing?
2. **Zero AI polish**: Does the lighting, depth of field, sky, and architecture look completely ordinary and un-staged?
3. **Physical logic**: Do hands, feet/legs, railings, shadows, and floor props make 100% physical sense?
4. **No edit borders**: At 200%–400% zoom, are sleeve edges, collar corners, hair wisps, and leg-to-prop overlaps razor-clean with zero white membrane rims or grey blur smears?
5. **Original-vs-Final proof**: Deliver a clean side-by-side crop showing the user's untouched real head/expression next to the final result.

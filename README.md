# Terminal Image Editor — Agent Skill

[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-SKILL.md-black)](https://skills.sh)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A deterministic, Photoshop-grade **Agent Skill** for editing, compositing, retouching, color-grading, cutting out, upscaling, vectorizing, and verifying images via local CLI tools (**ImageMagick 7**, **Python Pillow/NumPy/OpenCV/scikit-image**, **libvips/sharp**, **GIMP**, **G'MIC**, **darktable-cli**, **FFmpeg**, **rembg**, **Real-ESRGAN**, **Inkscape**, **resvg**, **vtracer**, **Playwright**, **ExifTool**) — plus **optional, permission-gated AI + Terminal Hybrid compositing** and a battle-tested **Candid Photo Rescue ("Anti-AI-Look")** playbook.

Works across **Google Antigravity**, **Claude Code**, **OpenAI Codex**, **GitHub Copilot**, **Cursor**, **Gemini CLI**, **OpenCode**, and any agent supporting the open `SKILL.md` / `.agents/skills` standard.

---

## Quick Install

### Option 1: Universal Skills CLI (`skills.sh` — Recommended)

Install into any detected coding agent (20+ agents supported) with one command:

```bash
# Global install (available across all projects):
npx skills add Brajesh2022/terminal-image-editor -g

# Or project-local install:
npx skills add Brajesh2022/terminal-image-editor

# Preview skill metadata without installing:
npx skills add Brajesh2022/terminal-image-editor --list
```

Target a specific agent directly:

```bash
npx skills add Brajesh2022/terminal-image-editor -a antigravity -g
npx skills add Brajesh2022/terminal-image-editor -a claude-code -g
npx skills add Brajesh2022/terminal-image-editor -a codex -g
```

### Option 2: Zero-Node `install.sh` (Canonical Copy + Symlinks)

No Node.js required. Installs **one canonical copy** into `~/.agents/skills/terminal-image-editor` and cleanly symlinks into your detected agents (zero duplicate drift):

```bash
# Auto-detect installed agents globally:
curl -fsSL https://raw.githubusercontent.com/Brajesh2022/terminal-image-editor/main/install.sh | bash

# Link into ALL major agents (Antigravity, Claude Code, Codex, Copilot, Cursor, Gemini CLI):
curl -fsSL https://raw.githubusercontent.com/Brajesh2022/terminal-image-editor/main/install.sh | bash -s -- --all

# Project-local install into ./.agents/skills/ (plus detected project agent dirs):
curl -fsSL https://raw.githubusercontent.com/Brajesh2022/terminal-image-editor/main/install.sh | bash -s -- --project

# Pick specific agents:
curl -fsSL https://raw.githubusercontent.com/Brajesh2022/terminal-image-editor/main/install.sh | bash -s -- --antigravity --claude --codex

# Uninstall cleanly:
curl -fsSL https://raw.githubusercontent.com/Brajesh2022/terminal-image-editor/main/install.sh | bash -s -- --uninstall
```

### Option 3: Manual Install

Clone or copy this repository folder into your agent's skills directory (see table below) so `SKILL.md` sits at `<skills-dir>/terminal-image-editor/SKILL.md`.

---

## Cross-Agent Skill Directories

| Agent | Global Directory | Project Directory |
| :--- | :--- | :--- |
| **Universal Cross-Agent Standard** *(Codex, Copilot CLI, OpenCode, Amp, Cline)* | `~/.agents/skills/terminal-image-editor/` | `.agents/skills/terminal-image-editor/` |
| **Google Antigravity** *(IDE / App / CLI)* | `~/.gemini/config/skills/terminal-image-editor/` | `.agents/skills/terminal-image-editor/` |
| **Claude Code** | `~/.claude/skills/terminal-image-editor/` | `.claude/skills/terminal-image-editor/` |
| **OpenAI Codex** | `~/.agents/skills/terminal-image-editor/` | `.agents/skills/terminal-image-editor/` |
| **GitHub Copilot** | `~/.copilot/skills/terminal-image-editor/` *(also reads `~/.agents/skills`)* | `.github/skills/terminal-image-editor/` *(also reads `.agents/skills`)* |
| **Cursor** | `~/.cursor/skills/terminal-image-editor/` | `.cursor/skills/terminal-image-editor/` |
| **Gemini CLI** | `~/.gemini/skills/terminal-image-editor/` | `.gemini/skills/terminal-image-editor/` |

> **Why canonical copy + symlinks?** Keeping one canonical folder in `~/.agents/skills/terminal-image-editor` and symlinking agent-specific roots avoids version drift and multi-root collisions.

---

## Key Capabilities

### 1. Deterministic Local CLI Editing (Default — Zero Cloud APIs)
- **Non-destructive numbered staging** (`01_oriented.png`, `02_base.miff`, ...) with lossless intermediates.
- **Probe-first & grounded spatial selections** — EXIF orientation baking, ICC safety, YOLO/OCR/coordinate-gridded masks (never blind `(x, y)` guessing).
- **Photoshop-grade local pipelines**: ImageMagick 7 layer stacks & blend modes, Python/OpenCV frequency separation, LAB/HSV/CMYK math, custom curves & levels, Hough deskew, `darktable-cli` RAW development, FFmpeg `.cube` 3D LUTs, `libvips`/`sharp` batching, `Real-ESRGAN` upscaling, and crisp HTML/CSS/SVG rendering via Playwright/Inkscape/resvg.
- **Zero-dependency OpenCV color-line hair matting + foreground decontamination** fallback when `rembg`/BiRefNet isn't installed in a bare VM.
- **Battle-tested compositing safeguards** including the **Never Feather on High-Contrast Boundaries** rule (uniform-zone splicing + outward color extrapolation to eliminate white membrane rims and grey blur smears).

### 2. Optional Permission-Gated AI + Terminal Hybrid (`references/ai-terminal-hybrid.md`)
When an agent has AI image generation tools **and** the user explicitly grants permission:
- **Mandatory Permission Gate + MCQ Discovery**: Asks explicit user consent before invoking AI and uses concise multiple-choice questions to align on realism level, setting, posture, and identity locking.
- **Subject-First Half-Body Lock**: Extracts the user's continuous real upper/half body (full head, hair, ear, neck, collar, shoulders) *first*, applies optional gentle rigid posture rotation, anchors single-pass AI generation to that exact guide canvas, and restores unmodified real pixels via **SIFT + ECC pure similarity** (strict uniform scale + rotation, zero shear/stretch).
- **Zero-Degradation Local Patch Splicing**: Fixes localized props/details by splicing only the changed patch onto the untouched master (`max diff = 0` on protected face/hair/hands).
- **200%–400% Microscope Visual QA**: Mandatory zoomed inspection of hair edges, jawline, collar folds, cuffs, hands, and foreground overlaps.

### 3. Candid Photo Rescue — "Anti-AI-Look" Playbook (`references/candid-photo-rescue.md`)
Designed specifically for rescuing messy real-world smartphone photos for social posting **without looking fake or AI-polished**:
- Matches exact flat/diffused smartphone daylight, deep phone depth of field (no creamy fake DSLR bokeh), subtle CMOS sensor grain, and relatable everyday architecture.
- Explicitly bans AI giveaways (royal palaces, unrequested golden-hour glow, cinematic teal-and-orange HDR, airbrushed skin, floating powder clouds).

---

## Repository Layout

```text
terminal-image-editor/
├── SKILL.md                                  # Core skill definition, routing matrix, & verification loop
├── README.md                                 # Documentation & installation guide
├── install.sh                                # Cross-agent installer (canonical copy + symlinks)
├── LICENSE                                   # MIT License
├── references/
│   ├── imagemagick-layers-masks.md           # IM7 stacks, blend modes, masks, morphology, -distort
│   ├── python-opencv-retouching.md           # LAB/HSV/CMYK, curves, freq-sep, uniform-zone splicing, libvips/sharp
│   ├── cutouts-selections-ocr.md             # rembg/BiRefNet, YOLO/OCR, OpenCV color-line hair matting & despill
│   ├── color-grading-raw-luts.md             # darktable-cli RAW, FFmpeg 3D LUTs, ExifTool, compression
│   ├── vectors-html-typography.md            # Inkscape, resvg, vtracer, Playwright HTML/CSS/SVG rendering
│   ├── gimp-gmic-upscaling.md                # GIMP batch, G'MIC inpainting, Real-ESRGAN super-resolution
│   ├── ai-terminal-hybrid.md                 # Permission-gated AI+Terminal Subject-First Half-Body Lock
│   └── candid-photo-rescue.md                # Anti-AI-Look everyday smartphone photo rescue playbook
└── scripts/
    ├── doctor.py                             # Inspect installed CLI tools & Python packages (--json)
    ├── probe_image.py                        # Extract oriented dimensions, DPI, bit depth, ICC, EXIF, alpha
    ├── img_pipeline.py                       # Non-destructive Pillow/NumPy/OpenCV CLI pipeline
    └── render_html_asset.py                  # Headless Playwright HTML/CSS/SVG rasterizer
```

---

## Checking Local Tool Dependencies

After installing, run the bundled doctor script to see which local engines are available on your machine:

```bash
python3 ~/.agents/skills/terminal-image-editor/scripts/doctor.py --json
```

Minimal Python stack for core OpenCV/NumPy/Pillow workflows (including color-line hair matting and SIFT+ECC alignment):

```bash
pip install pillow numpy opencv-python-headless scipy
```

---

## License

MIT © [Brajesh2022](https://github.com/Brajesh2022)

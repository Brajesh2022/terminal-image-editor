#!/usr/bin/env bash
# Universal cross-agent installer for the terminal-image-editor Agent Skill.
# Installs one canonical copy into ~/.agents/skills/terminal-image-editor (or
# ./.agents/skills/terminal-image-editor with --project) and symlinks into
# detected or explicitly requested agent skill directories.
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/Brajesh2022/terminal-image-editor/main/install.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/Brajesh2022/terminal-image-editor/main/install.sh | bash -s -- --all
#   ./install.sh --project --claude --antigravity
#   ./install.sh --uninstall

set -euo pipefail

SKILL_NAME="terminal-image-editor"
REPO_OWNER="Brajesh2022"
REPO_NAME="terminal-image-editor"
BRANCH="${BRANCH:-main}"
TARBALL_URL="https://github.com/${REPO_OWNER}/${REPO_NAME}/archive/refs/heads/${BRANCH}.tar.gz"

SCOPE="global"       # global | project
MODE="auto"          # auto | all | explicit
ACTION="install"     # install | uninstall
EXPLICIT_AGENTS=()

usage() {
  cat <<'EOF'
terminal-image-editor skill installer

Usage:
  install.sh [OPTIONS]

Scope:
  -g, --global        Install globally for all projects (default)
  -p, --project       Install into the current workspace directory

Target agents (default: auto-detect installed agents + canonical .agents/skills):
  --all               Link into ALL supported agent directories
  --agents            Universal ~/.agents/skills (or ./.agents/skills) only
  --antigravity       Google Antigravity (~/.gemini/config/skills or ./.agents/skills)
  --claude            Claude Code (~/.claude/skills or ./.claude/skills)
  --codex             OpenAI Codex (~/.agents/skills or ./.agents/skills)
  --copilot           GitHub Copilot (~/.copilot/skills or ./.github/skills)
  --cursor            Cursor (~/.cursor/skills or ./.cursor/skills)
  --gemini            Gemini CLI (~/.gemini/skills or ./.gemini/skills)

Actions:
  --uninstall         Remove canonical skill copy and symlinks for chosen scope
  -h, --help          Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -g|--global)   SCOPE="global" ;;
    -p|--project)  SCOPE="project" ;;
    --all)         MODE="all" ;;
    --agents)      MODE="explicit"; EXPLICIT_AGENTS+=("agents") ;;
    --antigravity) MODE="explicit"; EXPLICIT_AGENTS+=("antigravity") ;;
    --claude)      MODE="explicit"; EXPLICIT_AGENTS+=("claude") ;;
    --codex)       MODE="explicit"; EXPLICIT_AGENTS+=("codex") ;;
    --copilot)     MODE="explicit"; EXPLICIT_AGENTS+=("copilot") ;;
    --cursor)      MODE="explicit"; EXPLICIT_AGENTS+=("cursor") ;;
    --gemini)      MODE="explicit"; EXPLICIT_AGENTS+=("gemini") ;;
    --uninstall)   ACTION="uninstall" ;;
    -h|--help)     usage; exit 0 ;;
    *)             echo "Unknown option: $1" >&2; usage; exit 1 ;;
  esac
  shift
done

if [[ "$SCOPE" == "global" ]]; then
  CANONICAL_BASE="${HOME}/.agents/skills"
else
  CANONICAL_BASE="$(pwd)/.agents/skills"
fi
CANONICAL_DIR="${CANONICAL_BASE}/${SKILL_NAME}"

agent_dir() {
  local agent="$1"
  if [[ "$SCOPE" == "global" ]]; then
    case "$agent" in
      agents|codex) echo "${HOME}/.agents/skills" ;;
      antigravity)  echo "${HOME}/.gemini/config/skills" ;;
      claude)       echo "${HOME}/.claude/skills" ;;
      copilot)      echo "${HOME}/.copilot/skills" ;;
      cursor)       echo "${HOME}/.cursor/skills" ;;
      gemini)       echo "${HOME}/.gemini/skills" ;;
    esac
  else
    case "$agent" in
      agents|codex|antigravity) echo "$(pwd)/.agents/skills" ;;
      claude)       echo "$(pwd)/.claude/skills" ;;
      copilot)      echo "$(pwd)/.github/skills" ;;
      cursor)       echo "$(pwd)/.cursor/skills" ;;
      gemini)       echo "$(pwd)/.gemini/skills" ;;
    esac
  fi
}

detect_agents() {
  local detected=("agents")
  if [[ "$SCOPE" == "global" ]]; then
    [[ -d "${HOME}/.gemini/config" || -d "${HOME}/.gemini/antigravity" ]] && detected+=("antigravity")
    [[ -d "${HOME}/.claude" ]] && detected+=("claude")
    [[ -d "${HOME}/.copilot" ]] && detected+=("copilot")
    [[ -d "${HOME}/.cursor" ]] && detected+=("cursor")
    [[ -d "${HOME}/.gemini" ]] && detected+=("gemini")
  else
    [[ -d "$(pwd)/.claude" ]] && detected+=("claude")
    [[ -d "$(pwd)/.github" ]] && detected+=("copilot")
    [[ -d "$(pwd)/.cursor" ]] && detected+=("cursor")
    [[ -d "$(pwd)/.gemini" ]] && detected+=("gemini")
  fi
  printf '%s\n' "${detected[@]}"
}

collect_targets() {
  if [[ "$MODE" == "all" ]]; then
    printf '%s\n' agents antigravity claude codex copilot cursor gemini
  elif [[ "$MODE" == "explicit" ]]; then
    printf '%s\n' "${EXPLICIT_AGENTS[@]}"
  else
    detect_agents
  fi
}

if [[ "$ACTION" == "uninstall" ]]; then
  echo "Uninstalling ${SKILL_NAME} (${SCOPE} scope)..."
  for a in agents antigravity claude codex copilot cursor gemini; do
    d="$(agent_dir "$a")/${SKILL_NAME}"
    if [[ -L "$d" ]]; then
      rm -f "$d"
      echo "  Removed symlink: $d"
    fi
  done
  if [[ -d "$CANONICAL_DIR" ]]; then
    rm -rf "$CANONICAL_DIR"
    echo "  Removed canonical dir: $CANONICAL_DIR"
  fi
  echo "Done."
  exit 0
fi

# Locate source skill directory (local repo checkout or download tarball)
TMP_DIR=""
cleanup() {
  if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup EXIT

SCRIPT_DIR=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

if [[ -n "$SCRIPT_DIR" && -f "${SCRIPT_DIR}/SKILL.md" ]]; then
  SRC_DIR="$SCRIPT_DIR"
else
  TMP_DIR="$(mktemp -d)"
  echo "Downloading ${REPO_OWNER}/${REPO_NAME} (${BRANCH})..."
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$TARBALL_URL" | tar -xz -C "$TMP_DIR"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- "$TARBALL_URL" | tar -xz -C "$TMP_DIR"
  else
    echo "Error: curl or wget is required to download the skill." >&2
    exit 1
  fi
  SRC_DIR="${TMP_DIR}/${REPO_NAME}-${BRANCH}"
fi

if [[ ! -f "${SRC_DIR}/SKILL.md" ]]; then
  echo "Error: SKILL.md not found in ${SRC_DIR}" >&2
  exit 1
fi

# Install canonical skill files
mkdir -p "$CANONICAL_DIR"
rm -rf "${CANONICAL_DIR}/references" "${CANONICAL_DIR}/scripts"
cp "${SRC_DIR}/SKILL.md" "${CANONICAL_DIR}/SKILL.md"
[[ -f "${SRC_DIR}/LICENSE" ]] && cp "${SRC_DIR}/LICENSE" "${CANONICAL_DIR}/LICENSE"
[[ -d "${SRC_DIR}/references" ]] && cp -R "${SRC_DIR}/references" "${CANONICAL_DIR}/references"
[[ -d "${SRC_DIR}/scripts" ]] && cp -R "${SRC_DIR}/scripts" "${CANONICAL_DIR}/scripts"
chmod +x "${CANONICAL_DIR}"/scripts/*.py 2>/dev/null || true

echo "Installed canonical skill: ${CANONICAL_DIR}"

# Symlink into target agent directories (skipping duplicates / canonical dir itself)
SEEN_DIRS="|${CANONICAL_BASE}|"
while IFS= read -r agent; do
  [[ -z "$agent" ]] && continue
  base="$(agent_dir "$agent")"
  if [[ "$SEEN_DIRS" == *"|${base}|"* ]]; then
    continue
  fi
  SEEN_DIRS="${SEEN_DIRS}${base}|"
  mkdir -p "$base"
  target="${base}/${SKILL_NAME}"
  if [[ -L "$target" ]]; then
    rm -f "$target"
  elif [[ -e "$target" ]]; then
    rm -rf "$target"
  fi
  ln -s "$CANONICAL_DIR" "$target"
  echo "  Linked (${agent}): ${target} -> ${CANONICAL_DIR}"
done < <(collect_targets)

echo ""
echo "Success! '${SKILL_NAME}' is ready (${SCOPE} scope)."
echo "Tip: Run 'python3 ${CANONICAL_DIR}/scripts/doctor.py --json' to inspect installed CLI image tools."

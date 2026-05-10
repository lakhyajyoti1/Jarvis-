#!/data/data/com.termux/files/usr/bin/bash
# ============================================================
#  AI Voice Assistant – Termux Setup Script
#  Run once:  bash setup.sh
# ============================================================

set -e   # exit on first error

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

info()  { echo -e "${CYAN}[INFO]${RESET}  $*"; }
ok()    { echo -e "${GREEN}[OK]${RESET}    $*"; }
warn()  { echo -e "${YELLOW}[WARN]${RESET}  $*"; }
err()   { echo -e "${RED}[ERROR]${RESET} $*"; exit 1; }
step()  { echo -e "\n${BOLD}${CYAN}── $* ──${RESET}"; }

# ── Banner ────────────────────────────────────────────────────────────────────
echo -e "${CYAN}${BOLD}"
echo "  ╔══════════════════════════════════════════╗"
echo "  ║   AI Voice Assistant – Termux Installer  ║"
echo "  ╚══════════════════════════════════════════╝"
echo -e "${RESET}"

# ── 1. Termux storage permission ──────────────────────────────────────────────
step "Storage permission"
if [ ! -d "$HOME/storage" ]; then
    info "Requesting Termux storage access…"
    termux-setup-storage
    sleep 2
else
    ok "Storage already set up"
fi

# ── 2. System packages ────────────────────────────────────────────────────────
step "System packages (apt)"
info "Updating package list…"
pkg update -y -o Dpkg::Options::="--force-confnew" 2>/dev/null || true
pkg upgrade -y  2>/dev/null || true

info "Installing required packages…"
pkg install -y \
    python \
    python-pip \
    portaudio \
    espeak \
    ffmpeg \
    clang \
    make \
    libffi \
    openssl \
    rust \
    binutils \
    2>/dev/null || warn "Some packages may have already been installed or not found"

ok "System packages done"

# ── 3. Microphone permission (Termux:API) ─────────────────────────────────────
step "Microphone / Termux:API"
if ! command -v termux-microphone-record &>/dev/null; then
    warn "termux-api package not found. Installing…"
    pkg install -y termux-api 2>/dev/null || true
    echo ""
    warn "ACTION REQUIRED:"
    warn "  1. Install the 'Termux:API' companion app from F-Droid or Play Store."
    warn "  2. Open Android Settings → Apps → Termux:API → Permissions → allow Microphone."
    warn "  3. Then re-run:  bash setup.sh"
    echo ""
fi

# ── 4. Python virtual environment ─────────────────────────────────────────────
step "Python virtual environment"
VENV_DIR="$HOME/ai-assistant-venv"
if [ ! -d "$VENV_DIR" ]; then
    python -m venv "$VENV_DIR"
    ok "Created venv at $VENV_DIR"
else
    ok "Venv already exists"
fi

# Activate
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

# ── 5. Python dependencies ────────────────────────────────────────────────────
step "Python packages (pip)"
pip install --upgrade pip wheel setuptools --quiet

info "Installing anthropic SDK…"
pip install anthropic --quiet

info "Installing SpeechRecognition…"
pip install SpeechRecognition --quiet

info "Installing pyttsx3 (TTS)…"
pip install pyttsx3 --quiet || warn "pyttsx3 failed; will use espeak fallback"

info "Installing pyaudio (microphone input)…"
pip install pyaudio --quiet || {
    warn "pyaudio pip install failed; trying manual build…"
    # Termux sometimes needs this
    CFLAGS="-I$PREFIX/include" LDFLAGS="-L$PREFIX/lib" \
        pip install pyaudio --quiet || \
        warn "pyaudio install failed – voice input will be unavailable. Text mode will still work."
}

ok "Python packages done"

# ── 6. Launcher script ────────────────────────────────────────────────────────
step "Creating launcher"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LAUNCHER="$HOME/run_assistant.sh"

cat > "$LAUNCHER" <<LAUNCHER_EOF
#!/data/data/com.termux/files/usr/bin/bash
# AI Voice Assistant Launcher
source "$VENV_DIR/bin/activate"
cd "$SCRIPT_DIR"
python assistant.py "\$@"
LAUNCHER_EOF

chmod +x "$LAUNCHER"
ok "Launcher created: $LAUNCHER"

# ── 7. Optional: desktop shortcut alias ───────────────────────────────────────
BASHRC="$HOME/.bashrc"
if ! grep -q "alias assistant=" "$BASHRC" 2>/dev/null; then
    echo "" >> "$BASHRC"
    echo "# AI Voice Assistant" >> "$BASHRC"
    echo "alias assistant='bash $LAUNCHER'" >> "$BASHRC"
    ok "Added 'assistant' alias to ~/.bashrc"
fi

# ── 8. API key prompt ─────────────────────────────────────────────────────────
step "API key"
CONFIG="$HOME/.ai_assistant_config.json"
if [ ! -f "$CONFIG" ]; then
    echo -e "\n${YELLOW}You need an Anthropic API key to use this assistant.${RESET}"
    echo "  Get one free at: https://console.anthropic.com"
    echo ""
    read -r -p "  Paste your API key now (or press Enter to set it later): " APIKEY
    if [ -n "$APIKEY" ]; then
        python - <<PYEOF
import json, os
cfg = {
    "api_key": "$APIKEY",
    "voice_speed": 150,
    "language": "en-US",
    "wake_word": "hey claude",
    "tts_voice": "",
    "model": "claude-sonnet-4-20250514",
    "max_tokens": 1024,
    "history_limit": 10
}
with open(os.path.expanduser("~/.ai_assistant_config.json"), "w") as f:
    json.dump(cfg, f, indent=2)
print("Config saved.")
PYEOF
        ok "API key saved to $CONFIG"
    else
        warn "API key not set. The assistant will ask for it on first run."
    fi
else
    ok "Config already exists at $CONFIG"
fi

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}${BOLD}╔══════════════════════════════════════╗${RESET}"
echo -e "${GREEN}${BOLD}║         Setup Complete! 🎉           ║${RESET}"
echo -e "${GREEN}${BOLD}╚══════════════════════════════════════╝${RESET}"
echo ""
echo -e "  ${BOLD}Run the assistant:${RESET}"
echo -e "  ${CYAN}  bash $LAUNCHER${RESET}"
echo -e "  or (after restarting Termux):"
echo -e "  ${CYAN}  assistant${RESET}"
echo ""
echo -e "  ${BOLD}Modes:${RESET}"
echo -e "  ${CYAN}  1${RESET} = Voice (microphone)  — requires Termux:API + mic permission"
echo -e "  ${CYAN}  2${RESET} = Text  (keyboard)    — works everywhere"
echo ""

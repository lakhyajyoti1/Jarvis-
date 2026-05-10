#!/usr/bin/env python3
"""
AI Voice Assistant for Termux
Uses: SpeechRecognition + pyttsx3/espeak + Anthropic Claude API
"""

import os
import sys
import json
import time
import threading
import subprocess
import anthropic

# ── Try importing speech/audio libs (graceful fallback) ──────────────────────
try:
    import speech_recognition as sr
    SPEECH_AVAILABLE = True
except ImportError:
    SPEECH_AVAILABLE = False
    print("[WARN] speech_recognition not available. Will use text input fallback.")

try:
    import pyttsx3
    TTS_ENGINE = "pyttsx3"
except ImportError:
    TTS_ENGINE = "espeak"  # fallback to system espeak


# ── Config ────────────────────────────────────────────────────────────────────
CONFIG_FILE = os.path.expanduser("~/.ai_assistant_config.json")
WAKE_WORD   = "hey claude"
DEFAULT_CFG = {
    "api_key":       "",
    "voice_speed":   150,
    "language":      "en-US",
    "wake_word":     WAKE_WORD,
    "tts_voice":     "",        # leave blank for default
    "model":         "claude-sonnet-4-20250514",
    "max_tokens":    1024,
    "history_limit": 10,        # number of turns to keep in context
}


# ── Colours (ANSI) ────────────────────────────────────────────────────────────
class C:
    RESET  = "\033[0m"
    CYAN   = "\033[96m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    RED    = "\033[91m"
    BOLD   = "\033[1m"
    DIM    = "\033[2m"
    PURPLE = "\033[95m"


# ── Utilities ─────────────────────────────────────────────────────────────────
def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE) as f:
            cfg = json.load(f)
        # merge with defaults so new keys always exist
        for k, v in DEFAULT_CFG.items():
            cfg.setdefault(k, v)
        return cfg
    return DEFAULT_CFG.copy()


def save_config(cfg: dict):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)


def banner():
    print(f"""
{C.CYAN}{C.BOLD}
  ╔═══════════════════════════════════════╗
  ║       AI Voice Assistant v1.0         ║
  ║       Powered by Claude + Termux      ║
  ╚═══════════════════════════════════════╝
{C.RESET}""")


def print_status(msg: str, kind: str = "info"):
    icons = {"info": f"{C.CYAN}ℹ", "ok": f"{C.GREEN}✔",
             "warn": f"{C.YELLOW}⚠", "err": f"{C.RED}✖",
             "ai": f"{C.PURPLE}🤖", "user": f"{C.GREEN}🎤"}
    icon = icons.get(kind, "·")
    print(f"  {icon}  {msg}{C.RESET}")


# ── TTS ───────────────────────────────────────────────────────────────────────
class TTS:
    def __init__(self, cfg: dict):
        self.cfg    = cfg
        self.engine = None
        if TTS_ENGINE == "pyttsx3":
            try:
                self.engine = pyttsx3.init()
                self.engine.setProperty("rate", cfg.get("voice_speed", 150))
                voices = self.engine.getProperty("voices")
                if cfg.get("tts_voice") and voices:
                    for v in voices:
                        if cfg["tts_voice"].lower() in v.id.lower():
                            self.engine.setProperty("voice", v.id)
                            break
            except Exception as e:
                print_status(f"pyttsx3 init failed: {e}", "warn")
                self.engine = None

    def speak(self, text: str):
        print(f"\n  {C.PURPLE}🤖 Assistant:{C.RESET} {text}\n")
        clean = text.replace("*", "").replace("#", "").replace("`", "")
        try:
            if self.engine:
                self.engine.say(clean)
                self.engine.runAndWait()
            else:
                # espeak fallback
                subprocess.run(
                    ["espeak", "-s", str(self.cfg.get("voice_speed", 150)),
                     "-v", self.cfg.get("language", "en"), clean],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
        except Exception as e:
            print_status(f"TTS error: {e}", "warn")


# ── Speech Recognition ────────────────────────────────────────────────────────
class STT:
    def __init__(self, cfg: dict):
        self.cfg  = cfg
        self.lang = cfg.get("language", "en-US")
        if SPEECH_AVAILABLE:
            self.recognizer = sr.Recognizer()
            self.recognizer.energy_threshold        = 300
            self.recognizer.dynamic_energy_threshold = True
            self.recognizer.pause_threshold         = 0.8
        else:
            self.recognizer = None

    def listen(self, prompt: str = "Listening…") -> str | None:
        """Listen from microphone; return text or None on failure."""
        if not SPEECH_AVAILABLE or self.recognizer is None:
            return None
        print_status(prompt, "info")
        try:
            with sr.Microphone() as src:
                self.recognizer.adjust_for_ambient_noise(src, duration=0.5)
                print_status("Speak now…", "ok")
                audio = self.recognizer.listen(src, timeout=8, phrase_time_limit=15)
            text = self.recognizer.recognize_google(audio, language=self.lang)
            return text.strip()
        except sr.WaitTimeoutError:
            print_status("No speech detected (timeout)", "warn")
        except sr.UnknownValueError:
            print_status("Could not understand audio", "warn")
        except sr.RequestError as e:
            print_status(f"Google STT error: {e}", "err")
        except Exception as e:
            print_status(f"Mic error: {e}", "err")
        return None


# ── Claude AI ─────────────────────────────────────────────────────────────────
class AIBrain:
    SYSTEM = (
        "You are a helpful, concise voice assistant. "
        "Keep responses SHORT and conversational — under 3 sentences unless "
        "the user explicitly asks for detail. "
        "Avoid markdown, bullet points, and code blocks in spoken answers. "
        "Be friendly, natural, and direct."
    )

    def __init__(self, cfg: dict):
        key = cfg.get("api_key") or os.environ.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise ValueError("No Anthropic API key found. Set it in config or ANTHROPIC_API_KEY env var.")
        self.client  = anthropic.Anthropic(api_key=key)
        self.model   = cfg.get("model", "claude-sonnet-4-20250514")
        self.max_tok = cfg.get("max_tokens", 1024)
        self.limit   = cfg.get("history_limit", 10)
        self.history : list[dict] = []

    def chat(self, user_msg: str) -> str:
        self.history.append({"role": "user", "content": user_msg})
        # trim history
        if len(self.history) > self.limit * 2:
            self.history = self.history[-(self.limit * 2):]
        try:
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tok,
                system=self.SYSTEM,
                messages=self.history,
            )
            answer = resp.content[0].text
            self.history.append({"role": "assistant", "content": answer})
            return answer
        except anthropic.AuthenticationError:
            return "Authentication failed. Please check your API key in the config."
        except anthropic.RateLimitError:
            return "I hit the rate limit. Please wait a moment and try again."
        except Exception as e:
            return f"Sorry, I encountered an error: {e}"

    def reset(self):
        self.history.clear()


# ── Setup wizard ──────────────────────────────────────────────────────────────
def setup_wizard():
    cfg = load_config()
    print(f"\n{C.BOLD}{C.CYAN}=== First-Time Setup ==={C.RESET}\n")

    key = input("  Enter your Anthropic API key (starts with sk-ant-…): ").strip()
    if key:
        cfg["api_key"] = key

    wake = input(f"  Wake word [{cfg['wake_word']}]: ").strip()
    if wake:
        cfg["wake_word"] = wake.lower()

    lang = input(f"  Language code [{cfg['language']}] (e.g. en-US, fr-FR): ").strip()
    if lang:
        cfg["language"] = lang

    save_config(cfg)
    print_status("Config saved to " + CONFIG_FILE, "ok")
    return cfg


# ── Main loop ─────────────────────────────────────────────────────────────────
def run_text_mode(cfg: dict):
    """Fallback text-input mode when no microphone is available."""
    ai  = AIBrain(cfg)
    tts = TTS(cfg)
    print_status("Running in TEXT MODE (no mic detected)", "warn")
    print(f"  {C.DIM}Type your message, 'reset' to clear history, 'quit' to exit{C.RESET}\n")

    while True:
        try:
            user_in = input(f"  {C.GREEN}You:{C.RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_in:
            continue
        if user_in.lower() in ("quit", "exit", "bye"):
            tts.speak("Goodbye!")
            break
        if user_in.lower() == "reset":
            ai.reset()
            print_status("Conversation history cleared", "ok")
            continue

        print_status("Thinking…", "info")
        reply = ai.chat(user_in)
        tts.speak(reply)


def run_voice_mode(cfg: dict):
    """Full voice loop with optional wake-word detection."""
    ai   = AIBrain(cfg)
    tts  = TTS(cfg)
    stt  = STT(cfg)
    wake = cfg.get("wake_word", WAKE_WORD).lower()

    tts.speak("Hello! I'm your AI assistant. Say " + wake + " to wake me, or just start talking.")
    print(f"  {C.DIM}Wake word: '{wake}'  |  Say 'goodbye' to exit  |  Ctrl-C to quit{C.RESET}\n")

    active = False   # True = skip wake-word check for next utterance

    while True:
        try:
            text = stt.listen("Waiting…" if not active else "Listening for command…")
        except KeyboardInterrupt:
            break

        if text is None:
            active = False
            continue

        print(f"  {C.GREEN}🎤 Heard:{C.RESET} {text}")

        lower = text.lower()

        # exit commands
        if any(w in lower for w in ("goodbye", "good bye", "exit assistant", "shut down")):
            tts.speak("Goodbye! Have a great day.")
            break

        # reset command
        if "reset conversation" in lower or "clear history" in lower:
            ai.reset()
            tts.speak("Conversation history cleared.")
            active = False
            continue

        # wake-word check
        if not active:
            if wake in lower:
                active = True
                # strip wake word from query if something follows it
                query = lower.replace(wake, "").strip()
                if not query:
                    tts.speak("Yes, I'm listening.")
                    continue
                # else fall through with query
            else:
                print_status(f"(Wake word '{wake}' not heard — ignoring)", "dim" if False else "info")
                continue
        else:
            query = text
            active = False   # require wake word again next turn

        # send to Claude
        print_status("Thinking…", "info")
        reply = ai.chat(query)
        tts.speak(reply)
        # stay active for immediate follow-up
        active = True


def main():
    banner()
    cfg = load_config()

    # First run: no API key → setup wizard
    if not cfg.get("api_key") and not os.environ.get("ANTHROPIC_API_KEY"):
        cfg = setup_wizard()

    # Verify key exists
    if not cfg.get("api_key") and not os.environ.get("ANTHROPIC_API_KEY"):
        print_status("No API key configured. Run setup again or set ANTHROPIC_API_KEY.", "err")
        sys.exit(1)

    # Choose mode
    print(f"\n  {C.BOLD}Select mode:{C.RESET}")
    print(f"  {C.CYAN}[1]{C.RESET} Voice mode (microphone)")
    print(f"  {C.CYAN}[2]{C.RESET} Text mode  (keyboard)")
    print(f"  {C.CYAN}[3]{C.RESET} Re-run setup wizard")
    print()

    try:
        choice = input("  Choice [1]: ").strip() or "1"
    except (EOFError, KeyboardInterrupt):
        sys.exit(0)

    if choice == "3":
        cfg = setup_wizard()
        choice = input("\n  Now choose mode — Voice [1] or Text [2]: ").strip() or "1"

    if choice == "2" or not SPEECH_AVAILABLE:
        run_text_mode(cfg)
    else:
        try:
            run_voice_mode(cfg)
        except Exception as e:
            print_status(f"Voice mode error: {e}. Falling back to text mode.", "warn")
            run_text_mode(cfg)


if __name__ == "__main__":
    main()

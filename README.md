# 🤖 AI Voice Assistant for Termux

A fully offline-capable AI voice assistant powered by **Claude (Anthropic)** that runs inside **Termux** on Android.

---

## 📁 Files

| File | Purpose |
|------|---------|
| `setup.sh` | One-time installer (packages + venv + config) |
| `assistant.py` | Main assistant application |
| `requirements.txt` | Python dependencies |
| `README.md` | This file |

---

## 🚀 Quick Start

### Step 1 — Install Termux & companion apps

1. Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/) *(recommended)* or Play Store.
2. Install **Termux:API** from F-Droid — needed for microphone access.
3. In Android → Settings → Apps → **Termux:API** → Permissions → enable **Microphone**.

### Step 2 — Copy files to Termux

```bash
# Option A: clone/copy to Termux home
cp -r /sdcard/Download/ai-voice-assistant ~/
cd ~/ai-voice-assistant
```

### Step 3 — Run setup (once)

```bash
bash setup.sh
```

This will:
- Update Termux packages (`python`, `espeak`, `portaudio`, etc.)
- Create a Python virtual environment
- Install Python dependencies
- Ask for your Anthropic API key
- Create a launcher shortcut (`~/run_assistant.sh`)

### Step 4 — Get an API key

Sign up at **https://console.anthropic.com** → API Keys → Create key.  
The key looks like `sk-ant-api03-…`

### Step 5 — Run!

```bash
bash ~/run_assistant.sh
```

Or after restarting Termux:

```bash
assistant
```

---

## 🎛️ Modes

| Mode | When to use |
|------|------------|
| **Voice (1)** | Microphone is working; say the wake word, then speak |
| **Text  (2)** | No mic / testing; type commands on keyboard |

---

## 🗣️ Wake Word & Commands

| What you say | What happens |
|---|---|
| `hey claude <question>` | Ask a question |
| `hey claude` (pause) | Activate, then speak follow-up |
| `reset conversation` | Clear chat history |
| `goodbye` / `exit assistant` | Quit the assistant |

The wake word defaults to **"hey claude"** — change it in setup or `~/.ai_assistant_config.json`.

---

## ⚙️ Configuration

Config is stored at `~/.ai_assistant_config.json`:

```json
{
  "api_key":       "sk-ant-...",
  "voice_speed":   150,
  "language":      "en-US",
  "wake_word":     "hey claude",
  "tts_voice":     "",
  "model":         "claude-sonnet-4-20250514",
  "max_tokens":    1024,
  "history_limit": 10
}
```

| Key | Description |
|-----|-------------|
| `voice_speed` | Words per minute (100–200) |
| `language` | BCP-47 code for speech recognition (e.g. `fr-FR`) |
| `wake_word` | Phrase to activate the assistant |
| `history_limit` | Number of conversation turns to remember |

You can also set the key via environment variable:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
python assistant.py
```

---

## 🛠️ Troubleshooting

### "pyaudio install failed"
```bash
pkg install portaudio
CFLAGS="-I$PREFIX/include" LDFLAGS="-L$PREFIX/lib" pip install pyaudio
```

### No sound / TTS not working
```bash
pkg install espeak
espeak "hello world"    # test
```

### Microphone not working
- Ensure **Termux:API** app is installed from F-Droid
- Ensure mic permission is granted to Termux:API in Android settings
- Test with: `termux-microphone-record -d -f /tmp/test.wav` → then Ctrl-C

### "Authentication failed"
- Double-check your API key at https://console.anthropic.com
- Edit `~/.ai_assistant_config.json` and update `api_key`

### Google STT "RequestError"
- Ensure you have internet access
- Try switching to a different network

---

## 📦 Dependencies

- [anthropic](https://pypi.org/project/anthropic/) — Claude API
- [SpeechRecognition](https://pypi.org/project/SpeechRecognition/) — Google STT
- [pyttsx3](https://pypi.org/project/pyttsx3/) — offline TTS engine
- [pyaudio](https://pypi.org/project/PyAudio/) — microphone input
- `espeak` (system) — TTS fallback

---

## 📄 License

MIT — use freely, modify as you like.

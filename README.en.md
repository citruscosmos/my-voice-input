# 🎙️ my-voice-input — dictation that types only your voice

[日本語](README.md) | English

Press a key and speak **Japanese**: only the voice you enrolled is turned into text and pasted into the app you are using. It is built to work while a video is playing or someone nearby is talking.

> 🗣️📺👥 → 🎙️ → 🗣️  Everything else stays out.

## 💡 Why

I talk to AI agents through an [Ulanzi Vibe Key AU05](https://www.ulanzi.com/en-jp/products/au05-vibe-key-ai-voice-input-keypad-i018), a small keypad with a microphone and a voice key. It is handy, but its microphone picks up sound from every direction, so videos and people nearby ended up in my text. I wanted to keep the device and type only my own voice. The Japanese text also came out better than with the two tools I used before, Windows 11 voice typing and Claude Code voice dictation (my impression in daily use, not a measured comparison). Any other microphone and keyboard work too. This is a personal project, not affiliated with Ulanzi.

## ✨ Features

- 🙋 **Only your voice.** Speech that does not match the enrolled voice is dropped.
- 🎯 **Strong at Japanese.** It uses [Haas-ja v1.5](https://huggingface.co/third-intelligence/Haas-ja-v1.5). Its developer reports a 5.13% character error rate for the CPU build used here; the full model (5.11%) ranks fourth of 36, with Whisper large-v3 at 7.12%.
- 🔒 **Nothing leaves your PC.** Audio and text are processed locally. The network is used only to install and update; the usage telemetry built into onnxruntime is turned off.
- 💻 **No GPU needed.** It runs on the CPU.
- 📚 **Custom vocabulary.** Register how a term is read and how it should be written.
- ⌨️ **Any app** that accepts paste.

> 🚧 Prototype, developed on one Windows 11 PC with one voice. On Linux, recording and typing were confirmed on one real Ubuntu PC; the full flow, including the tray icon, was tested on Ubuntu 22.04, 24.04 and 26.04 (GNOME on Wayland, plus X11 on 22.04 and 24.04) with a virtual display and microphone. macOS is not supported. Messages and settings are in Japanese.

## 🚀 Install (Windows 10 / 11)

You need a microphone and about 2 GB of free space. Reopen PowerShell after each block.

```powershell
winget install --id=astral-sh.uv -e
winget install --id=Git.Git -e
```

```powershell
uv tool install git+https://github.com/citruscosmos/my-voice-input
uv tool update-shell
```

```powershell
voice-input install        # download the models (about 0.8 GB)
voice-input enroll         # read six Japanese sentences aloud
voice-input autostart on   # optional: start at login
voice-input-tray           # start now, in the notification area
```

On Ubuntu, run `sudo apt install build-essential python3-dev xclip wl-clipboard libportaudio2` and install uv, then use the same `uv` and `voice-input` commands.

## 🎤 Use

Click where the text should go, then use **F9**. A short press starts recording and the next press stops it; a long press records while held. Speak after the beep. The tray icon is blue while loading, gray when ready, red while recording and yellow while transcribing. Right-click it to edit the vocabulary or settings, or to quit.

Vocabulary goes one term per line as `written form=reading,reading`, for example `systemd=システムディー,システムd`. If a term keeps coming out wrong, add the wrong text itself as a reading.

You can also have an AI agent build the vocabulary from your past conversations. Paste this into Claude Code or a similar agent:

```text
Find speech-to-text errors in my conversation history and turn them into vocabulary for my dictation app.
- Read the .jsonl files under ~/.claude/projects/ (if you are another agent, find your own history). Look only at messages I typed or dictated, not your replies, tool results or pasted material (but do include pasted output of the dictation app). In Claude Code history, "user" lines also hold tool results and automatic text: where origin.kind exists, use only "human". Messages sent while you were working are in "attachment" lines of type "queued_command" (again, only "human"); count each message once.
- Also read ~/.voice-input/words.txt, and skip what is already there.
- Write one term per line as "written form=reading,reading". Readings are the katakana reading and the wrong text that actually appeared, e.g. systemd=システムディー,システムd
- Only product names, technical terms and proper nouns. Never use an everyday word, or the correct form of another term, as a reading. Never output passwords or keys.
- First show me the candidates in a table with the sentence each came from and how sure you are, and ask me when the correct spelling is unclear. Then append only the ones I pick to words.txt (UTF-8), keeping the existing lines. If there is no words.txt on this PC, just print the lines for me to paste.
```

The app itself sends nothing out, but **whatever the agent reads is sent to that agent's service**. Limit the folders if some conversations should stay private.

Settings, vocabulary, voice features and models are in `C:\Users\<you>\.voice-input`. **With an Ulanzi Vibe Key AU05:** assign F9 to its voice key in Ulanzi Studio. If you already use F9 for something else, set another key as `key` in the settings, restart the app, and assign the same key in Ulanzi Studio. On Linux my AU05 sends `Super+H` instead (GNOME minimizes the window); turn on **Ulanzi device mode** by setting `ulanzi = true` in `~/.voice-input/config.toml` (add the line if it is missing) and restarting the app, to record with `Super+H` as well as `key`. While the app runs, it takes that shortcut away from GNOME and gives it back on exit.

`voice-input mics` shows which microphone hears you, and `voice-input keys` shows key names for the `key` setting.

## 🔄 Update and uninstall

Quit from the tray icon first.

```powershell
uv tool upgrade my-voice-input
voice-input install        # fetches only what changed
```

```powershell
voice-input autostart off
uv tool uninstall my-voice-input
```

Delete the `.voice-input` folder as well to remove the settings, voice features and models.

## 🔐 Privacy

Recordings stay in memory, and neither audio nor spoken text is logged. Enrollment stores numeric voice features in `voice.npz`; treat it as personal data, and get consent before enrolling someone else. The voice check is **not** suitable for authentication. Text passes through the clipboard, so Windows clipboard history may keep it, and a copied image or file is lost. Key presses are only compared with the recording key, never stored or sent.

## 📄 Accuracy, development, license

See [docs/accuracy.md](docs/accuracy.md) (Japanese) for measurements. Run `uv sync` and `uv run pytest` to test. The code is [MIT](LICENSE); models and libraries keep their own licenses ([THIRD_PARTY.md](THIRD_PARTY.md)).

Report bugs and ideas as [issues](https://github.com/citruscosmos/my-voice-input/issues), without recordings or `voice.npz`. Pull requests are limited to collaborators. For security problems, see [SECURITY.md](SECURITY.md).

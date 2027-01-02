# 🎙️ my-voice-input — dictation that types only your voice

[日本語](README.md) | English

Press a key and speak **Japanese**: only the voice you enrolled is turned into text and pasted into the app you are using. It is built to work while a video is playing or someone nearby is talking. It runs on Windows and Linux (Ubuntu).

> 🗣️📺👥 → 🎙️ → 🗣️  Everything else stays out.

## 💡 Why

I talk to AI agents through an [Ulanzi Vibe Key AU05](https://www.ulanzi.com/en-jp/products/au05-vibe-key-ai-voice-input-keypad-i018), a small keypad with a microphone and a voice key. It is handy, but its microphone picks up sound from every direction, so videos and people nearby ended up in my text. I wanted to keep the device and type only my own voice. The Japanese text also came out better than with the two tools I used before, Windows 11 voice typing and Claude Code voice dictation (my impression in daily use, not a measured comparison). So the app is built to make the AU05 [much nicer to use](#ulanzi-vibe-key-au05). Any other microphone and keyboard work too. This is a personal project, not affiliated with Ulanzi.

## ✨ Features

- 🙋 **Only your voice.** Speech that does not match the enrolled voice is dropped.
- 🎯 **Strong at Japanese.** It uses [Haas-ja v1.5](https://huggingface.co/third-intelligence/Haas-ja-v1.5). Its developer reports a 5.13% character error rate for the CPU build used here; the full model (5.11%) ranks fourth of 36, with Whisper large-v3 at 7.12%.
- 🔒 **Nothing leaves your PC.** Audio and text are processed locally. The network is used only to install and update; the usage telemetry built into onnxruntime is turned off.
- 💻 **No GPU needed.** It runs on the CPU.
- 📚 **Custom vocabulary.** Register how a term is read and how it should be written.
- 🎛️ **Made for the Ulanzi AU05.** Press its voice key and talk, on Windows and on Linux.
- ⌨️ **Any app** that accepts paste.

> 🚧 Prototype, developed with one voice. Confirmed on two real PCs: Windows 11, and Ubuntu 22.04 (X11). The standard Wayland desktop of Ubuntu 22.04, 24.04 and 26.04 was tested end to end with a virtual display and microphone. macOS was tested on GitHub's machines but is **not yet confirmed on a real Mac**. Messages and settings are in Japanese.

## 🧰 Requirements

| | Windows | Linux | macOS (not confirmed on a real Mac) |
|---|---|---|---|
| OS | Windows 10 / 11 (64-bit) | Ubuntu 22.04 / 24.04 / 26.04 (64-bit) | macOS 14 or later, Apple silicon only |
| Desktop | — | GNOME, the Ubuntu default (Wayland or X11) | — |
| Microphone | any, or an Ulanzi Vibe Key AU05 | same | same |
| Free space | about 2 GB | same | same |

## 🪟 Windows

**Install.** Reopen PowerShell after each block.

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

**Update.** Quit from the tray icon first.

```powershell
Get-Process voice-input* -ErrorAction SilentlyContinue | Stop-Process -Force
uv tool upgrade my-voice-input
voice-input install        # fetches only what changed
voice-input-tray
```

**Uninstall.** Quit from the tray icon first. Delete `C:\Users\<you>\.voice-input` as well to remove the settings, voice features and models.

```powershell
voice-input autostart off
uv tool uninstall my-voice-input
Remove-Item HKCU:\Software\Classes\AppUserModelId\citruscosmos.my-voice-input
```

## 🐧 Linux (Ubuntu)

**Install.** Reopen the terminal after the first block.

```bash
sudo apt install git curl build-essential python3-dev xclip wl-clipboard libportaudio2
curl -LsSf https://astral.sh/uv/install.sh | sh
```

```bash
uv tool install git+https://github.com/citruscosmos/my-voice-input
voice-input install        # download the models (about 0.8 GB)
voice-input enroll         # read six Japanese sentences aloud
voice-input autostart on   # optional: start at login
voice-input-tray           # start now, in the top bar
```

Text is pasted with `Ctrl+Shift+V`, which works in terminals too. If an app does not accept it, set `paste = "ctrl+v"` in `~/.voice-input/config.toml`. If you installed 0.8.0 or earlier, your setting is still `ctrl+v`; change it to `ctrl+shift+v` for terminals.

**Update.** Quit from the tray icon first.

```bash
uv tool upgrade my-voice-input
voice-input install
voice-input-tray
```

**Uninstall.** Quit from the tray icon first. Delete `~/.voice-input` as well to remove the settings, voice features and models.

```bash
voice-input autostart off
uv tool uninstall my-voice-input
```

## 🍎 macOS

> ⚠️ **Not yet confirmed on a real Mac.** I do not own one. It was tested end to end on GitHub's macOS 15 and 26 machines with a synthetic voice and a virtual microphone. Reports are welcome as [issues](https://github.com/citruscosmos/my-voice-input/issues).

**Install.** Reopen the terminal after the first block.

```bash
xcode-select --install     # Git
curl -LsSf https://astral.sh/uv/install.sh | sh
```

```bash
uv tool install git+https://github.com/citruscosmos/my-voice-input
voice-input install        # download the models (about 0.8 GB)
voice-input enroll         # read six Japanese sentences aloud
voice-input autostart on   # optional: start at login
voice-input-tray           # start now, in the menu bar
```

macOS then asks for two permissions for `my-voice-input`: **Accessibility** (to receive the recording key and paste the text; turn it on in System Settings → Privacy & Security) and **Microphone**.

The recording key is F8: press **fn + F8** on a Mac keyboard, or set `key = "alt_r"` (right Option) in `~/.voice-input/config.toml`.

**Update** as on Linux. **Uninstall** as on Linux, and also delete `~/Applications/my-voice-input.app`.

## 🎤 Use

Click where the text should go, then use **F8**. A short press starts recording and the next press stops it; a long press records while held. Speak when the tray icon turns red (Windows also beeps). The icon is blue while loading, gray when ready, red while recording and yellow while transcribing. Use its menu to edit the vocabulary or settings, or to quit.

To teach it your words, choose 「用語を直す・教える」 (Fix and teach words) in the icon's menu. A page opens in your browser; it is served only inside your PC. There you can correct a recent sentence so that the mistake is learned, teach a new word by saying it three times, and turn off built-in terms that replace words you meant. Do not teach everyday words: they would then be replaced even when you really say them. The last 10 sentences are kept in memory only and are gone when you quit.

You can also edit the list as a file (「用語をファイルで編集」). Vocabulary goes one term per line as `written form=reading,reading`, for example `systemd=システムディー,システムd`. If a term keeps coming out wrong, add the wrong text itself as a reading. A line with only the written form keeps that word as it is, and `-ONNX` turns off a built-in term.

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

Settings, vocabulary, voice features and models are in `C:\Users\<you>\.voice-input` on Windows and `~/.voice-input` on Linux and macOS. Restart the app after changing the settings.

`voice-input mics` shows which microphone hears you, and `voice-input keys` shows key names for the `key` setting.

## 🆕 New versions

The [changelog](CHANGELOG.md) and the [releases](https://github.com/citruscosmos/my-voice-input/releases) (in Japanese) say what changed in each version and who should update. `voice-input version` shows the version you have. The app never checks for updates by itself; to be notified, choose Watch → Custom → Releases on GitHub.

## Ulanzi Vibe Key AU05

The AU05 lets you press a key and talk. With this app, only your own voice gets in, one voice key does both short presses (start / stop) and long presses (record while held), and you are notified if no sound arrives for five seconds.

- **Microphone:** find its name with `voice-input mics` and put part of it in `microphone`, or leave it empty if the AU05 is your default microphone.
- **Windows:** assign F8 to the voice key in Ulanzi Studio (if you installed 0.10.0 or earlier, also change `key` from `"f9"` to `"f8"` in the settings and restart the app). If F8 is taken, set another `key` in the settings and assign the same key in Ulanzi Studio.
- **Linux:** my AU05 sends `Super+H` there, which makes GNOME minimize the window. Turn on **Ulanzi device mode** by setting `ulanzi = true` in `~/.voice-input/config.toml` (add the line if it is missing). The voice key then records, and `key` (F8) keeps working too. While the app runs, `Super+H` does not minimize windows; it is given back on exit.

## 🔐 Privacy

Recordings stay in memory, and neither audio nor spoken text is logged. Enrollment stores numeric voice features in `voice.npz`; treat it as personal data, and get consent before enrolling someone else. The voice check is **not** suitable for authentication. Text passes through the clipboard, so Windows clipboard history may keep it, and a copied image or file is lost. Except on Wayland, the app receives every key press, but keys are only compared with the recording key, never stored or sent.

## 📄 Accuracy, development, license

See [docs/accuracy.md](docs/accuracy.md) (Japanese) for measurements. Run `uv sync` and `uv run pytest` to test. The code is [MIT](LICENSE); models and libraries keep their own licenses ([THIRD_PARTY.md](THIRD_PARTY.md)).

Report bugs and ideas as [issues](https://github.com/citruscosmos/my-voice-input/issues), without recordings or `voice.npz`. Pull requests are limited to collaborators. For security problems, see [SECURITY.md](SECURITY.md).

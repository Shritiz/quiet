# Quiet: free voice dictation for Windows and Linux

**Hold a key. Speak. Let go.** Clean text lands wherever your cursor is.
Use it for essays, code, and talking to your AI. You speak about 3x faster than you type.

Build Quiet from this checkout using the instructions below.

## Features

Hold to talk · Hands-free (double-tap to lock) · Auto clean-up · Backtrack ("2, actually 3") · Smart lists · Voice commands ("new line", "press enter") · Command Mode ("Hey Quiet, make this formal") · Styles · Dictionary · Snippets · Any language · Mic picker · Usage bar

## Setup

1. **Install Quiet.** On Windows 10 or 11 (x64), run the `Quiet-Setup-<version>-x64.exe` built below. It installs for your user and creates Start menu and desktop shortcuts. Local builds are unsigned; only run installers you built yourself or obtained from a trusted source. On Linux, use the `.deb` instructions below.
2. **Paste a free Groq key** into Settings. Get one at [console.groq.com/keys](https://console.groq.com/keys).
3. **Pick your talk key.** Click the Talk key box and press the key you want. That key stops typing while it's bound, so choose one you never use.
4. **Hold the key, speak, release.** Your text pastes at the blinking cursor in any app.

Closing the window keeps Quiet running in the system tray. Right-click the tray icon to quit.

## Privacy

Quiet stores settings (including the API key) and dictation history in `~/.quiet`. Groq mode sends audio for transcription and can send transcript text for cleanup. Command Mode can also send the text explicitly selected in the target app. Local Whisper runs without Groq.

## Linux: Debian 12, Debian 13, and Mint 22.3 (amd64)

Choose an **X11** desktop session at login (for example, **Cinnamon (X11)** on Mint) for global dictation. Hold **F9** in a text field, speak, then release to paste. Double-tap F9 to keep recording, then tap again to stop. To change the key, use **Settings → Talk key**. Use an unused function key or a key combination; the bound shortcut is reserved while Quiet runs.

- On X11, automatic paste requires an app that accepts **Ctrl+V** and keeps the same focused window. If the target changes, copy the result from **History**. Auto-paste places the result on the system clipboard.
- On Wayland, use the record button and copy from History. Global hold-to-talk, selection rewriting and automatic paste require X11.
- Select a microphone in Settings after granting access. If a saved mic is disconnected, reconnect it or select **System default**. If the key listener is unavailable, install `python3-xlib`, check your session and try another key; the record button still works.
- Enter your own Groq key, or install `whisper-cli` and a Whisper model for offline transcription. The default local command expects the model at `~/whisper/ggml-base.en.bin`. Command Mode and AI cleanup require Groq; Claude built-in dictation is only available inside Claude, not the standalone app.

```bash
sudo apt install python3-xlib curl   # for running from source
npm install
npm start
npm run dist:linux
sudo apt install ./dist/quiet_1.1.0_amd64.deb
```

The `.deb` build uses the checkout’s GitHub `origin` as its project URL. Without one, pass your project URL with `npm run dist:linux -- --config.extraMetadata.homepage=https://github.com/Shritiz/quiet`. Run automated gesture and paste-safety checks with `/usr/bin/python3 -m unittest discover -s tests -v`.

## Build it yourself on Windows

```
npm install
npm start          # run
npm run dist       # build (run on Windows)
```

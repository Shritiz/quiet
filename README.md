# Voxa: free voice dictation for Windows and Linux

**Hold a key. Speak. Let go.** Clean text lands wherever your cursor is.
Use it for essays, code, and talking to your AI. You speak about 3x faster than you type.

## [⬇ Download for Windows](../../releases/latest)

Click the link, then download **Voxa-Windows.zip** under *Assets*.

## Features

Hold to talk · Hands-free (double-tap to lock) · Auto clean-up · Backtrack ("2, actually 3") · Smart lists · Voice commands ("new line", "press enter") · Command Mode ("Hey Voxa, make this formal") · Styles · Dictionary · Snippets · Any language · Mic picker · Usage bar

## Setup (2 minutes)

1. **Unzip** the download and open `Voxa.exe`.
   If Windows shows a blue warning, click **More info**, then **Run anyway**. It shows because the app isn't code-signed.
2. **Paste a free Groq key** into Settings. Get one at [console.groq.com/keys](https://console.groq.com/keys).
3. **Pick your talk key.** Click the Talk key box and press the key you want. That key stops typing while it's bound, so choose one you never use.
4. **Hold the key, speak, release.** Your text pastes at the blinking cursor in any app.

Closing the window keeps Voxa running in the system tray. Right-click the tray icon to quit.

## Privacy

Voxa stores settings (including the API key) and dictation history in `~/.voxa`. Groq mode sends audio for transcription and can send transcript text for cleanup. Command Mode can also send the text explicitly selected in the target app. Local Whisper runs without Groq.

## Linux: Debian 12, Debian 13, and Mint 22.3 (amd64)

Choose an **X11** desktop session at login (for example, **Cinnamon (X11)** on Mint) for global dictation. Hold **F9** in a text field, speak, then release to paste. Double-tap F9 to keep recording, then tap again to stop. To change the key, use **Settings → Talk key**. Use an unused function key or a key combination; the bound shortcut is reserved while Voxa runs.

- On X11, automatic paste requires an app that accepts **Ctrl+V** and keeps the same focused window. If the target changes, copy the result from **History**. Auto-paste places the result on the system clipboard.
- On Wayland, use the record button and copy from History. Global hold-to-talk, selection rewriting and automatic paste require X11.
- Select a microphone in Settings after granting access. If a saved mic is disconnected, reconnect it or select **System default**. If the key listener is unavailable, install `python3-xlib`, check your session and try another key; the record button still works.
- Enter your own Groq key, or install `whisper-cli` and a Whisper model for offline transcription. The default local command expects the model at `~/whisper/ggml-base.en.bin`. Command Mode and AI cleanup require Groq; Claude built-in dictation is only available inside Claude, not the standalone app.

```bash
sudo apt install python3-xlib curl   # for running from source
npm install
npm start
npm run dist:linux
sudo apt install ./dist/voxa_1.1.0_amd64.deb
```

The `.deb` is for local use; upstream does not include a redistribution license. Run automated gesture and paste-safety checks with `/usr/bin/python3 -m unittest discover -s tests -v`.

## Build it yourself on Windows

```
npm install
npm start          # run
npm run dist       # build (run on Windows)
```

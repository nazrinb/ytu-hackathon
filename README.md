# Sixdot

An accessible learning system for blind and low-vision learners: a voice-first web app, a tactile device with six keys and a braille cell, and an AI tutor powered by **Claude** or **Meta Muse Spark** that learns from every answer, touch and pause.

Read the full design, including the ten rules that keep it easy to use: [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md).

![Home screen](docs/screenshots/home-desktop-light.png)

## Features

- **Lessons:** braille letters A–T, mental maths, word power and science by ear. Difficulty moves up or down after each round, and missed items come back more often.
- **Learning pattern:** accuracy, time per answer, minutes per day, accuracy by time of day, course mastery and most-missed items, exportable as JSON.
- **AI tutor:** chat that knows the learner's progress, "Explain with AI" during lessons, a daily coach note, a weekly plan, and **photo reading**: add a photo of a worksheet, sign or letter and it is read aloud.
- **Meta Muse:** Muse Spark answers the tutor and reads photos; Muse Voice Transcribe turns speech into commands. Runs through the Sixdot server so the key stays private.
- **Learning device:** braille display mirror, device keys, touch-time and pause tracking. Connect a real ESP32 device over USB, or use the built-in simulation.
- **Accessibility:** spoken guidance, voice commands, sound cues, full screen-reader support (VoiceOver, NVDA, JAWS, TalkBack), single-key shortcuts, text size, high contrast and reduced motion.

## Three ways to run it

| How | AI | Voice in | Saving |
|---|---|---|---|
| **Inside Claude** (the published artifact) | Claude | Claude dictation | Learner's Claude account |
| **Sixdot server with Meta Muse** (`server/server.js`) | Meta Muse Spark | Muse Voice Transcribe, or the browser's own recognition | This browser |
| **Plain file or GitHub Pages** (`index.html`) | None; AI buttons are hidden | The browser's own recognition (Chrome, Edge, Safari) | This browser |

Lessons, progress, the device link and every accessibility setting work in all three.

## Run with Meta Muse

Needs Node 18 or newer. No packages to install.

```bash
cp .env.example .env          # then put your key in .env
node --env-file=.env server/server.js
# open http://localhost:8787
```

- **Key:** create one at [dev.meta.ai](https://dev.meta.ai) (Meta Model API). Meta's API is in public preview for US developers. If your account isn't eligible, use an [OpenRouter](https://openrouter.ai) key with `MUSE_BASE_URL=https://openrouter.ai/api/v1` and `MUSE_MODEL=meta/muse-spark-1.3`.
- **Model:** `muse-spark-1.3` by default. Set `MUSE_MODEL` to change it.
- **Voice transcription:** on by default through OpenRouter (`meta/muse-voice-transcribe-1.0`). Meta's own API documents only a realtime WebSocket for transcription, so with Meta direct the app uses the browser's speech recognition unless you set `MUSE_TRANSCRIBE=on`.
- **Choosing the engine:** Accessibility → AI engine. Automatic picks Claude inside Claude and Muse on the server.
- **Phones on the same Wi-Fi:** set `HOST=0.0.0.0`. Microphone access needs HTTPS or `localhost`, so for voice on a phone put the server behind HTTPS (for example a tunnel).

The server keeps the key on the server, serves only `index.html` and `docs/`, and limits each address to 30 AI requests a minute.

## Connect the device

1. Build the prototype from the parts list in [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md#parts-for-the-prototype).
2. Flash `firmware/sixdot_device/sixdot_device.ino` to an ESP32 with the Arduino IDE (board: ESP32 Dev Module). Pins are listed at the top of the file.
3. Open Sixdot from the server in Chrome or Edge, go to **Device**, and choose **Connect USB device**.

On start-up the device raises dots 1 to 6 one at a time and buzzes once. The device and the app exchange one JSON message per line:

```js
// Device → Sixdot
{"type":"hello","firmware":"1.0.0"}
{"type":"key","key":1}                 // 1-4, "repeat", "next"
{"type":"touch","cell":0,"ms":1240}
{"type":"status","battery":72}

// Sixdot → device
{"type":"braille","text":"g","cells":[[1,2,4,5]]}
{"type":"haptic","pattern":"one short buzz"}
```

Other bridges, such as a Bluetooth helper, can send the same messages with `window.postMessage({source:"sixdot-device", ...}, "*")` or `window.Sixdot.ingest({...})`, and listen for the `sixdot:out` event.

## Keyboard shortcuts

| Key | Action |
|---|---|
| H / L / P / T / D / A | Home, Lessons, Progress, AI tutor, Device, Accessibility |
| V | Voice command |
| S or Esc | Stop speaking |
| 1–4 | Answer a question |
| R / N / E | Repeat, Next, Explain with AI |
| ? | Show all shortcuts |

With NVDA or JAWS, switch to focus mode (Insert + Space) first. Say "what can I say" to hear every voice command.

## Repository layout

| Path | What it is |
|---|---|
| `index.html` | The whole app: markup, styles and script in one file |
| `server/server.js` | Serves the app and connects it to Meta Muse (chat, photos, voice) |
| `.env.example` | Server settings to copy into `.env` |
| `firmware/sixdot_device/` | ESP32 firmware for the tactile device |
| `docs/SYSTEM_DESIGN.md` | The full system design |
| `docs/screenshots/` | Screenshots made by the smoke test |
| `tests/check_syntax.py` | Checks the app's script parses (needs Node) |
| `tests/smoke_test.py` | Plays a full lesson and opens every page in headless Chromium, desktop and phone, light and dark |
| `tests/muse_server_test.py` | Runs the server against a fake Muse API and checks chat, photo reading and a spoken command through a fake microphone |
| `claude-artifact/capabilities.json` | The Claude features the published version switches on |

## Development

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium
python tests/check_syntax.py
python tests/smoke_test.py
python tests/muse_server_test.py
```

## Colours

| Role | Light | Dark |
|---|---|---|
| Background | `#FFFFFF` | `#0C0D10` |
| Text | `#0B0C0F` | `#F4F5F7` |
| Accent | `#2340FF` | `#93A3FF` |
| Home banner | `#2340FF` | `#1A2894` |
| Raised dots / highlight | `#FFC83D` | `#FFC83D` |
| Correct / wrong | `#08703A` / `#B91C1C` | `#6FE3A3` / `#FF8F86` |

High contrast mode: `#000000` background, `#FFFFFF` text, `#FFE600` accent. Font: Atkinson Hyperlegible.

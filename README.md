# Sixdot

An accessible learning web app for blind and low-vision learners, built to pair with a tactile learning device that tracks how each learner learns.

The whole app is one self-contained file, `index.html`. Open it in a browser, or serve the repo with GitHub Pages.

## Features

- **Lessons:** four courses (braille letters A–T, mental maths, word power, science by ear). Difficulty moves up or down after each round, and missed items come back more often.
- **Learning pattern:** accuracy, time per answer, minutes per day, accuracy by time of day, course mastery and most-missed items. Exportable as JSON.
- **AI tutor:** chat that knows the learner's progress, "Explain with AI" during lessons, a daily coach note and a weekly plan.
- **Learning device:** a braille display mirror, device keys, touch-time and pause tracking, and an event log. The device is simulated until real hardware connects (see below).
- **Accessibility:** spoken guidance, voice commands, full screen-reader support (VoiceOver, NVDA, JAWS, TalkBack), single-key shortcuts, text size, high contrast and reduced motion.

## Keyboard shortcuts

| Key | Action |
|---|---|
| H / L / P / T / D / A | Home, Lessons, Progress, AI tutor, Device, Accessibility |
| V | Voice command |
| S or Esc | Stop speaking |
| 1–4 | Answer a question |
| R / N / E | Repeat, Next, Explain with AI |
| ? | Show all shortcuts |

With NVDA or JAWS, switch to focus mode (Insert + Space) first.

## Connecting the hardware

The device and the app exchange small JSON messages.

```js
// Device → Sixdot
window.postMessage({ source: "sixdot-device", type: "hello", firmware: "1.4.2" }, "*");
window.postMessage({ source: "sixdot-device", type: "key", key: 1 }, "*");   // 1-4, "repeat", "next", "exit"
window.postMessage({ source: "sixdot-device", type: "touch", cell: 0, ms: 1240 }, "*");
window.postMessage({ source: "sixdot-device", type: "status", battery: 72 }, "*");

// Sixdot → device
window.addEventListener("sixdot:out", e => sendToHardware(e.detail));
// { type: "braille", text: "g", cells: [[1,2,4,5]] }
// { type: "haptic", pattern: "one short buzz" }

// Same page:
window.Sixdot.ingest({ type: "key", key: 2 });
```

## Running outside Claude

The AI tutor, the natural voice, voice commands and account sync use features of the Claude artifact runtime. Opened as a plain web page:

- lessons, progress, device bridge and all accessibility settings work;
- speech falls back to the browser's built-in voice;
- progress is saved in the browser (localStorage);
- the AI buttons are hidden and voice commands are unavailable.

To run those features on your own hosting, replace the `use("sample")` (AI), `use("dictation")` (speech to text) and `use("db")` (sync) calls in the script with your own backend, for example the Anthropic API and the Web Speech API.

## Repository layout

| Path | What it is |
|---|---|
| `index.html` | The whole app: markup, styles and script in one file |
| `tests/check_syntax.py` | Checks the app's script parses (needs Node) |
| `tests/smoke_test.py` | Opens the app in headless Chromium at desktop and phone widths, in light and dark, plays a full lesson by keyboard, opens every view, and fails on script errors or sideways scrolling |
| `docs/screenshots/` | Screenshots made by the smoke test |
| `claude-artifact/capabilities.json` | The Claude artifact features the published version turns on (AI, voice, dictation, saving) |

## Development

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium
python tests/check_syntax.py
python tests/smoke_test.py
```

![Home screen](docs/screenshots/home-desktop-light.png)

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

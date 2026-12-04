# Sixdot system design

**In one sentence:** a small tactile device with six keys and a braille cell, a voice-first web app, and an AI tutor (Claude or Meta Muse Spark) that learns from every answer, touch and pause.

The aim is a system a blind or low-vision learner can use alone from the first minute: no screen needed, no menus to memorise, nothing that has to be seen, and every action reachable in one step by key, voice or keyboard.

## The system at a glance

```mermaid
flowchart LR
  L((Learner))
  subgraph D[Sixdot device]
    K[6 keys: 1-4, Repeat, Next]
    C[Braille cell: 6 pins]
    H[Haptic motor]
    T[Touch pad over the cell]
  end
  subgraph A[Sixdot web app]
    LS[Lessons and adaptive levels]
    V[Speech out, voice commands in]
    P[Learning pattern tracking]
    TU[AI tutor and photo reading]
  end
  subgraph AI[AI engine]
    CL[Claude]
    MU[Meta Muse Spark + Muse Voice Transcribe]
  end
  S[(Private progress store)]
  TE((Teacher or parent))

  L -- presses, touches --> K & T
  C & H -- feels --> L
  V -- hears --> L
  L -- speaks --> V
  D <-- USB serial, JSON lines --> A
  TU <--> CL
  TU <--> MU
  P --> S
  S -- export --> TE
```

| Part | What it does | Where it lives in this repo |
|---|---|---|
| Device | Keys for answering, a braille cell that shows the question, haptics for feedback, a touch pad that measures how long a finger rests on the cell | `firmware/sixdot_device/` |
| Web app | Lessons, speech, voice commands, progress, accessibility settings | `index.html` |
| Server | Holds the Meta Muse key and forwards chat, photos and voice to Muse | `server/server.js` |
| AI engine | Tutor, explanations, study plans, reading photos aloud, speech to text | Claude (inside Claude) or Meta Muse (through the server) |

## Ten rules that make it easy to use

These rules drive every screen, key and sound. When a new feature is added, it has to follow them.

1. **One layout, always.** The same six keys mean the same thing on every screen: 1 to 4 answer, Repeat repeats (outside a lesson it says where you are), Next moves on (outside a lesson it starts the next one). Nothing is ever remapped.
2. **Never more than four choices.** Every question has at most four answers, matching the four answer keys. Long lists are split into steps.
3. **Three ways to do everything.** Each action works by device key, by voice ("answer two", "next", "show progress") and by keyboard or screen reader. If one way fails, the other two still work.
4. **You always know where you are.** Every page announces itself when it opens. "Where am I" and the Repeat key are always available.
5. **Sound and touch come before words.** A rising chime or one buzz means right, a low tone or two buzzes means not quite, a tick means the page changed. The learner knows the result before the sentence starts.
6. **No time pressure.** Questions never time out. Moving on automatically is off by default. Slow answers are tracked to help the learner, never to punish them.
7. **Short spoken sentences, key word first.** "Correct. G is dots 1, 2, 4 and 5." Not "Well done, that was the right answer, because the letter G…"
8. **Mistakes are cheap.** Exit and Stop always work. Nothing is deleted without asking twice. A wrong answer just means the item comes back later.
9. **Works with what they already use.** VoiceOver, NVDA, JAWS and TalkBack read everything. Sixdot's own voice can be switched off in one press so it never talks over a screen reader.
10. **Adjustable for low vision.** Large text options, pure black-and-yellow high contrast, a thick focus ring, no motion if wanted.

## The device

```
 ┌──────────────────────────────────────────────┐
 │                                              │
 │     ●  ○        ← braille cell, 6 pins       │
 │     ○  ●          (touch pad underneath)     │
 │     ○  ○                                     │
 │                                              │
 │   [ 1 ]   [ 2 ]   [ 3 ]   [ 4 ]              │
 │     •      ••     •••     ••••   ← raised    │
 │                                    dots on   │
 │   [ Repeat ]               [ Next ]   keys   │
 │      ◡ dimple                 ─ ridge        │
 └──────────────────────────────────────────────┘
          notch on the front edge = this way up
```

- **Answer keys** carry one to four raised dots, so each is known by touch.
- **Repeat** has a concave dimple and **Next** a raised ridge, so they can't be confused with answer keys.
- **A notch** on the front edge shows which way up the device is.
- **The braille cell** shows the current question: the letter to identify, the numbers of a sum, or the word being learned. Words play one cell at a time, with a short gap between cells.
- **The touch pad** under the cell measures how long the finger rests there before answering. Long touches and long pauses tell the system what feels hard.
- **Haptics:** one short buzz for right, two for not quite.

### Three ways to build the braille cell

| Option | How it feels | Cost and effort | Best for |
|---|---|---|---|
| Vibration dots: 6 coin motors under the fingertip positions | The dots buzz rather than rise | Lowest; easy to wire | First prototype, teaching which dots make a letter |
| Micro solenoid pins | Real raised dots, a click when they move | Low to medium; needs a 5 V supply and a driver | Hackathon demo of true braille |
| Commercial piezo braille cell | Real, quiet, refreshable braille | Much higher per cell | A product version |

The firmware drives all three the same way: six outputs, one per dot.

### Parts for the prototype

- ESP32 development board (USB serial now, Bluetooth later)
- 6 large tactile push buttons, with dots and shapes 3D-printed or glued on top
- 6 actuators (coin vibration motors or 5 V micro solenoids) and 1 extra vibration motor for haptics
- ULN2803 transistor array to drive the actuators (with flyback protection for solenoids)
- Copper tape for the touch pad
- 3D-printed case, USB cable

Wiring is listed at the top of `firmware/sixdot_device/sixdot_device.ino`.

## How the device and the app talk

One JSON message per line over USB serial at 115200 baud. The app connects with **Connect USB device** on its Device page (Chrome or Edge, when Sixdot is opened from its own address). The same messages work through `window.postMessage` or `window.Sixdot.ingest()` for other bridges, such as a Bluetooth helper app.

| Direction | Message | Meaning |
|---|---|---|
| Device → app | `{"type":"hello","firmware":"1.0.0"}` | Device is ready |
| Device → app | `{"type":"key","key":1}` | Key pressed: `1`–`4`, `"repeat"`, `"next"` |
| Device → app | `{"type":"touch","cell":0,"ms":1240}` | Finger rested on the cell for 1.24 s |
| Device → app | `{"type":"status","battery":72}` | Battery level |
| App → device | `{"type":"braille","text":"g","cells":[[1,2,4,5]]}` | Show these dots |
| App → device | `{"type":"haptic","pattern":"one short buzz"}` | Feedback: one buzz right, two buzzes not quite |

## How it learns the learner's pattern

**Signals collected on every question**

| Signal | Source | What it tells us |
|---|---|---|
| Right or wrong | Keys, voice, keyboard | What is known |
| Time to answer | App | Confidence and fluency |
| Touch time on the cell | Device touch pad | How hard the braille was to read |
| Long pauses (over 8 s) | App and device | Where the learner got stuck |
| Time of day | App | When the learner does best |
| Repeats and AI explanations asked for | App | Which items need another way of teaching |

**How the signals are used**

- **Missed items come back more often**: each miss raises an item's weight, each later correct answer lowers it.
- **Levels move by themselves**: 84% or better in a round moves up a level, under 50% moves down.
- **Best time of day**: the coach suggests learning new material at the time the learner scores best.
- **AI coach and plan**: the AI is given a short summary of these signals and writes a daily plan and a weekly plan in plain spoken sentences.

**Privacy**

- Each learner's progress is stored privately to them.
- Audio is turned into text and not kept.
- Photos are sent to the AI once to be read and are not stored.
- The learner or a teacher can export the data as JSON from the Progress page, or delete it all from the Accessibility page.

## The AI's job

| Task | How |
|---|---|
| Tutor chat | Short, warm answers written to be heard, with braille dots named by number |
| Explain a question | One tap or "explain" during a lesson; it hints rather than giving the answer away if the learner hasn't answered yet |
| Read a photo aloud | Photo of a worksheet, sign, menu or letter; the AI reads the text word for word, then describes the rest |
| Voice to text | Claude dictation inside Claude; Muse Voice Transcribe through the server; the browser's own recognition as a fallback |
| Coaching | Daily plan and weekly plan from the learner's pattern |

**Choosing the engine.** In Accessibility → AI engine: Automatic, Claude or Meta Muse Spark. Automatic uses Claude when Sixdot runs inside Claude and Meta Muse when it runs from the Sixdot server.

**Guardrails.** The app never needs the AI to work. Lessons, progress and the device all run without it. Prompts ask for plain spoken sentences with no lists, tables or emoji, under about 120 words.

## A session, step by step

1. The learner switches on the device. The dots rise one by one and it buzzes once, so they know it's on.
2. They press Next or say "start braille". The app says, "Question 1 of 6. Which letter is this? The cell has dots 1 and 5."
3. They feel the cell and press key 2. One buzz and a rising chime: "Correct. E is dots 1 and 5."
4. On a hard one they pause for 10 seconds, press Repeat, then answer wrong. Two buzzes: "Not quite. The answer is I." The item is marked to come back.
5. They say "explain". The tutor gives a memory trick for I and E.
6. At the end: "You answered 5 of 6 correctly. One more strong round moves you up."
7. That evening the coach notes that morning rounds go better and suggests learning new letters tomorrow morning.

## For the hackathon demo

1. Run the server with a Muse key (see the README) and open the app.
2. Choose **Start the voice tour** to show voice-first use.
3. Plug in the ESP32 device and choose **Connect USB device**, or use **Connect simulated device**.
4. Run a braille round with the device keys while the cell shows each letter.
5. Open the AI tutor, add a photo of a printed sign, and let Muse read it aloud.
6. Show the Progress page and the AI weekly plan.

## Next steps

- **Bluetooth** connection (Web Bluetooth), using the same messages.
- **More cells** on the device, so whole words show at once.
- **Turkish lessons and Turkish braille**, including ç, ğ, ı, ö, ş and ü.
- **Teacher dashboard** built on the JSON export.
- **Offline mode** for lessons and speech.

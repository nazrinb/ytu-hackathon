// Sixdot learning device firmware (ESP32, Arduino framework)
//
// Talks to the Sixdot web app over USB serial at 115200 baud, one JSON message per line.
// The app connects with "Connect USB device" on its Device page (Chrome or Edge).
//
//   Device -> app   {"type":"hello","firmware":"1.0.0"}
//                   {"type":"key","key":1}            1-4, "repeat", "next"
//                   {"type":"touch","cell":0,"ms":1240}
//   App -> device   {"type":"braille","text":"g","cells":[[1,2,4,5]]}
//                   {"type":"haptic","pattern":"one short buzz"}
//
// Hardware (see docs/SYSTEM_DESIGN.md):
//   6 key switches to GND (internal pull-ups)
//   6 braille actuators (coin vibration motors or 5 V micro solenoids) through a ULN2803 driver
//   1 haptic motor through the same driver
//   1 copper-tape touch pad over the braille cell, on an ESP32 touch pin
// On another board, change the pin numbers and remove the touch part.

#include <Arduino.h>

const char *FIRMWARE = "1.0.0";

// Keys: 1, 2, 3, 4, Repeat, Next
const uint8_t KEY_PINS[6] = {32, 33, 25, 26, 27, 14};
const char *KEY_NAMES[6] = {"1", "2", "3", "4", "\"repeat\"", "\"next\""};

// Braille dots 1-6 (left column 1-2-3 top to bottom, right column 4-5-6)
const uint8_t DOT_PINS[6] = {23, 22, 21, 19, 18, 5};
const uint8_t HAPTIC_PIN = 16;

#if defined(ESP32)
const uint8_t TOUCH_PIN = 4;          // T0
const uint16_t TOUCH_THRESHOLD = 30;  // lower reading = finger on pad; tune for your pad
#endif

const unsigned long DEBOUNCE_MS = 25;
const unsigned long CELL_SHOW_MS = 1500;  // multi-cell words are shown one cell at a time
const unsigned long CELL_GAP_MS = 400;

bool keyDown[6];
unsigned long keyChanged[6];

uint8_t cells[10];
uint8_t cellCount = 0;
uint8_t cellIndex = 0;
bool inGap = false;
unsigned long cellSince = 0;

bool touching = false;
unsigned long touchStart = 0;

String line;

void showMask(uint8_t mask) {
  for (uint8_t d = 0; d < 6; d++) digitalWrite(DOT_PINS[d], (mask >> d) & 1 ? HIGH : LOW);
}

void buzz(uint8_t times) {
  for (uint8_t i = 0; i < times; i++) {
    digitalWrite(HAPTIC_PIN, HIGH);
    delay(120);
    digitalWrite(HAPTIC_PIN, LOW);
    if (i + 1 < times) delay(110);
  }
}

// Reads every inner array of "cells":[[1,2],[3]] into bit masks (bit 0 = dot 1).
void parseCells(const String &s) {
  cellCount = 0;
  int i = s.indexOf("\"cells\":[");
  if (i < 0) return;
  i += 9;
  while (i < (int)s.length() && s[i] != ']' && cellCount < 10) {
    if (s[i] == '[') {
      uint8_t mask = 0;
      i++;
      while (i < (int)s.length() && s[i] != ']') {
        char c = s[i];
        if (c >= '1' && c <= '6') mask |= 1 << (c - '1');
        i++;
      }
      cells[cellCount++] = mask;
    }
    i++;
  }
}

void handleLine(const String &s) {
  if (s.indexOf("\"type\":\"braille\"") >= 0) {
    parseCells(s);
    cellIndex = 0;
    inGap = false;
    cellSince = millis();
    showMask(cellCount ? cells[0] : 0);
  } else if (s.indexOf("\"type\":\"haptic\"") >= 0) {
    buzz(s.indexOf("two") >= 0 ? 2 : 1);
  }
}

void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      line.trim();
      if (line.length()) handleLine(line);
      line = "";
    } else if (line.length() < 600) {
      line += c;
    }
  }
}

void readKeys() {
  unsigned long now = millis();
  for (uint8_t k = 0; k < 6; k++) {
    bool down = digitalRead(KEY_PINS[k]) == LOW;
    if (down != keyDown[k] && now - keyChanged[k] > DEBOUNCE_MS) {
      keyDown[k] = down;
      keyChanged[k] = now;
      if (down) {
        Serial.print("{\"type\":\"key\",\"key\":");
        Serial.print(KEY_NAMES[k]);
        Serial.println("}");
      }
    }
  }
}

void readTouch() {
#if defined(ESP32)
  bool now = touchRead(TOUCH_PIN) < TOUCH_THRESHOLD;
  if (now && !touching) {
    touching = true;
    touchStart = millis();
  } else if (!now && touching) {
    touching = false;
    unsigned long ms = millis() - touchStart;
    if (ms > 150) {
      Serial.print("{\"type\":\"touch\",\"cell\":");
      Serial.print(cellIndex);
      Serial.print(",\"ms\":");
      Serial.print(ms);
      Serial.println("}");
    }
  }
#endif
}

// With one physical cell, a word like "cat" plays as c, gap, a, gap, t, gap, and repeats.
void stepCells() {
  if (cellCount < 2) return;
  unsigned long now = millis();
  if (!inGap && now - cellSince >= CELL_SHOW_MS) {
    inGap = true;
    cellSince = now;
    showMask(0);
  } else if (inGap && now - cellSince >= CELL_GAP_MS) {
    inGap = false;
    cellSince = now;
    cellIndex = (cellIndex + 1) % cellCount;
    showMask(cells[cellIndex]);
  }
}

void setup() {
  Serial.begin(115200);
  for (uint8_t k = 0; k < 6; k++) {
    pinMode(KEY_PINS[k], INPUT_PULLUP);
    keyDown[k] = false;
    keyChanged[k] = 0;
  }
  for (uint8_t d = 0; d < 6; d++) pinMode(DOT_PINS[d], OUTPUT);
  pinMode(HAPTIC_PIN, OUTPUT);
  showMask(0);
  // Start-up check you can feel: dots rise 1 to 6, then one buzz.
  for (uint8_t d = 0; d < 6; d++) { showMask(1 << d); delay(120); }
  showMask(0);
  buzz(1);
  Serial.print("{\"type\":\"hello\",\"firmware\":\"");
  Serial.print(FIRMWARE);
  Serial.println("\"}");
}

void loop() {
  readSerial();
  readKeys();
  readTouch();
  stepCells();
}

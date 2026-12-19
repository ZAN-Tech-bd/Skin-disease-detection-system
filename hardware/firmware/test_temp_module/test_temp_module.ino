/*
 * Digital Temperature Module test (LM393 comparator + thermistor, KY-028 type)
 * Board : ESP32-S3 CAM
 * Wiring: VCC -> 3.3V | GND -> GND | DO -> GPIO 3
 *
 * The DO pin only gives HIGH/LOW. The trip temperature is set with the
 * blue potentiometer on the module. Most modules: DO = HIGH when hotter
 * than the threshold, LOW when cooler (the module LED shows the state).
 * If yours is the opposite, set ACTIVE_HIGH to false.
 */

#define TEMP_DO_PIN   3
#define ACTIVE_HIGH   true    // true: HIGH = "HOT", false: LOW = "HOT"
#define SAMPLE_MS     200     // how often to read
#define STABLE_COUNT  3       // consecutive equal reads before accepting a change (debounce)

int  lastState   = -1;        // last accepted state (-1 = unknown)
int  candidate   = -1;
int  stableReads = 0;
unsigned long lastSample = 0;
unsigned long changes    = 0;

void setup() {
  Serial.begin(115200);
  delay(1500);               // let USB-CDC come up on ESP32-S3
  pinMode(TEMP_DO_PIN, INPUT);   // module drives the pin; no pull needed
  Serial.println();
  Serial.println("=== Digital Temperature Module test ===");
  Serial.println("DO -> GPIO3, VCC -> 3.3V");
  Serial.println("Warm the sensor (finger / hair dryer) or turn the pot and watch the state change.");
  Serial.println();
}

void loop() {
  if (millis() - lastSample < SAMPLE_MS) return;
  lastSample = millis();

  int raw = digitalRead(TEMP_DO_PIN);
  bool hot = ACTIVE_HIGH ? (raw == HIGH) : (raw == LOW);
  int state = hot ? 1 : 0;

  // simple debounce
  if (state == candidate) {
    if (stableReads < STABLE_COUNT) stableReads++;
  } else {
    candidate = state;
    stableReads = 1;
  }

  if (stableReads >= STABLE_COUNT && candidate != lastState) {
    lastState = candidate;
    changes++;
    Serial.printf("[%lu ms] DO raw=%d  ->  %s   (changes: %lu)\n",
                  millis(), raw,
                  lastState ? "HOT  (above threshold)" : "COOL (below threshold)",
                  changes);
  }

  // heartbeat every 2 s so you know it is alive
  static unsigned long hb = 0;
  if (millis() - hb > 2000) {
    hb = millis();
    Serial.printf("raw=%d  state=%s\n", raw, lastState == 1 ? "HOT" : lastState == 0 ? "COOL" : "...");
  }
}

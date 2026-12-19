/*
  Skin Scanner / Health Monitor firmware - ESP32-S3 CAM + body sensors, talks to the PC over the serial port.

  Sensors: GY-906 (MLX90614) skin temperature, digital temperature module (GPIO3, "temp_hot"), MAX30102 finger pulse, Pulse Sensor Amped, AD8232 ECG,
           buzzer, push button. Pins are in config.h.

  Arduino setup (Arduino-ESP32 core 3.x):
    Board:               ESP32S3 Dev Module
    USB CDC On Boot:     Disabled when you use the UART/COM port (CH343), Enabled for the native USB port
    PSRAM:               OPI PSRAM (use "QSPI PSRAM" if your board has a quad PSRAM)
    Library:             "SparkFun MAX3010x Pulse and Proximity Sensor Library"

  Protocol (see hardware/README.md):
    device -> PC   {"type":"sensors",...}\n   once per second
                   {"type":"hello",...}\n     after boot and on PING
                   {"type":"button"}\n        when the push button is pressed
                   IMG <n>\n<n JPEG bytes>\n  answer to CAPTURE
                   ERR <message>\n
                       {"type":"ecg","s":[...]}\n  ECG samples (250 Hz, 50 per message)
                   {"type":"result","bpm":..,"spo2":..,"ecg":[...]}\n  fixed measurement result (once per person)
                   {"type":"reset"}\n         measurement cleared (double-click or RESET)
    PC -> device   PING | RESET | CAPTURE (VGA photo) | FRAME (small preview) | BUZZ <ms> | LED <n> (ignored)
*/
#include <Arduino.h>
#include <Wire.h>
#include "esp_camera.h"
#include "config.h"
#if USE_WIFI
#include <WiFi.h>
#include <WebServer.h>
#include "dashboard.h"
static WebServer server(80);
#endif

#if USE_MAX30102
#include "MAX30105.h"
#include "heartRate.h"
MAX30105 max30;
#endif

#define FW_VERSION "2.1"

static bool cameraOk = false;
static unsigned long lastSensors = 0;
static String cmdBuf;

// ------------------------------------------------------------------ buzzer / button
static void resetMeasurement();
static int seqLeft = 0; static bool seqOn = false; static unsigned long seqAt = 0;
static void beepN(int n) { seqLeft = n; seqOn = false; seqAt = millis(); }
static unsigned long buzzUntil = 0;
static void buzz(unsigned ms) {
  digitalWrite(PIN_BUZZER, HIGH);
  buzzUntil = millis() + ms;
}
static void buzzService() {
  if (seqLeft > 0 && (long)(millis() - seqAt) >= 0) {
    if (!seqOn) { digitalWrite(PIN_BUZZER, HIGH); seqOn = true; seqAt = millis() + 110; }
    else { digitalWrite(PIN_BUZZER, LOW); seqOn = false; seqLeft--; seqAt = millis() + 130; }
  }
  if (buzzUntil && (long)(millis() - buzzUntil) >= 0) { digitalWrite(PIN_BUZZER, LOW); buzzUntil = 0; }
}

static bool lastButton = false;
static unsigned long lastButtonMs = 0, buttonDownAt = 0, lastClickAt = 0;
static bool buttonDown = false, buttonFocused = false;
static const unsigned long HOLD_MS = 3000;           // hold this long to "focus", release to take the photo
static void buttonService() {
  bool down = (digitalRead(PIN_BUTTON) == LOW);
  buttonDown = down;
  unsigned long now = millis();
  if (down && !lastButton && now - lastButtonMs > 50) {
    lastButtonMs = now; buttonDownAt = now; buttonFocused = false;
    Serial.println("{\"type\":\"button\",\"state\":\"down\"}");
  } else if (down && lastButton && !buttonFocused && now - buttonDownAt >= HOLD_MS) {
    buttonFocused = true;
    buzz(200);
    Serial.println("{\"type\":\"button\",\"state\":\"focus\"}");
  } else if (!down && lastButton && now - lastButtonMs > 50) {
    lastButtonMs = now;
    if (buttonFocused) { buzz(80); Serial.println("{\"type\":\"button\",\"state\":\"shot\"}"); }
    else {
      Serial.println("{\"type\":\"button\",\"state\":\"cancel\"}");
      if (now - buttonDownAt < 600) {                  // a quick click; two in a row = double-click = start over
        if (lastClickAt && now - lastClickAt < 600) { lastClickAt = 0; resetMeasurement(); }
        else lastClickAt = now;
      }
    }
    buttonFocused = false;
  }
  lastButton = down;
}

// ------------------------------------------------------------------ camera
static bool initCamera() {
  camera_config_t c = {};
  c.ledc_channel = LEDC_CHANNEL_0;
  c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = CAM_PIN_D0;  c.pin_d1 = CAM_PIN_D1;  c.pin_d2 = CAM_PIN_D2;  c.pin_d3 = CAM_PIN_D3;
  c.pin_d4 = CAM_PIN_D4;  c.pin_d5 = CAM_PIN_D5;  c.pin_d6 = CAM_PIN_D6;  c.pin_d7 = CAM_PIN_D7;
  c.pin_xclk = CAM_PIN_XCLK;  c.pin_pclk = CAM_PIN_PCLK;
  c.pin_vsync = CAM_PIN_VSYNC;  c.pin_href = CAM_PIN_HREF;
  c.pin_sccb_sda = CAM_PIN_SIOD;  c.pin_sccb_scl = CAM_PIN_SIOC;
  c.pin_pwdn = CAM_PIN_PWDN;  c.pin_reset = CAM_PIN_RESET;
  c.xclk_freq_hz = 20000000;
  c.pixel_format = PIXFORMAT_JPEG;
  c.frame_size = IMAGE_FRAME_SIZE;
  c.jpeg_quality = IMAGE_JPEG_QUALITY;
  c.fb_count = 2;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;
  if (esp_camera_init(&c) != ESP_OK) return false;
  sensor_t *s = esp_camera_sensor_get();
  if (s) { s->set_whitebal(s, 1); s->set_exposure_ctrl(s, 1); s->set_gain_ctrl(s, 1); }
  return true;
}

static framesize_t curSize = IMAGE_FRAME_SIZE;
static void setSize(framesize_t fs) {
  if (fs == curSize) return;
  sensor_t *sn = esp_camera_sensor_get();
  if (!sn) return;
  sn->set_framesize(sn, fs);
  curSize = fs;
  delay(150);
  for (int i = 0; i < 2; i++) { camera_fb_t *old = esp_camera_fb_get(); if (old) esp_camera_fb_return(old); }
}

static void sendCapture(bool preview) {
  if (!cameraOk) { Serial.println("ERR camera not initialised"); return; }
  setSize(preview ? FRAMESIZE_QVGA : IMAGE_FRAME_SIZE);
  if (!preview) for (int i = 0; i < 2; i++) { camera_fb_t *old = esp_camera_fb_get(); if (old) esp_camera_fb_return(old); }
  camera_fb_t *fb = esp_camera_fb_get();
  if (!fb) { Serial.println("ERR capture failed"); return; }
  Serial.printf("IMG %u\n", (unsigned)fb->len);
  Serial.write(fb->buf, fb->len);
  Serial.print("\n");
  Serial.flush();
  esp_camera_fb_return(fb);
}

// ------------------------------------------------------------------ MLX90614 (GY-906)
#if USE_MLX90614
static float mlxRead(uint8_t reg) {                  // returns degrees C, NAN on error
  Wire.beginTransmission(0x5A);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return NAN;
  if (Wire.requestFrom((uint8_t)0x5A, (uint8_t)3) != 3) return NAN;
  uint16_t raw = Wire.read();
  raw |= (uint16_t)Wire.read() << 8;
  Wire.read();                                        // PEC byte, not checked
  if (raw & 0x8000) return NAN;                       // error flag
  return raw * 0.02f - 273.15f;
}
#endif

// ------------------------------------------------------------------ MAX30102
#if USE_MAX30102
static bool maxOk = false;
static uint32_t maxIr = 0, maxRed = 0;
static float maxBpm = NAN;
static unsigned long lastMaxBeat = 0;
static float maxAvg = 0;
static const uint32_t FINGER_IR_MIN = MAX_FINGER_IR_MIN;
static const int SPO2_N = 100;                       // 4 s of samples at 25 sps
static float redBuf[SPO2_N], irBuf[SPO2_N];
static int spoN = 0, spoPos = 0;
static float spo2Calc() {                            // approximate, uncalibrated ratio-of-ratios
  if (spoN < SPO2_N) return NAN;
  double mr = 0, mi = 0;
  for (int i = 0; i < SPO2_N; i++) { mr += redBuf[i]; mi += irBuf[i]; }
  mr /= SPO2_N; mi /= SPO2_N;
  double vr = 0, vi = 0;
  for (int i = 0; i < SPO2_N; i++) { vr += (redBuf[i] - mr) * (redBuf[i] - mr); vi += (irBuf[i] - mi) * (irBuf[i] - mi); }
  double acr = sqrt(vr / SPO2_N), aci = sqrt(vi / SPO2_N);
  if (mr <= 0 || mi <= 0 || aci < 1 || acr < 1) return NAN;
  double R = (acr / mr) / (aci / mi);
  double sp = 110.0 - 25.0 * R;
  if (sp > 100) sp = 100;
  if (sp < 70) return NAN;
  return (float)sp;
}

static unsigned long lastMaxTry = 0;
static void maxService() {
  if (!maxOk) {                                        // sensor missing / loose wire: retry every 3 s
    if (millis() - lastMaxTry > 3000) {
      lastMaxTry = millis();
      Wire.setClock(100000);
      maxOk = max30.begin(Wire, I2C_SPEED_STANDARD, 0x57);
      if (maxOk) max30.setup(MAX_LED_CURRENT, 4, 2, 100, 411, MAX_ADC_RANGE);
      Wire.setClock(50000);
    }
    return;
  }
  max30.check();                                       // pull samples from the sensor FIFO
  while (max30.available()) {
    maxIr = max30.getFIFOIR();
    maxRed = max30.getFIFORed();
    max30.nextSample();
    if (maxIr < FINGER_IR_MIN) { maxBpm = NAN; maxAvg = 0; spoN = 0; spoPos = 0; continue; }
    redBuf[spoPos] = (float)maxRed; irBuf[spoPos] = (float)maxIr;
    spoPos = (spoPos + 1) % SPO2_N; if (spoN < SPO2_N) spoN++;
    if (checkForBeat((long)maxIr)) {
      unsigned long now = millis();
      if (lastMaxBeat) {
        float bpm = 60000.0f / (now - lastMaxBeat);
        if (bpm > 30 && bpm < 220) {
          maxAvg = (maxAvg == 0) ? bpm : (maxAvg * 0.7f + bpm * 0.3f);
          maxBpm = maxAvg;
        }
      }
      lastMaxBeat = now;
    }
  }
  if (maxIr >= FINGER_IR_MIN && lastMaxBeat && millis() - lastMaxBeat > 5000) maxBpm = NAN;
}
#endif

// ------------------------------------------------------------------ Pulse Sensor Amped (500 Hz)
#if USE_PULSE
static unsigned long lastPulseSample = 0;
static int pulseRaw = 0;
static float pulseBpm = NAN;
static float pulseAvg = 0;
static int pThresh = 2048, pPeak = 0, pTrough = 4095;
static bool pPulse = false;
static unsigned long pLastBeat = 0;

static void pulseService() {
  unsigned long us = micros();
  if (us - lastPulseSample < 2000) return;             // 500 Hz
  lastPulseSample = us;
  pulseRaw = analogRead(PIN_PULSE_ADC);
  unsigned long now = millis();
  if (pulseRaw < pThresh && pulseRaw < pTrough) pTrough = pulseRaw;
  if (pulseRaw > pThresh && pulseRaw > pPeak) pPeak = pulseRaw;
  if (pPeak - pTrough > 200 && pulseRaw > pThresh && !pPulse && (now - pLastBeat) > 300) {
    pPulse = true;
    if (pLastBeat) {
      float bpm = 60000.0f / (now - pLastBeat);
      if (bpm > 40 && bpm < 200 && (pulseAvg == 0 || fabsf(bpm - pulseAvg) < pulseAvg * 0.3f)) { pulseAvg = (pulseAvg == 0) ? bpm : (pulseAvg * 0.7f + bpm * 0.3f); pulseBpm = pulseAvg; }
    }
    pLastBeat = now;
  }
  if (pulseRaw < pThresh && pPulse) {
    pPulse = false;
    int amp = pPeak - pTrough;
    pThresh = pTrough + amp / 2;
    pPeak = pThresh; pTrough = pThresh;
  }
  if (pLastBeat && now - pLastBeat > 2500) {           // no beat for 2.5 s -> reset
    pThresh = 2048; pPeak = 0; pTrough = 4095; pulseBpm = NAN; pulseAvg = 0;
  }
}
#endif

// ------------------------------------------------------------------ AD8232 ECG
#if USE_ECG
static int ecgRaw = 0;
static uint16_t ecgBuf[50];
static int ecgN = 0;
static unsigned long lastEcgUs = 0;
#define ECG_RING 1250
static uint16_t ecgRing[ECG_RING];                   // last 5 s (Wi-Fi dashboard + result snapshot)
static int ecgRingPos = 0;
static void ecgService() {                           // 250 Hz, sent 50 samples at a time
  unsigned long us = micros();
  if (us - lastEcgUs < 4000) return;
  lastEcgUs = us;
  ecgRaw = analogRead(PIN_ECG_ADC);
  ecgBuf[ecgN++] = (uint16_t)ecgRaw;
  ecgRing[ecgRingPos] = (uint16_t)ecgRaw; ecgRingPos = (ecgRingPos + 1) % ECG_RING;
  if (ecgN >= 50) {
    String m = "{\"type\":\"ecg\",\"s\":[";
    for (int i = 0; i < 50; i++) { if (i) m += ','; m += ecgBuf[i]; }
    m += "]}";
    Serial.println(m);
    ecgN = 0;
  }
}
#endif

// ------------------------------------------------------------------ digital temperature module (LM393, DO -> GPIO3)
// DO is HIGH/LOW only: it flips when the thermistor is warmer than the level set with the module's potentiometer.
// "hot" = warmer than that level (a finger / skin on the sensor). Same logic as the working bench test sketch.
#if USE_KY028
static bool ky028Hot = false;                        // debounced state
static bool ky028Known = false;                      // true after the first accepted reading
static int ky028Raw = 0;
static int ky028Cand = -1, ky028Stable = 0;
static unsigned long ky028Last = 0;
static float tempMv = NAN, tempC = NAN;                // raw millivolts at AO / temperature in degrees C
static float tempCalc(float v) {                       // NTC Beta equation, NAN when out of range
  const float VCC = 3300.0f;
  if (v < 50 || v > VCC - 50) return NAN;
  float r = TEMP_NTC_ON_VCC ? TEMP_R_FIXED * (VCC - v) / v : TEMP_R_FIXED * v / (VCC - v);
  float t = 1.0f / (1.0f / 298.15f + logf(r / TEMP_R0) / TEMP_BETA) - 273.15f + TEMP_OFFSET_C;
  return (t < -10 || t > 80) ? NAN : t;
}
static void tempAnalogService() {                      // 4 Hz
  static unsigned long last = 0;
  if (millis() - last < 250) return;
  last = millis();
  uint32_t sum = 0;
  for (int i = 0; i < 16; i++) sum += analogReadMilliVolts(PIN_TEMP_AO);
  tempMv = sum / 16.0f;
  float t = tempCalc(tempMv);
  if (isnan(t)) { tempC = NAN; return; }
  tempC = isnan(tempC) ? t : tempC + (t - tempC) * 0.25f;
}
static void ky028Service() {
  unsigned long now = millis();
  if (now - ky028Last < TEMP_SAMPLE_MS) return;
  ky028Last = now;
  tempAnalogService();
  ky028Raw = (!isnan(tempC) && tempC >= TEMP_WARM_C) ? 1 : 0;   // warm flag from the real temperature
  int state = (TEMP_ACTIVE_HIGH ? (ky028Raw == HIGH) : (ky028Raw == LOW)) ? 1 : 0;
  if (state == ky028Cand) { if (ky028Stable < TEMP_STABLE_COUNT) ky028Stable++; }
  else { ky028Cand = state; ky028Stable = 1; }
  if (ky028Stable >= TEMP_STABLE_COUNT) { ky028Hot = (ky028Cand == 1); ky028Known = true; }
}
#endif

// ------------------------------------------------------------------ one-shot measurement
// READY -> (finger on sensor) MEASURING for MEASURE_MS of good signal -> DONE (values stay fixed)
// Double-click the button (or the RESET command) clears it for the next person.
enum { M_READY, M_MEASURING, M_DONE };
static int mState = M_READY;
static unsigned long mAccum = 0, mLastTick = 0, mLastSignal = 0, mLastSample = 0;
static float bpmS[40], spoS[40]; static int nBpm = 0, nSpo = 0;
static float resBpm = NAN, resSpo2 = NAN;
static uint16_t ecgSnap[ECG_RING]; static int ecgSnapN = 0;

static float medianOf(float *a, int n) {
  if (n == 0) return NAN;
  for (int i = 1; i < n; i++) { float k = a[i]; int j = i - 1; while (j >= 0 && a[j] > k) { a[j + 1] = a[j]; j--; } a[j + 1] = k; }
  return a[n / 2];
}

static void sendResult() {
  String m = "{\"type\":\"result\"";
  m += ",\"bpm\":"; m += isnan(resBpm) ? String("null") : String(resBpm, 0);
  m += ",\"spo2\":"; m += isnan(resSpo2) ? String("null") : String(resSpo2, 0);
  m += ",\"ecg\":[";
  for (int i = 0; i < ecgSnapN; i++) { if (i) m += ','; m += ecgSnap[i]; }
  m += "]}";
  Serial.println(m);
}

static void resetMeasurement() {
  mState = M_READY; mAccum = 0; nBpm = nSpo = 0; resBpm = resSpo2 = NAN; ecgSnapN = 0;
#if USE_MAX30102
  spoN = 0; spoPos = 0; maxBpm = NAN; maxAvg = 0;
#endif
  buzz(250);
  Serial.println("{\"type\":\"reset\"}");
}

static void measureService() {
  if (mState == M_DONE) return;
  unsigned long now = millis();
  float bpm = NAN, spo = NAN; bool signal = false;
#if USE_MAX30102
  if (maxOk) { signal = maxIr >= FINGER_IR_MIN; bpm = maxBpm; spo = signal ? spo2Calc() : NAN; }
#endif
#if USE_PULSE
  if (!signal && !isnan(pulseBpm)
#if USE_MAX30102
      && !maxOk
#endif
     ) { signal = true; bpm = pulseBpm; }
#endif
  if (signal) mLastSignal = now;
  if (mState == M_READY) {
    if (signal) { mState = M_MEASURING; mAccum = 0; nBpm = nSpo = 0; mLastTick = now; mLastSample = now; buzz(60); }
    return;
  }
  // MEASURING
  if (!signal && now - mLastSignal > 3000) {            // finger lifted: start again
    mState = M_READY; mAccum = 0; nBpm = nSpo = 0; return;
  }
  if (signal) mAccum += now - mLastTick;
  mLastTick = now;
  if (signal && now - mLastSample >= 500) {
    mLastSample = now;
    if (!isnan(bpm) && nBpm < 40) bpmS[nBpm++] = bpm;
    if (!isnan(spo) && nSpo < 40) spoS[nSpo++] = spo;
  }
  if (mAccum >= MEASURE_MS && nBpm >= 5) {
    resBpm = medianOf(bpmS, nBpm);
    resSpo2 = nSpo >= 5 ? medianOf(spoS, nSpo) : NAN;
    ecgSnapN = 0;
#if USE_ECG
    if (!(digitalRead(PIN_ECG_LO_P) || digitalRead(PIN_ECG_LO_N))) {
      for (int i = 0; i < ECG_RING; i += 2) ecgSnap[ecgSnapN++] = ecgRing[(ecgRingPos + i) % ECG_RING];   // 125 Hz, 5 s
    }
#endif
    mState = M_DONE;
    beepN(3);
    sendResult();
  }
}

// ------------------------------------------------------------------ report
static void appendNum(String &s, const char *key, float v, int digits) {
  s += ",\""; s += key; s += "\":";
  if (isnan(v)) s += "null"; else s += String(v, digits);
}

static String buildSensors() {
  String j = "{\"type\":\"sensors\",\"t\":" + String(millis());
#if USE_MLX90614
  appendNum(j, "skin_temp_c", mlxRead(0x07), 1);
  appendNum(j, "ambient_ir_c", mlxRead(0x06), 1);
#endif
#if USE_KY028
  appendNum(j, "temp_c", tempC, 1);
  appendNum(j, "temp_mv", tempMv, 0);
  j += String(",\"temp_hot\":") + (ky028Hot ? "true" : "false");
  j += String(",\"temp_sensor_ok\":") + (ky028Known ? "true" : "false");
  j += String(",\"temp_raw\":") + ky028Raw;
#endif
#if USE_MAX30102
  bool finger = maxOk && maxIr >= FINGER_IR_MIN;
  j += String(",\"max30102_ok\":") + (maxOk ? "true" : "false");
  j += String(",\"finger\":") + (finger ? "true" : "false");
  appendNum(j, "max_bpm", maxBpm, 0);
  appendNum(j, "spo2", finger ? spo2Calc() : NAN, 0);
  appendNum(j, "max_ir", maxOk ? (float)maxIr : NAN, 0);
  appendNum(j, "max_red", maxOk ? (float)maxRed : NAN, 0);
#endif
#if USE_PULSE
  appendNum(j, "pulse_bpm", pulseBpm, 0);
  appendNum(j, "pulse_raw", (float)pulseRaw, 0);
#endif
#if USE_ECG
  bool leadsOff = digitalRead(PIN_ECG_LO_P) || digitalRead(PIN_ECG_LO_N);
  j += String(",\"ecg_leads_off\":") + (leadsOff ? "true" : "false");
  appendNum(j, "ecg_raw", leadsOff ? NAN : (float)ecgRaw, 0);
#endif
  j += String(",\"state\":\"") + (mState == M_DONE ? "done" : mState == M_MEASURING ? "measuring" : "ready") + "\"";
  j += ",\"progress\":" + String(mState == M_DONE ? 100 : (int)min(100UL, mAccum * 100UL / MEASURE_MS));
  appendNum(j, "res_bpm", resBpm, 0);
  appendNum(j, "res_spo2", resSpo2, 0);
  j += String(",\"button\":") + (buttonDown ? "true" : "false");
  j += "}";
  return j;
}

static void sendSensors() { Serial.println(buildSensors()); }

static void sendHello() {
  Serial.printf("{\"type\":\"hello\",\"device\":\"skin-scanner\",\"fw\":\"%s\",\"camera\":%s"
#if USE_MAX30102
                ",\"max30102\":%s"
#endif
                "}\n",
                FW_VERSION, cameraOk ? "true" : "false"
#if USE_MAX30102
                , maxOk ? "true" : "false"
#endif
  );
}

// ------------------------------------------------------------------ commands
static void handleCommand(String cmd) {
  cmd.trim();
  if (cmd == "PING") { sendHello(); if (mState == M_DONE) sendResult(); }
  else if (cmd == "RESET") resetMeasurement();
  else if (cmd == "CAPTURE") sendCapture(false);
  else if (cmd == "FRAME") sendCapture(true);
  else if (cmd.startsWith("BUZZ ")) buzz((unsigned)constrain(cmd.substring(5).toInt(), 1, 2000));
  else if (cmd.startsWith("LED ")) { /* no LED on this build */ }
  else if (cmd.length()) Serial.println("ERR unknown command");
}

#if USE_WIFI
static void webSetup() {
  WiFi.mode(WIFI_AP);
  WiFi.softAP(WIFI_AP_SSID, WIFI_AP_PASSWORD);
  server.on("/", []() { server.send_P(200, "text/html", DASHBOARD_HTML); });
  server.on("/api/sensors", []() { server.sendHeader("Cache-Control", "no-store"); server.send(200, "application/json", buildSensors()); });
  server.on("/api/ecg", []() {
    String m = "{\"s\":[";
    for (int i = 0; i < 250; i++) { if (i) m += ','; m += ecgRing[(ecgRingPos + ECG_RING - 250 + i) % ECG_RING]; }
    m += "]}";
    server.sendHeader("Cache-Control", "no-store");
    server.send(200, "application/json", m);
  });
  server.on("/api/result", []() {
    String m = String("{\"state\":\"") + (mState == M_DONE ? "done" : mState == M_MEASURING ? "measuring" : "ready") + "\"";
    m += ",\"bpm\":"; m += isnan(resBpm) ? String("null") : String(resBpm, 0);
    m += ",\"spo2\":"; m += isnan(resSpo2) ? String("null") : String(resSpo2, 0);
    m += ",\"ecg\":[";
    for (int i = 0; i < ecgSnapN; i++) { if (i) m += ','; m += ecgSnap[i]; }
    m += "]}";
    server.sendHeader("Cache-Control", "no-store");
    server.send(200, "application/json", m);
  });
  server.on("/api/reset", []() { resetMeasurement(); server.send(200, "application/json", "{\"ok\":true}"); });
  server.on("/frame.jpg", []() {
    if (!cameraOk) { server.send(503, "text/plain", "camera not initialised"); return; }
    setSize(FRAMESIZE_QVGA);
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) { server.send(500, "text/plain", "capture failed"); return; }
    server.sendHeader("Cache-Control", "no-store");
    server.setContentLength(fb->len);
    server.send(200, "image/jpeg", "");
    server.client().write(fb->buf, fb->len);
    esp_camera_fb_return(fb);
  });
  server.begin();
}
#endif

void setup() {
  Serial.begin(921600);
  Serial.setTxBufferSize(8192);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_ECG_LO_P, INPUT);
  pinMode(PIN_ECG_LO_N, INPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_PULSE_ADC, ADC_11db);
  analogSetPinAttenuation(PIN_ECG_ADC, ADC_11db);
#if USE_KY028
  pinMode(PIN_TEMP_AO, INPUT);
  analogSetPinAttenuation(PIN_TEMP_AO, ADC_11db);
#endif

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setTimeOut(50);
#if USE_MAX30102
  maxOk = max30.begin(Wire, I2C_SPEED_STANDARD, 0x57);
  if (maxOk) max30.setup(MAX_LED_CURRENT, 4, 2, 100, 411, MAX_ADC_RANGE);   // LED current ~6 mA, avg 4, red+IR, 100 sps
#endif
  Wire.setClock(50000);                                   // MLX90614 (SMBus) safe speed
  cameraOk = initCamera();
#if USE_WIFI
  webSetup();
#endif
  delay(300);
  sendHello();
  buzz(60);                                               // power-on beep
}

void loop() {
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\n') { handleCommand(cmdBuf); cmdBuf = ""; }
    else if (cmdBuf.length() < 64) cmdBuf += ch;
  }
#if USE_MAX30102
  maxService();
#endif
#if USE_PULSE
  pulseService();
#endif
#if USE_ECG
  ecgService();
#endif
#if USE_WIFI
  server.handleClient();
#endif
#if USE_KY028
  ky028Service();
#endif
  measureService();
  buttonService();
  buzzService();
  if (millis() - lastSensors >= SENSOR_PERIOD_MS) {
    lastSensors = millis();
    sendSensors();
  }
}

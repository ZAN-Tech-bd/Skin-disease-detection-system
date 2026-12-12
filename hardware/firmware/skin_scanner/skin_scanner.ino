/*
  Skin Scanner firmware - ESP32-S3 CAM + skin / environment sensors, talks to the PC over USB.

  Arduino IDE setup (Arduino-ESP32 core 3.x):
    Board:               ESP32S3 Dev Module
    USB CDC On Boot:     Enabled          <- required, the PC link uses the USB port
    PSRAM:               OPI PSRAM        (use "QSPI PSRAM" if your board has a quad PSRAM)
    Flash size / mode:   match your board (8MB or 16MB, QIO)
    Library (only if USE_DHT = 1): "DHT sensor library" by Adafruit (+ "Adafruit Unified Sensor")

  Protocol (see hardware/README.md):
    device -> PC   {"type":"sensors",...}\n   once per second
                   {"type":"hello",...}\n     after boot and on PING
                   IMG <n>\n<n JPEG bytes>\n  answer to CAPTURE
                   ERR <message>\n
    PC -> device   PING | CAPTURE | LED <0-255>
*/
#include <Arduino.h>
#include <Wire.h>
#include "esp_camera.h"
#include "config.h"

#if USE_DHT
#include <DHT.h>
DHT dht(PIN_DHT, DHT22);
#endif

#define FW_VERSION "1.0"

static bool cameraOk = false;
static uint8_t ledLevel = 0;
static unsigned long lastSensors = 0;
static String cmdBuf;

// ------------------------------------------------------------------ LED
static void setLed(uint8_t level) {
  ledLevel = level;
  ledcWrite(PIN_LED, level);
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

static void sendCapture() {
  if (!cameraOk) { Serial.println("ERR camera not initialised"); return; }
  bool wasOff = (ledLevel == 0);
  if (wasOff) { setLed(255); delay(150); }          // light the skin while shooting
  // drop frames queued before the light came on, so exposure matches the lighting
  for (int i = 0; i < 2; i++) { camera_fb_t *old = esp_camera_fb_get(); if (old) esp_camera_fb_return(old); }
  camera_fb_t *fb = esp_camera_fb_get();
  if (wasOff) setLed(0);
  if (!fb) { Serial.println("ERR capture failed"); return; }
  Serial.printf("IMG %u\n", (unsigned)fb->len);
  Serial.write(fb->buf, fb->len);
  Serial.print("\n");
  Serial.flush();
  esp_camera_fb_return(fb);
}

// ------------------------------------------------------------------ sensors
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

#if USE_BH1750
static bool bhOk = false;
static void bhInit() {
  Wire.beginTransmission(0x23); Wire.write(0x01);     // power on
  bhOk = (Wire.endTransmission() == 0);
  if (!bhOk) return;
  Wire.beginTransmission(0x23); Wire.write(0x10);     // continuous high-resolution mode
  Wire.endTransmission();
}
static float bhRead() {
  if (!bhOk) return NAN;
  if (Wire.requestFrom((uint8_t)0x23, (uint8_t)2) != 2) return NAN;
  uint16_t raw = (uint16_t)Wire.read() << 8;
  raw |= Wire.read();
  return raw / 1.2f;
}
#endif

static void appendNum(String &s, const char *key, float v, int digits) {
  s += ",\""; s += key; s += "\":";
  if (isnan(v)) s += "null"; else s += String(v, digits);
}

static void sendSensors() {
  String j = "{\"type\":\"sensors\",\"t\":" + String(millis());
#if USE_MLX90614
  appendNum(j, "skin_temp_c", mlxRead(0x07), 1);
  appendNum(j, "ambient_ir_c", mlxRead(0x06), 1);
#endif
#if USE_BH1750
  appendNum(j, "light_lux", bhRead(), 0);
#endif
#if USE_UV
  appendNum(j, "uv_index", analogReadMilliVolts(PIN_UV_ADC) / 100.0f, 1);   // GUVA-S12SD: 0.1 V per UV index
#endif
#if USE_DHT
  static unsigned long lastDht = 0; static float t = NAN, h = NAN;
  if (millis() - lastDht > 2000) { lastDht = millis(); t = dht.readTemperature(); h = dht.readHumidity(); }
  appendNum(j, "air_temp_c", t, 1);
  appendNum(j, "humidity_pct", h, 0);
#endif
  j += ",\"led\":" + String(ledLevel) + "}";
  Serial.println(j);
}

static void sendHello() {
  Serial.printf("{\"type\":\"hello\",\"device\":\"skin-scanner\",\"fw\":\"%s\",\"camera\":%s}\n",
                FW_VERSION, cameraOk ? "true" : "false");
}

// ------------------------------------------------------------------ commands
static void handleCommand(String cmd) {
  cmd.trim();
  if (cmd == "PING") sendHello();
  else if (cmd == "CAPTURE") sendCapture();
  else if (cmd.startsWith("LED ")) setLed((uint8_t)constrain(cmd.substring(4).toInt(), 0, 255));
  else if (cmd.length()) Serial.println("ERR unknown command");
}

void setup() {
  Serial.begin(115200);
  Serial.setTxBufferSize(4096);
  ledcAttach(PIN_LED, 5000, 8);
  setLed(0);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setTimeOut(50);
#if USE_BH1750
  bhInit();
#endif
#if USE_DHT
  dht.begin();
#endif
#if USE_UV
  analogSetPinAttenuation(PIN_UV_ADC, ADC_11db);
#endif
  cameraOk = initCamera();
  delay(500);
  sendHello();
}

void loop() {
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\n') { handleCommand(cmdBuf); cmdBuf = ""; }
    else if (cmdBuf.length() < 64) cmdBuf += ch;
  }
  if (millis() - lastSensors >= SENSOR_PERIOD_MS) {
    lastSensors = millis();
    sendSensors();
  }
}

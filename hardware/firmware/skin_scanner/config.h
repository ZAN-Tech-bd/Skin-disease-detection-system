// Pin map and options for the Skin Scanner. Edit this file to match YOUR board / wiring.
#pragma once

// ---------- Camera pins ----------
// Default = Freenove ESP32-S3-WROOM CAM (also used by many "ESP32-S3-CAM" clones, OV2640/OV5640).
// If your board is different (GOOUUU, XIAO ESP32S3 Sense, ESP32-S3-EYE ...), replace these 16 numbers
// with the ones from your board's schematic / manufacturer example.
#define CAM_PIN_PWDN   -1
#define CAM_PIN_RESET  -1
#define CAM_PIN_XCLK   15
#define CAM_PIN_SIOD    4
#define CAM_PIN_SIOC    5
#define CAM_PIN_D7     16   // Y9
#define CAM_PIN_D6     17   // Y8
#define CAM_PIN_D5     18   // Y7
#define CAM_PIN_D4     12   // Y6
#define CAM_PIN_D3     10   // Y5
#define CAM_PIN_D2      8   // Y4
#define CAM_PIN_D1      9   // Y3
#define CAM_PIN_D0     11   // Y2
#define CAM_PIN_VSYNC   6
#define CAM_PIN_HREF    7
#define CAM_PIN_PCLK   13

// ---------- Health-monitor pins (camera DVP uses 4-13 and 15-18, these are all separate) ----------
#define PIN_I2C_SDA    41   // GY-906 (MLX90614, 0x5A) + MAX30102 (0x57) share this I2C bus
#define PIN_I2C_SCL    42
#define PIN_PULSE_ADC   1   // Pulse Sensor Amped signal (ADC1_CH0)
#define PIN_ECG_ADC     2   // AD8232 OUTPUT (ADC1_CH1)
#define PIN_ECG_LO_P   14   // AD8232 LO+  (lead-off detect)
#define PIN_ECG_LO_N   21   // AD8232 LO-  (lead-off detect)
#define PIN_TEMP_DO   39   // digital temperature module DO (output). Power the module from 3.3V.
#define PIN_BUZZER     47  // buzzer +, other leg to GND
#define PIN_BUTTON     38   // push button to GND (internal pull-up)

// ---------- Enable / disable sensors (a sensor that is disabled or missing just reports null) ----------
#define USE_MLX90614    1   // infrared skin temperature  (I2C 0x5A, SMBus -> 50 kHz bus)
#define USE_MAX30102    1   // finger heart rate          (I2C 0x57, library "SparkFun MAX3010x")
#define USE_PULSE       1   // Pulse Sensor Amped heart rate (analog, 500 Hz)
#define USE_ECG         1   // AD8232 ECG                 (analog + lead-off pins)
#define USE_KY028       1   // digital temperature module (GPIO3, DO)

// ---------- Digital temperature module (RBD-2084, LM393 + thermistor) ----------
// DO is HIGH/LOW only. Set the trip temperature with the blue potentiometer; DO = HIGH when warmer than it.
#define PIN_TEMP_AO        3      // module AO (analog out) -> degrees C. Do NOT use GPIO4: it is the camera data line.
#define TEMP_WARM_C        31.0f  // "warm / skin contact" above this temperature
#define TEMP_R_FIXED       10000.0f  // module's fixed resistor, ohms
#define TEMP_R0            10000.0f  // NTC resistance at 25 C, ohms
#define TEMP_BETA          3950.0f   // NTC beta constant
#define TEMP_NTC_ON_VCC    1         // 1: NTC between VCC and AO, 0: between AO and GND (flip if it cools when warmed)
#define TEMP_OFFSET_C      0.0f      // calibration against a reference thermometer
#define TEMP_ACTIVE_HIGH   true   // true: HIGH = "warm", false: LOW = "warm"
#define TEMP_SAMPLE_MS     200    // read interval
#define TEMP_STABLE_COUNT  3      // equal reads in a row before the state changes (debounce)

// ---------- Camera image ----------
#define IMAGE_FRAME_SIZE   FRAMESIZE_VGA   // 640x480. The model resizes to 224/288 px anyway.
#define IMAGE_JPEG_QUALITY 10              // 0-63, lower = better quality / bigger file

#define SENSOR_PERIOD_MS  1000

// ---------- Wi-Fi dashboard (works without a PC) ----------
// The board creates its own Wi-Fi network. Join it with a phone/laptop and open http://192.168.4.1
#define USE_WIFI          1
#define WIFI_AP_SSID      "SkinScanner"
#define WIFI_AP_PASSWORD  "12345678"      // at least 8 characters

// ---------- MAX30102 sensitivity (the sensor sits recessed in the case, so the finger is a few mm away) ----------
#define MAX_LED_CURRENT   0x5F     // 0x00-0xFF (0x1F = 6 mA, 0x5F = 19 mA, 0xFF = 51 mA). Raise it if the finger is farther away.
#define MAX_ADC_RANGE     8192     // 2048 / 4096 / 8192 / 16384. Lower = more sensitive but saturates when the finger touches.
#define MAX_FINGER_IR_MIN 12000    // IR level that counts as "finger present" (was 50000 for a touching finger)

// ---------- One-shot measurement ----------
#define MEASURE_MS        15000UL  // keep the finger still this long; the result is then locked until double-click / RESET

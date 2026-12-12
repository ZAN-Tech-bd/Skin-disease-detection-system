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

// ---------- Sensor pins (free GPIOs on the boards above; the camera uses 4-18) ----------
#define PIN_I2C_SDA    41   // MLX90614 + BH1750 share this I2C bus
#define PIN_I2C_SCL    42
#define PIN_UV_ADC      1   // GUVA-S12SD analog output (ADC1 pin)
#define PIN_DHT         2   // DHT22 / AM2302 data pin
#define PIN_LED        14   // white LED / LED ring for lighting the skin (via a transistor or resistor)

// ---------- Enable / disable sensors (a sensor that is disabled or missing just reports null) ----------
#define USE_MLX90614    1   // infrared skin temperature  (I2C 0x5A)
#define USE_BH1750      1   // ambient light in lux       (I2C 0x23)
#define USE_UV          1   // UV index                   (analog)
#define USE_DHT         1   // room temperature + humidity (needs library "DHT sensor library" by Adafruit)

// ---------- Camera image ----------
#define IMAGE_FRAME_SIZE   FRAMESIZE_VGA   // 640x480. The model resizes to 224/288 px anyway.
#define IMAGE_JPEG_QUALITY 10              // 0-63, lower = better quality / bigger file

#define SENSOR_PERIOD_MS  1000

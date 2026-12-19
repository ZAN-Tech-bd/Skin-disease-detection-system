/*
 * Digital Temperature Module (KY-028 type) - temperature in °C using AO
 * Board : ESP32-S3 CAM
 * Wiring: VCC -> 3.3V | GND -> GND | AO -> GPIO 4 | DO -> GPIO 3 (optional)
 *
 * AO is the thermistor voltage divider. We read it, work out the thermistor
 * resistance and convert with the Beta equation. This module's thermistor is
 * cheap (+-2..5 C), so calibrate with CAL_OFFSET_C against a real thermometer.
 *
 * Serial Monitor 115200. Values:  mV = AO voltage, R = thermistor ohms.
 */

#define AO_PIN        4
#define DO_PIN        3

// ---- thermistor model (typical KY-028: 10k NTC, B=3950, 10k series resistor)
#define R_SERIES      10000.0f
#define R_NOMINAL     10000.0f   // thermistor resistance at 25 C
#define T_NOMINAL_C   25.0f
#define BETA          3950.0f
#define VCC_MV        3300.0f

// Which side is the thermistor on?
//  true : thermistor between AO and GND  (AO voltage FALLS when it gets hotter)
//  false: thermistor between VCC and AO  (AO voltage RISES when it gets hotter)
// If temperature goes DOWN when you warm the sensor, flip this.
#define THERMISTOR_TO_GND  true

#define CAL_OFFSET_C  0.0f       // add/subtract to match a real thermometer

float readAverageMv() {
  uint32_t sum = 0;
  const int N = 32;
  for (int i = 0; i < N; i++) { sum += analogReadMilliVolts(AO_PIN); delay(2); }
  return sum / (float)N;
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  pinMode(DO_PIN, INPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(AO_PIN, ADC_11db);   // 0..~3.1 V range
  Serial.println("\n=== KY-028 temperature (AO) test ===");
  Serial.println("Warm the thermistor with your finger: temperature should go UP.");
}

void loop() {
  float mv = readAverageMv();

  if (mv < 50 || mv > VCC_MV - 50) {
    Serial.printf("AO=%.0f mV  -> out of range, check AO wiring (GPIO %d) / power\n", mv, AO_PIN);
    delay(1000);
    return;
  }

  // divider -> thermistor resistance
  float r;
  if (THERMISTOR_TO_GND) r = R_SERIES * mv / (VCC_MV - mv);
  else                   r = R_SERIES * (VCC_MV - mv) / mv;

  // Beta equation
  float tK = 1.0f / (1.0f / (T_NOMINAL_C + 273.15f) + logf(r / R_NOMINAL) / BETA);
  float tC = tK - 273.15f + CAL_OFFSET_C;

  Serial.printf("AO=%4.0f mV  R=%6.0f ohm  Temp=%5.1f C   DO=%d\n",
                mv, r, tC, digitalRead(DO_PIN));
  delay(500);
}

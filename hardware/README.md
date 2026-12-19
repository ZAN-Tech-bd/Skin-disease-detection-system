# Skin Scanner – handheld device

An **ESP32-S3-CAM** board with body sensors in a 3D-printed case. It measures **heart rate, oxygen (SpO2) and ECG**, shows a **live camera view**, and takes a photo of a skin area for the AI model.

It can be used in two ways:

| Mode | PC needed? | What you get |
| --- | --- | --- |
| **Wi-Fi dashboard** | No | The board makes its own Wi-Fi network **SkinScanner** (password `12345678`, change it in `config.h`). Join it with a phone or laptop and open **http://192.168.4.1**: live camera, heart rate, SpO2, ECG. |
| **USB + Skin Check app** | Yes | Everything above plus the **AI skin analysis**. Plug in the USB cable, run the app (`run_app.bat`), tab *Live scanner*, press *Connect*. |

The AI model runs on the PC, so skin analysis always needs the USB connection to the PC.

```
hardware/
├── 3d_design/skin_scanner_case.stl      case (check fit against your board before printing)
├── firmware/skin_scanner/
│   ├── skin_scanner.ino                 firmware (camera, sensors, measurement, USB + Wi-Fi)
│   ├── config.h                         pin map + options  <- edit this for your board
│   └── dashboard.h                      the Wi-Fi web page served by the board
└── README.md
```

## Parts

| Part | Used for | Connection |
| --- | --- | --- |
| ESP32-S3-CAM board with OV2640 and PSRAM | camera + brain + USB/Wi-Fi | USB-C cable (CH343 USB-serial port) |
| Temperature module (RBD-2084, LM393 + NTC thermistor) | **body temperature in degrees C** (skin contact), reported as `temp_c` | **AO to GPIO3**, VCC to **3.3V**, GND. Leave DO unconnected. Do not use GPIO4 (camera line). Calibrate with `TEMP_OFFSET_C` in `config.h`; flip `TEMP_NTC_ON_VCC` if the value falls when warmed |
| GY-906 (MLX90614, HW-691) | contact-free **skin temperature** (optional, see troubleshooting) | I2C SDA GPIO41, SCL GPIO42, VCC 5V |
| MAX30102 | **heart rate + SpO2** (finger) | I2C SDA GPIO41, SCL GPIO42, VIN 3V3 |
| Pulse Sensor Amped | heart rate backup (analog) | Signal GPIO1, VCC 3V3 |
| AD8232 ECG module + 3 electrodes | **ECG** | OUTPUT GPIO2, LO+ GPIO14, LO- GPIO21, 3.3V |
| Buzzer | beeps (done / reset / focus) | + GPIO47, - GND |
| Push button | photo and new-person control | GPIO38 to GND (internal pull-up) |

Full wiring: see the **circuit diagram** in the main [README](../README.md#12-circuit-diagram) (`image/circuit-diagram.png`).

Every sensor is optional: set `USE_xxx` to `0` in `config.h`, or leave it unplugged, and the app shows a dash for that value.

## How the device works

1. **Ready** – waiting for a fingertip on the MAX30102 window.
2. **Measuring** – about 15 s (`MEASURE_MS`) of steady signal; progress is shown on screen. Lifting the finger for more than 3 s starts over.
3. **Done** – heart rate and SpO2 (median of the readings) and a 5-second ECG snapshot are **locked** and do not change; 3 beeps.
4. **New person** – **double-click** the button (or press *New measurement* on screen): one beep, everything is cleared.
5. **Photo** – **hold the button 3 s** (beep = focused), **release** to take the photo; the PC app sends it to the model.

The sensor sits a few millimetres inside the case, so the firmware drives the MAX30102 LED harder and uses a low finger threshold (`MAX_LED_CURRENT`, `MAX_FINGER_IR_MIN` in `config.h`). If the signal number shown in the app stays low, raise the current; if the heart rate is erratic or the signal is very high, lower it. SpO2 is an uncalibrated estimate, not a medical value.

## Flash the firmware

### Arduino IDE
1. Install **Arduino IDE 2**, then in *Boards Manager* install **esp32 by Espressif Systems, version 3.x**.
2. *Library Manager* -> install **SparkFun MAX3010x Pulse and Proximity Sensor Library**.
3. Open `firmware/skin_scanner/skin_scanner.ino`. Select *Tools* ->
   - Board: **ESP32S3 Dev Module**
   - **USB CDC On Boot: Disabled** when you use the CH343/UART port (Enabled only for the native USB port)
   - PSRAM: **OPI PSRAM** (QSPI PSRAM on some boards)
4. Plug in the board, pick its COM port, press **Upload**.
5. Close the Serial Monitor afterwards: only one program can use the port, and the app needs it.

### arduino-cli
```powershell
arduino-cli lib install "SparkFun MAX3010x Pulse and Proximity Sensor Library"
arduino-cli compile --fqbn esp32:esp32:esp32s3:PSRAM=opi,CDCOnBoot=default hardware/firmware/skin_scanner -u -p COM10
```

If the serial output shows `"camera":false`, your board's camera pins differ from the defaults: replace the `CAM_PIN_*` numbers in `config.h` with those from your board's schematic.

## USB protocol (115200 baud setting is ignored; the app uses 921600)

Text lines ending in `\n` over the serial port.

| Direction | Message | Meaning |
| --- | --- | --- |
| device -> PC | `{"type":"hello","device":"skin-scanner","fw":"2.0","camera":true,"max30102":true}` | after boot and on `PING` |
| device -> PC | `{"type":"sensors","state":"ready","progress":40,"max_bpm":72,"spo2":97,"res_bpm":..,"res_spo2":..,"pulse_bpm":..,"ecg_leads_off":false,"button":false,...}` | every second (`state` is `ready`, `measuring` or `done`); unavailable values are `null` |
| device -> PC | `{"type":"ecg","s":[...50 samples...]}` | live ECG, 250 Hz |
| device -> PC | `{"type":"result","bpm":72,"spo2":97,"ecg":[...]}` | the locked measurement, sent once when done |
| device -> PC | `{"type":"reset"}` | measurement cleared (double-click or `RESET`) |
| device -> PC | `{"type":"button","state":"focus"}` | button events: `down`, `focus`, `shot` (held 3 s then released), `cancel` |
| device -> PC | `IMG <n>\n` + `n` raw JPEG bytes + `\n` | photo (answer to `CAPTURE` / `FRAME`) |
| device -> PC | `ERR <text>` | a command failed |
| PC -> device | `PING`, `RESET`, `CAPTURE` (640x480 photo), `FRAME` (small live preview), `BUZZ <ms>` | commands |

The PC side is `app/device.py` (`DeviceLink`); lines that are not JSON (boot messages) are ignored.

## Wi-Fi endpoints

`/` dashboard, `/api/sensors`, `/api/ecg`, `/api/result`, `/api/reset`, `/frame.jpg`.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| No port in the app | Use a **data** USB cable (not charge-only); click *Rescan*. The CH343 port is listed first. |
| "Could not open COMx" / upload fails "port busy" | Close the Arduino Serial Monitor, and disconnect the app (or stop it) - only one program can use the port |
| Skin temperature shows a dash | The GY-906 does not answer at I2C address 0x5A. Check SDA/SCL (HW-691 prints SCL before SDA), VCC and GND, solder joints, or try another module |
| "Heart sensor not found" | MAX30102 not detected: reseat SDA (GPIO41) and SCL (GPIO42). The board retries every 3 s, so it recovers once the wire makes contact |
| Heart rate never appears | Cover the sensor window with a fingertip, hold still. Check the *signal* number in the app; raise `MAX_LED_CURRENT` if it stays below `MAX_FINGER_IR_MIN` |
| ECG empty | Attach all three electrodes; the app says "electrodes off" while a lead is loose |
| Camera `false` / photo fails | Wrong camera pins in `config.h`, PSRAM setting wrong, or camera ribbon not seated |
| Cannot join the Wi-Fi network | Name `SkinScanner`, password `12345678`. Forget the network on the phone if you changed the password, then rejoin |

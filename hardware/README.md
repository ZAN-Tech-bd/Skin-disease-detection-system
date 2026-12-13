# Skin Scanner – handheld device

An **ESP32-S3 CAM** board with skin / environment sensors in a 3D-printed case. It connects to the PC with **one USB cable**. The web app (`app/app.py`, tab **USB scanner**) shows the live sensor values, asks the device for a photo and runs the skin-disease model on it.

> The device is under construction. The firmware and PC software are complete; the pin map in `config.h` must match your exact board and wiring (see step 3).

```
hardware/
├── 3d_design/skin_scanner_case.stl      case, 122.6 x 69.9 x 30 mm (check fit against your board before printing)
├── firmware/skin_scanner/
│   ├── skin_scanner.ino                 firmware (camera, sensors, USB protocol)
│   └── config.h                         pin map + options  <- edit this for your board
└── README.md
```

## Parts

| Part | Used for | Connection |
| --- | --- | --- |
| ESP32-S3 CAM board with OV2640 / OV5640 and PSRAM (default pin map: Freenove ESP32-S3-WROOM CAM) | camera + brain + USB | USB-C cable to the PC |
| MLX90614 (GY-906) | contact-free **skin temperature** | I2C: SDA GPIO41, SCL GPIO42, 3.3 V |
| BH1750 (GY-302) | ambient **light** (lux), tells you whether the photo lighting is good | same I2C bus |
| GUVA-S12SD | **UV index** | OUT -> GPIO1, 3.3 V |
| DHT22 / AM2302 | room **temperature and humidity** | DATA -> GPIO2, 3.3 V (10 k pull-up to 3.3 V if the module has none) |
| White LED / LED ring + resistor or transistor | lights the skin while shooting | GPIO14 |

Every sensor is optional: set `USE_xxx` to `0` in `config.h`, or leave it unplugged, and the app shows a dash for that value. Add other sensors by adding a field to `sendSensors()` in the firmware and one line to `SENSOR_FIELDS` in `app/app.py`.

## 1. Print the case

Print `3d_design/skin_scanner_case.stl` (PLA/PETG, 0.2 mm layers). Check the board, sensor and LED cut-outs against your parts before printing and scale/modify the model if needed.

## 2. Flash the firmware (Arduino IDE)

1. Install **Arduino IDE 2**, then in *Boards Manager* install **esp32 by Espressif Systems, version 3.x**.
2. If you keep `USE_DHT 1`: *Library Manager* -> install **DHT sensor library** (Adafruit) and **Adafruit Unified Sensor**.
3. Open `firmware/skin_scanner/skin_scanner.ino`. Select *Tools* ->
   - Board: **ESP32S3 Dev Module**
   - **USB CDC On Boot: Enabled** (required)
   - PSRAM: **OPI PSRAM** (QSPI PSRAM on some boards)
   - Flash size / mode: as printed on your board (e.g. 8 MB or 16 MB, QIO)
4. Plug in the board (use its USB/COM port; hold BOOT while plugging in if the port does not appear), press **Upload**.
5. Close the Serial Monitor afterwards: only one program can use the port, and the web app needs it.

## 3. Check the pin map

If the serial output shows `"camera":false` (the app also warns you), your board's camera pins differ from the default. Replace the 16 `CAM_PIN_*` numbers in `config.h` with those from your board's schematic or manufacturer example. The sensor pins (`PIN_*`) can be changed freely as long as they are free on your board.

## 4. Use it with the app

```powershell
run_app.bat          # Linux/macOS: bash run_app.sh
```

Open the **USB scanner** tab -> choose the port (Espressif devices are listed first) -> **Connect** -> live sensor values appear -> **Take photo and analyse**. Hold the device 5-15 cm from the skin area, in focus and well lit.

## USB protocol

Text lines ending in `\n` over the USB serial port (115200 baud, ignored by the S3's native USB).

| Direction | Message | Meaning |
| --- | --- | --- |
| device -> PC | `{"type":"hello","device":"skin-scanner","fw":"1.0","camera":true}` | after boot and on `PING` |
| device -> PC | `{"type":"sensors","t":12345,"skin_temp_c":33.4,"ambient_ir_c":24.1,"light_lux":210,"uv_index":0.3,"air_temp_c":25.0,"humidity_pct":55,"led":0}` | every second; unavailable sensors are `null` |
| PC -> device | `CAPTURE` | take a photo (LED turns on automatically) |
| device -> PC | `IMG <n>\n` + `n` raw JPEG bytes + `\n` | the photo (640x480) |
| device -> PC | `ERR <text>` | a command failed |
| PC -> device | `LED <0-255>` | LED brightness |
| PC -> device | `PING` | request a `hello` |

The PC side is `app/device.py` (`DeviceLink`); lines that are not JSON (boot messages) are ignored.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| No port in the app | Use a **data** USB cable (not charge-only); plug into the board's native USB port; click *Rescan* |
| "Could not open COMx" | Close Arduino Serial Monitor or any other program using the port |
| Port appears but no sensor values | *USB CDC On Boot* is not enabled - re-flash with it enabled |
| Camera `false` / photo fails | Wrong camera pins in `config.h`, PSRAM setting wrong, or camera ribbon not seated |
| Skin temperature shows a dash | Check I2C wiring (SDA/SCL swapped?) and 3.3 V; MLX90614 needs address 0x5A |
| UV reading is always ~0 | Normal indoors; test next to a window or a UV torch |


## Two ways to use the scanner (v2 firmware)

| Mode | Needs PC? | What you get |
| --- | --- | --- |
| **Wi-Fi dashboard** | No | The board makes its own Wi-Fi network **SkinScanner** (password `12345678`, change it in `config.h`). Join it with a phone or laptop and open **http://192.168.4.1**: live camera, heart rate, SpO2 and ECG. |
| **USB + Skin Check app** | Yes | Everything above plus the AI skin analysis. Plug in the USB cable, open the app (`run_app.bat`), tab *Live scanner*, press *Connect*. Hold the device button 3 s (beep), release: the photo is analysed. |

The AI model runs on the PC, so skin analysis always needs the USB connection to the PC.

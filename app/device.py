"""USB link to the Skin Scanner (ESP32-S3 CAM). Protocol is documented in hardware/README.md.

Device -> PC (text lines, '\n' terminated):
    {"type":"sensors", ...}      sensor reading, sent about once per second
    {"type":"hello", ...}        sent after reset / on PING
    IMG <n>                      followed by exactly <n> bytes of JPEG, then '\n'
    ERR <message>
PC -> device:  PING | CAPTURE | LED 0|1 | LED <0-255>
"""
import collections
import json
import threading
import time

import serial
import serial.tools.list_ports

BAUD = 921600          # ignored by the ESP32-S3 native USB port, needed for USB-UART boards
MAX_IMAGE = 2_000_000  # sanity limit for one JPEG


def list_ports():
    """[(device, description)] for every serial port, ESP32 and USB-serial boards first."""
    ports = list(serial.tools.list_ports.comports())
    def rank(p):                                             # 0x303A = Espressif USB vendor id
        usb = p.vid == 0x303A or "USB" in (p.description or "").upper()   # also USB-UART bridges (CH340/CH343/CP210x)
        return (0 if p.vid == 0x303A else 1 if usb else 2, p.device)
    ports.sort(key=rank)
    return [(p.device, p.description) for p in ports]


class DeviceLink:
    def __init__(self, opener=None):
        self._open = opener or (lambda port: serial.Serial(port, BAUD, timeout=0.2))
        self._ser = None
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._image_event = threading.Event()
        self.port = None
        self.sensors = {}
        self.sensors_time = 0.0
        self.hello = {}
        self.error = None
        self._image = None
        self.last_seen = 0.0
        self.ecg = collections.deque(maxlen=1500)   # last ~6 s at 250 Hz
        self.button = "up"                           # up | down | focus
        self.result = None                          # fixed measurement {"bpm","spo2","ecg"} until cleared
        self.reset_pending = False                  # device was reset (double-click) -> clear the screen
        self.shot_pending = False                   # button held 3 s then released

    # ---- connection -------------------------------------------------
    @property
    def connected(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def connect(self, port):
        self.disconnect()
        self.error = None
        self._ser = self._open(port)
        self.port = port
        self._stop.clear()
        self._thread = threading.Thread(target=self._reader, daemon=True, name="device-reader")
        self._thread.start()
        self.send("PING")

    def disconnect(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._thread = None
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:
                pass
        self._ser = None
        self.sensors, self.hello = {}, {}

    def send(self, line):
        with self._lock:
            if self._ser is None:
                raise ConnectionError("device not connected")
            self._ser.write((line.strip() + "\n").encode())
            self._ser.flush()

    # ---- commands ---------------------------------------------------
    def reset(self):
        """Clear the fixed measurement on the device (same as a double-click)."""
        self.send("RESET")

    def set_led(self, level):
        self.send(f"LED {int(level)}")

    def capture(self, timeout=8.0, cmd="CAPTURE"):
        """Ask for a photo (CAPTURE = full size, FRAME = small live preview); returns JPEG bytes."""
        self._image = None
        self.error = None
        self._image_event.clear()
        self.send(cmd)
        if not self._image_event.wait(timeout):
            raise TimeoutError("no image received from the device")
        if self._image is None:
            raise RuntimeError(self.error or "the device could not take a photo")
        return self._image

    # ---- reader thread ----------------------------------------------
    def _read_exact(self, n):
        buf = b""
        deadline = time.time() + 10
        while len(buf) < n and not self._stop.is_set() and time.time() < deadline:
            chunk = self._ser.read(n - len(buf))
            buf += chunk
        return buf

    def _reader(self):
        try:
            while not self._stop.is_set():
                raw = self._ser.readline()
                if not raw.endswith(b"\n"):
                    continue                      # timeout / partial line
                line = raw.decode("utf-8", "ignore").strip()
                if not line:
                    continue
                self.last_seen = time.time()
                if line.startswith("IMG "):
                    self._handle_image(line)
                elif line.startswith("ERR "):
                    self.error = line[4:]
                    self._image = None
                    self._image_event.set()
                elif line.startswith("{"):
                    try:
                        msg = json.loads(line)
                    except ValueError:
                        continue                  # boot log noise
                    if msg.get("type") == "sensors":
                        self.sensors, self.sensors_time = msg, time.time()
                    elif msg.get("type") == "hello":
                        self.hello = msg
                    elif msg.get("type") == "ecg":
                        self.ecg.extend(msg.get("s", []))
                    elif msg.get("type") == "result":
                        self.result = msg
                    elif msg.get("type") == "reset":
                        self.result = None
                        self.reset_pending = True
                    elif msg.get("type") == "button":
                        st = msg.get("state")
                        if st in ("down", "focus"):
                            self.button = st
                        else:
                            self.button = "up"
                        if st == "shot":
                            self.shot_pending = True
        except Exception as e:                    # cable unplugged etc.
            self.error = f"connection lost: {e}"
        finally:
            self._stop.set()
            self._image_event.set()

    def _handle_image(self, line):
        try:
            n = int(line[4:])
        except ValueError:
            return
        if not 0 < n <= MAX_IMAGE:
            self.error = "bad image size from device"
            self._image = None
            self._image_event.set()
            return
        data = self._read_exact(n)
        if len(data) == n and data[:2] == b"\xff\xd8":
            self._image = data
        else:
            self.error = "image transfer incomplete"
            self._image = None
        self._image_event.set()

"""Serial transport client (Linux/macOS/Windows) and PIC16F877A Rev 2.0 simulator."""

from __future__ import annotations

import errno
import os
import queue
import sys
import threading
from typing import Iterable, List, Optional, Tuple

try:
    import grp
except ImportError:
    grp = None  # type: ignore[assignment]

try:
    import serial
    import serial.tools.list_ports
    SERIAL_AVAILABLE = True
except ImportError:
    serial = None
    SERIAL_AVAILABLE = False

try:
    from .protocol import (
        CMD_CLEAR_FAULT,
        CMD_SET_CURRENT,
        CMD_SET_CUTOFF,
        CMD_SET_LOAD_STATE,
        CMD_SET_PWM_MODE,
        CMD_TELEMETRY,
        DAC_MAX_CODE,
        FLAG_FAULT_ESTOP,
        FLAG_FAULT_OVERTEMP,
        FLAG_FAULT_UVLO,
        FLAG_LOAD_ON,
        FLAG_PWM_MANUAL,
        SHUNT_OHM,
        FrameParser,
        RawFrame,
        adc_to_voltage,
        dac_to_gate_volts,
        encode_frame,
        voltage_to_adc,
    )
except ImportError:
    from protocol import (
        CMD_CLEAR_FAULT,
        CMD_SET_CURRENT,
        CMD_SET_CUTOFF,
        CMD_SET_LOAD_STATE,
        CMD_SET_PWM_MODE,
        CMD_TELEMETRY,
        DAC_MAX_CODE,
        FLAG_FAULT_ESTOP,
        FLAG_FAULT_OVERTEMP,
        FLAG_FAULT_UVLO,
        FLAG_LOAD_ON,
        FLAG_PWM_MANUAL,
        SHUNT_OHM,
        FrameParser,
        RawFrame,
        adc_to_voltage,
        dac_to_gate_volts,
        encode_frame,
        voltage_to_adc,
    )


def _port_priority(device: str, vid: Optional[int], description: str) -> Tuple[int, str]:
    """Sort USB-UART adapters (CH340 /dev/ttyUSB*, /dev/ttyACM*) ahead of legacy ports."""
    dev_l = device.lower()
    desc_l = (description or "").lower()
    if vid == 0x1A86 or "ch340" in desc_l or "ch341" in desc_l:
        return (0, device)
    if dev_l.startswith(("/dev/ttyusb", "/dev/ttyacm", "/dev/cu.usb", "/dev/cu.wch")):
        return (1, device)
    if vid is not None:
        return (2, device)
    return (3, device)


def sort_and_filter_ports(ports: Iterable[object], platform: str = sys.platform) -> List[Tuple[str, str]]:
    """Filter out Linux dummy /dev/ttyS* stubs (hwid == 'n/a') and rank USB-UART adapters first."""
    items: List[Tuple[Tuple[int, str], str, str]] = []
    is_linux = platform.startswith("linux")
    for p in ports:
        device = str(getattr(p, "device", ""))
        desc = str(getattr(p, "description", "") or "")
        hwid = str(getattr(p, "hwid", "") or "")
        vid = getattr(p, "vid", None)
        if not device:
            continue
        if is_linux and device.startswith("/dev/ttyS") and hwid.lower() == "n/a":
            continue
        items.append((_port_priority(device, vid, desc), device, desc))
    items.sort(key=lambda row: row[0])
    return [(dev, desc) for _, dev, desc in items]


def list_serial_ports_detailed() -> List[Tuple[str, str]]:
    if not SERIAL_AVAILABLE:
        return []
    return sort_and_filter_ports(serial.tools.list_ports.comports())


def list_serial_ports() -> List[str]:
    return [dev for dev, _ in list_serial_ports_detailed()]


def format_port_choice(device: str, description: str) -> str:
    if description and description.lower() not in ("n/a", device.lower()):
        return f"{device} ({description})"
    return device


def extract_port_device(choice: str) -> str:
    """Extract raw device path from a formatted dropdown entry like '/dev/ttyUSB0 (USB Serial)'."""
    text = choice.strip()
    if " (" in text and text.endswith(")"):
        return text.split(" (", 1)[0].strip()
    return text


def _linux_permission_hint(port: str) -> str:
    group_name = "uucp (Arch) / dialout (Ubuntu/Fedora)"
    if grp is not None and os.path.exists(port):
        try:
            group_name = grp.getgrgid(os.stat(port).st_gid).gr_name
        except Exception:
            pass
    return (
        f"Permission denied opening {port}.\n"
        f"Linux serial port access requires membership in group '{group_name}'.\n"
        f"Run: sudo usermod -aG {group_name} $USER  (then log out and back in)."
    )


class SerialClient:
    """Threaded PySerial transport that parses incoming binary frames."""

    def __init__(self) -> None:
        self._ser: Optional[serial.Serial] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._parser = FrameParser()
        self.rx_queue: "queue.Queue[RawFrame]" = queue.Queue()
        self.error_queue: "queue.Queue[str]" = queue.Queue()

    @property
    def is_connected(self) -> bool:
        return bool(self._ser and self._ser.is_open)

    def connect(self, port: str, baudrate: int = 9600, timeout: float = 0.1) -> None:
        if not SERIAL_AVAILABLE:
            raise RuntimeError("pyserial is not installed. Run: pip install -r software/requirements.txt")
        self.disconnect()
        self._parser.reset()
        device = extract_port_device(port)
        try:
            self._ser = serial.Serial(
                port=device,
                baudrate=baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=timeout,
            )
            self._ser.reset_input_buffer()
            self._ser.reset_output_buffer()
        except PermissionError as exc:
            if sys.platform.startswith("linux"):
                raise PermissionError(_linux_permission_hint(device)) from exc
            raise
        except serial.SerialException as exc:
            if sys.platform.startswith("linux") and (
                getattr(exc, "errno", None) == errno.EACCES or "Permission denied" in str(exc)
            ):
                raise PermissionError(_linux_permission_hint(device)) from exc
            raise
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()

    def disconnect(self) -> None:
        self._stop_event.set()
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:
                pass
            self._ser = None

    def send(self, frame: bytes) -> None:
        if not self.is_connected or self._ser is None:
            raise RuntimeError("Serial port is not connected.")
        self._ser.write(frame)

    def _reader_loop(self) -> None:
        while not self._stop_event.is_set() and self._ser is not None and self._ser.is_open:
            try:
                waiting = self._ser.in_waiting
                chunk = self._ser.read(waiting if waiting > 0 else 1)
                if chunk:
                    for frame in self._parser.feed(chunk):
                        self.rx_queue.put(frame)
            except Exception as exc:
                self.error_queue.put(str(exc))
                break


class SimulatedPICDevice:
    """Software simulator mirroring main.asm (Rev 2.0) direct DAC MOSFET drive and 100 ms ticks."""

    def __init__(self, initial_voltage_v: float = 5.10, ambient_temp_c: float = 24.0) -> None:
        self.voltage_v = initial_voltage_v
        self.ambient_temp_c = ambient_temp_c
        self.temp_c = ambient_temp_c
        self.dac_target = 0
        self.dac_active = 0
        self.cutoff_adc = voltage_to_adc(3.00)
        self.pwm_manual = False
        self.pwm_manual_duty = 0
        self.pwm_duty = 0
        self.flags = 0
        self._parser = FrameParser()

    def feed_bytes(self, data: bytes) -> None:
        for frame in self._parser.feed(data):
            self._handle_frame(frame)

    def trigger_estop(self) -> None:
        self.flags &= ~FLAG_LOAD_ON
        self.flags |= FLAG_FAULT_ESTOP
        self.dac_active = 0

    def _handle_frame(self, frame: RawFrame) -> None:
        if frame.cmd == CMD_SET_CURRENT and len(frame.payload) == 1:
            self.dac_target = min(DAC_MAX_CODE, frame.payload[0])
        elif frame.cmd == CMD_SET_CUTOFF and len(frame.payload) == 2:
            self.cutoff_adc = ((frame.payload[0] & 0x03) << 8) | frame.payload[1]
        elif frame.cmd == CMD_SET_LOAD_STATE and len(frame.payload) == 1:
            if frame.payload[0] == 0:
                self.flags &= ~FLAG_LOAD_ON
            elif not (self.flags & (FLAG_FAULT_ESTOP | FLAG_FAULT_UVLO | FLAG_FAULT_OVERTEMP)):
                self.flags |= FLAG_LOAD_ON
                if self.voltage_v <= adc_to_voltage(self.cutoff_adc) + 0.05:
                    self.voltage_v = 5.10
                    self.temp_c = self.ambient_temp_c
        elif frame.cmd == CMD_SET_PWM_MODE and len(frame.payload) == 2:
            self.pwm_manual = frame.payload[0] != 0
            if self.pwm_manual:
                self.flags |= FLAG_PWM_MANUAL
                self.pwm_manual_duty = frame.payload[1]
            else:
                self.flags &= ~FLAG_PWM_MANUAL
        elif frame.cmd == CMD_CLEAR_FAULT and len(frame.payload) == 0:
            self.flags &= ~(FLAG_FAULT_ESTOP | FLAG_FAULT_UVLO | FLAG_FAULT_OVERTEMP | FLAG_LOAD_ON)

    def step_100ms(self) -> bytes:
        load_on = bool(self.flags & FLAG_LOAD_ON)
        if load_on:
            self.dac_active = self.dac_target
            v_gate = dac_to_gate_volts(self.dac_active)
            # High-side R5=1 ohm on Drain, Source=GND -> full Vgs=V_gate on IRF540N (Vgs_th ~ 3.0 V)
            max_i = self.voltage_v / SHUNT_OHM
            i_amp = max(0.0, min(max_i, (v_gate - 3.0) * 1.2)) if self.voltage_v > 0.2 else 0.0
            self.voltage_v = max(0.0, self.voltage_v - 0.012 * max(0.15, i_amp))
            v_drain = max(0.0, self.voltage_v - i_amp * SHUNT_OHM)
            power_w = self.voltage_v * i_amp
            self.temp_c = min(90.0, self.temp_c + 0.14 * power_w)
        else:
            self.dac_active = 0
            i_amp = 0.0
            v_drain = 0.0
            self.temp_c = max(self.ambient_temp_c, self.temp_c - 0.12)

        raw_vin = voltage_to_adc(self.voltage_v)
        raw_ish = voltage_to_adc(v_drain)
        raw_tmp = max(0, min(1023, int(round((self.temp_c * 0.020) * 1023.0 / 5.0))))

        # Safety checks matching main.asm Evaluate_Safety
        if raw_tmp >= 246:
            self.flags &= ~FLAG_LOAD_ON
            self.flags |= FLAG_FAULT_OVERTEMP
            self.dac_active = 0
        elif (self.flags & FLAG_LOAD_ON) and raw_vin < self.cutoff_adc:
            self.flags &= ~FLAG_LOAD_ON
            self.flags |= FLAG_FAULT_UVLO
            self.dac_active = 0

        # PWM logic matching main.asm Update_PWM
        if self.flags & FLAG_FAULT_OVERTEMP:
            self.pwm_duty = 255
        elif self.pwm_manual:
            self.pwm_duty = self.pwm_manual_duty
        else:
            if raw_tmp >= 225:
                self.pwm_duty = 255
            elif raw_tmp < 123:
                self.pwm_duty = 0
            else:
                self.pwm_duty = min(255, (raw_tmp - 123) * 2 + 51)

        payload = bytes([
            (raw_vin >> 8) & 0x03,
            raw_vin & 0xFF,
            (raw_ish >> 8) & 0x03,
            raw_ish & 0xFF,
            (raw_tmp >> 8) & 0x03,
            raw_tmp & 0xFF,
            self.pwm_duty & 0xFF,
            self.flags & 0x1F,
        ])
        return encode_frame(CMD_TELEMETRY, payload)

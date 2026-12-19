"""Serial transport client and hardware-free PIC16F877A Rev 1.6 simulator."""

from __future__ import annotations

import queue
import threading
from typing import List, Optional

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
        FrameParser,
        RawFrame,
        adc_to_voltage,
        dac_to_current_ma,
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
        FrameParser,
        RawFrame,
        adc_to_voltage,
        dac_to_current_ma,
        encode_frame,
        voltage_to_adc,
    )


def list_serial_ports() -> List[str]:
    if not SERIAL_AVAILABLE:
        return []
    return [p.device for p in serial.tools.list_ports.comports()]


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
            raise RuntimeError("pyserial is not installed. Run: pip install -r requirements.txt")
        self.disconnect()
        self._parser.reset()
        self._ser = serial.Serial(port=port, baudrate=baudrate, timeout=timeout)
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
    """Software simulator mirroring main.asm (Rev 1.6) state machine and 100 ms ticks."""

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
            i_amp = dac_to_current_ma(self.dac_active) / 1000.0
            self.voltage_v = max(0.0, self.voltage_v - 0.012 * max(0.15, i_amp))
            power_w = self.voltage_v * i_amp
            self.temp_c = min(90.0, self.temp_c + 0.14 * power_w)
        else:
            self.dac_active = 0
            i_amp = 0.0
            self.temp_c = max(self.ambient_temp_c, self.temp_c - 0.12)

        raw_vin = voltage_to_adc(self.voltage_v)
        raw_ish = max(0, min(1023, int(round(i_amp * 1023.0 / 5.0))))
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

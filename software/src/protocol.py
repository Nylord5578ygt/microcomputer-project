"""Binary serial protocol and Rev 1.6 hardware scaling for PIC16F877A DC Load.

Frame format (docs/protocol.md):
    [0xAA] [CMD: 1B] [LEN: 1B] [PAYLOAD: 0..8B] [CHK: XOR(CMD..PAYLOAD)] [0x55]
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

FRAME_START = 0xAA
FRAME_END = 0x55
MAX_PAYLOAD_LEN = 8

CMD_SET_CURRENT = 0x01
CMD_SET_CUTOFF = 0x02
CMD_SET_LOAD_STATE = 0x03
CMD_SET_PWM_MODE = 0x04
CMD_CLEAR_FAULT = 0x05
CMD_TELEMETRY = 0x81

FLAG_LOAD_ON = 0x01
FLAG_FAULT_ESTOP = 0x02
FLAG_FAULT_UVLO = 0x04
FLAG_FAULT_OVERTEMP = 0x08
FLAG_PWM_MANUAL = 0x10

# Hardware Rev 1.6 constants (docs/pinout.md)
VREF_VOLTS = 5.0
ADC_MAX = 1023.0
VIN_DIVIDER_RATIO = (4.7 + 2.2) / 2.2  # R9=4.7k, R10=2.2k -> 3.13636
SHUNT_OHM = 1.0                        # R5=1.00 ohm -> 1 V/A
TEMP_VOLTS_PER_C = 0.020               # LM35DZ (10 mV/C) * U2B (gain 2)
DAC_AMPS_PER_STEP = 5.0 / 256.0 * 0.5  # PCF8591 8-bit + R7=10k/R8=10k (0.009765625 A/step)
DAC_MAX_CODE = 102                     # 1.00 A limit (V_AOUT <= 2.00 V)


@dataclass(frozen=True)
class RawFrame:
    cmd: int
    payload: bytes


@dataclass(frozen=True)
class TelemetrySample:
    timestamp: float
    raw_vin: int
    raw_ishunt: int
    raw_temp: int
    pwm_duty: int
    flags: int
    voltage_v: float
    current_ma: float
    power_w: float
    temp_c: float
    pwm_percent: float

    @property
    def load_on(self) -> bool:
        return bool(self.flags & FLAG_LOAD_ON)

    @property
    def fault_estop(self) -> bool:
        return bool(self.flags & FLAG_FAULT_ESTOP)

    @property
    def fault_uvlo(self) -> bool:
        return bool(self.flags & FLAG_FAULT_UVLO)

    @property
    def fault_overtemp(self) -> bool:
        return bool(self.flags & FLAG_FAULT_OVERTEMP)

    @property
    def pwm_manual(self) -> bool:
        return bool(self.flags & FLAG_PWM_MANUAL)

    @property
    def has_fault(self) -> bool:
        return bool(self.flags & (FLAG_FAULT_ESTOP | FLAG_FAULT_UVLO | FLAG_FAULT_OVERTEMP))

    @property
    def status_text(self) -> Tuple[str, str]:
        if self.fault_estop:
            return ("FAULT: EMERGENCY STOP", "#c2410c")
        if self.fault_overtemp:
            return ("FAULT: OVER TEMPERATURE", "#b91c1c")
        if self.fault_uvlo:
            return ("STOPPED: UVLO CUT-OFF", "#1d4ed8")
        if self.load_on:
            return ("LOAD ACTIVE (CC MODE)", "#15803d")
        return ("IDLE / STANDBY", "#475569")


def compute_checksum(cmd: int, payload: bytes) -> int:
    chk = (cmd & 0xFF) ^ (len(payload) & 0xFF)
    for b in payload:
        chk ^= b
    return chk & 0xFF


def encode_frame(cmd: int, payload: bytes = b"") -> bytes:
    if len(payload) > MAX_PAYLOAD_LEN:
        raise ValueError(f"Payload length {len(payload)} exceeds max {MAX_PAYLOAD_LEN}")
    chk = compute_checksum(cmd, payload)
    return bytes([FRAME_START, cmd & 0xFF, len(payload)]) + payload + bytes([chk, FRAME_END])


def current_ma_to_dac(target_ma: float) -> int:
    code = int(round((target_ma / 1000.0) / DAC_AMPS_PER_STEP))
    return max(0, min(DAC_MAX_CODE, code))


def dac_to_current_ma(dac_code: int) -> float:
    clamped = max(0, min(DAC_MAX_CODE, int(dac_code)))
    return clamped * DAC_AMPS_PER_STEP * 1000.0


def voltage_to_adc(voltage_v: float) -> int:
    raw = int(round((voltage_v / VIN_DIVIDER_RATIO) * ADC_MAX / VREF_VOLTS))
    return max(0, min(1023, raw))


def adc_to_voltage(raw_adc: int) -> float:
    return (max(0, min(1023, int(raw_adc))) * VREF_VOLTS / ADC_MAX) * VIN_DIVIDER_RATIO


def adc_to_current_ma(raw_adc: int) -> float:
    volts = max(0, min(1023, int(raw_adc))) * VREF_VOLTS / ADC_MAX
    return (volts / SHUNT_OHM) * 1000.0


def adc_to_temp_c(raw_adc: int) -> float:
    volts = max(0, min(1023, int(raw_adc))) * VREF_VOLTS / ADC_MAX
    return volts / TEMP_VOLTS_PER_C


def build_set_current(target_ma: float) -> bytes:
    return encode_frame(CMD_SET_CURRENT, bytes([current_ma_to_dac(target_ma)]))


def build_set_cutoff(cutoff_v: float) -> bytes:
    raw = voltage_to_adc(cutoff_v)
    return encode_frame(CMD_SET_CUTOFF, bytes([(raw >> 8) & 0x03, raw & 0xFF]))


def build_set_load_state(enabled: bool) -> bytes:
    return encode_frame(CMD_SET_LOAD_STATE, bytes([1 if enabled else 0]))


def build_set_pwm_mode(manual: bool, duty: int) -> bytes:
    clamped = max(0, min(255, int(duty)))
    return encode_frame(CMD_SET_PWM_MODE, bytes([1 if manual else 0, clamped]))


def build_clear_fault() -> bytes:
    return encode_frame(CMD_CLEAR_FAULT, b"")


def decode_telemetry(payload: bytes, now_ts: Optional[float] = None) -> Optional[TelemetrySample]:
    if len(payload) != 8:
        return None
    raw_vin = ((payload[0] & 0x03) << 8) | payload[1]
    raw_ish = ((payload[2] & 0x03) << 8) | payload[3]
    raw_tmp = ((payload[4] & 0x03) << 8) | payload[5]
    pwm_duty = payload[6]
    flags = payload[7] & 0x1F

    voltage_v = adc_to_voltage(raw_vin)
    current_ma = adc_to_current_ma(raw_ish)
    power_w = voltage_v * (current_ma / 1000.0)
    temp_c = adc_to_temp_c(raw_tmp)
    pwm_pct = (pwm_duty / 255.0) * 100.0

    return TelemetrySample(
        timestamp=now_ts if now_ts is not None else time.time(),
        raw_vin=raw_vin,
        raw_ishunt=raw_ish,
        raw_temp=raw_tmp,
        pwm_duty=pwm_duty,
        flags=flags,
        voltage_v=voltage_v,
        current_ma=current_ma,
        power_w=power_w,
        temp_c=temp_c,
        pwm_percent=pwm_pct,
    )


class FrameParser:
    """Streaming state-machine parser for [0xAA][CMD][LEN][PAYLOAD][CHK][0x55]."""

    def __init__(self) -> None:
        self._buf = bytearray()

    def reset(self) -> None:
        self._buf.clear()

    def feed(self, data: bytes) -> List[RawFrame]:
        frames: List[RawFrame] = []
        self._buf.extend(data)

        while True:
            start_idx = self._buf.find(FRAME_START)
            if start_idx < 0:
                self._buf.clear()
                break
            if start_idx > 0:
                del self._buf[:start_idx]

            if len(self._buf) < 3:
                break

            cmd = self._buf[1]
            length = self._buf[2]
            if length > MAX_PAYLOAD_LEN:
                del self._buf[0]
                continue

            total_len = 5 + length
            if len(self._buf) < total_len:
                break

            payload = bytes(self._buf[3 : 3 + length])
            chk = self._buf[3 + length]
            end_byte = self._buf[4 + length]

            if end_byte == FRAME_END and chk == compute_checksum(cmd, payload):
                frames.append(RawFrame(cmd=cmd, payload=payload))
                del self._buf[:total_len]
            else:
                del self._buf[0]

        return frames


class CapacityIntegrator:
    """Integrates load current and power into mAh and mWh while LOAD_ON is active."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.capacity_mah: float = 0.0
        self.energy_mwh: float = 0.0
        self.active_seconds: float = 0.0
        self._last_ts: Optional[float] = None

    def update(self, sample: TelemetrySample, default_dt: float = 0.1) -> None:
        if sample.load_on:
            if self._last_ts is None:
                dt = default_dt
            else:
                dt = max(0.01, min(2.0, sample.timestamp - self._last_ts))
            self.active_seconds += dt
            self.capacity_mah += (sample.current_ma * dt) / 3600.0
            self.energy_mwh += (sample.power_w * 1000.0 * dt) / 3600.0
            self._last_ts = sample.timestamp
        else:
            self._last_ts = None

"""Binary serial protocol and Rev 2.0 hardware scaling for PIC16F877A DC Load.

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
CMD_SET_DAC = CMD_SET_CURRENT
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

# Hardware Rev 2.0 constants (docs/pinout.md)
VREF_VOLTS = 5.0
ADC_MAX = 1023.0
VIN_DIVIDER_RATIO = (4.7 + 2.2) / 2.2    # AN0: R9=4.7k, R10=2.2k -> 3.13636 (0-15.68 V)
VDRAIN_DIVIDER_RATIO = (4.7 + 2.2) / 2.2 # AN1: R11=4.7k, R17=2.2k -> 3.13636 (0-15.68 V)
SHUNT_OHM = 1.0                          # High-side drain resistor R5=1.00 ohm (between Relay NO and Q1 Drain)
TEMP_VOLTS_PER_C = 0.020                 # LM35DZ (10 mV/C) * U2B (gain 2)
DAC_MAX_CODE = 255                       # Full 8-bit 0..255 YL-40 PCF8591 AOUT -> IRF540N Gate (Source=GND)
DAC_FULL_SCALE_VOLTS = 4.65              # Measured YL-40 AOUT at DAC=255 (onboard LED load)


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
    drain_v: float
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
            return ("LOAD ACTIVE (DAC DRIVE)", "#15803d")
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


def clamp_dac_code(dac_code: int) -> int:
    return max(0, min(DAC_MAX_CODE, int(dac_code)))


def dac_to_gate_volts(dac_code: int) -> float:
    return (clamp_dac_code(dac_code) / float(DAC_MAX_CODE)) * DAC_FULL_SCALE_VOLTS


def gate_volts_to_dac(gate_v: float) -> int:
    code = int(round((gate_v / DAC_FULL_SCALE_VOLTS) * DAC_MAX_CODE))
    return clamp_dac_code(code)


def voltage_to_adc(voltage_v: float) -> int:
    raw = int(round((voltage_v / VIN_DIVIDER_RATIO) * ADC_MAX / VREF_VOLTS))
    return max(0, min(1023, raw))


def adc_to_voltage(raw_adc: int) -> float:
    return (max(0, min(1023, int(raw_adc))) * VREF_VOLTS / ADC_MAX) * VIN_DIVIDER_RATIO


def adc_to_drain_voltage(raw_adc: int) -> float:
    return (max(0, min(1023, int(raw_adc))) * VREF_VOLTS / ADC_MAX) * VDRAIN_DIVIDER_RATIO


def highside_current_ma(voltage_v: float, drain_v: float, load_on: bool) -> float:
    """Compute current through high-side drain resistor R5: I = (V_DUT - V_DRAIN) / R5."""
    if not load_on:
        return 0.0
    return max(0.0, (voltage_v - drain_v) / SHUNT_OHM) * 1000.0


def adc_to_current_ma(raw_vin: int, raw_vdrain: int, load_on: bool = True) -> float:
    return highside_current_ma(adc_to_voltage(raw_vin), adc_to_drain_voltage(raw_vdrain), load_on)


def adc_to_temp_c(raw_adc: int) -> float:
    volts = max(0, min(1023, int(raw_adc))) * VREF_VOLTS / ADC_MAX
    return volts / TEMP_VOLTS_PER_C


def build_set_dac(dac_code: int) -> bytes:
    return encode_frame(CMD_SET_DAC, bytes([clamp_dac_code(dac_code)]))


def build_set_current(dac_code: int) -> bytes:
    """Alias for build_set_dac (CMD 0x01 carries raw 8-bit DAC code 0..255 in Rev 2.0)."""
    return build_set_dac(dac_code)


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
    drain_v = adc_to_drain_voltage(raw_ish)
    load_on = bool(flags & FLAG_LOAD_ON)
    current_ma = highside_current_ma(voltage_v, drain_v, load_on)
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
        drain_v=drain_v,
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

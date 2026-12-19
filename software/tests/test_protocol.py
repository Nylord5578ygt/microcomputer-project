"""Unit tests for binary protocol framing, Rev 1.6 scaling, and PIC simulator."""

import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from protocol import (
    CMD_CLEAR_FAULT,
    CMD_SET_CURRENT,
    CMD_SET_CUTOFF,
    CMD_SET_LOAD_STATE,
    CMD_SET_PWM_MODE,
    CMD_TELEMETRY,
    DAC_MAX_CODE,
    FLAG_FAULT_ESTOP,
    FLAG_FAULT_UVLO,
    FLAG_LOAD_ON,
    FLAG_PWM_MANUAL,
    FRAME_END,
    FRAME_START,
    CapacityIntegrator,
    FrameParser,
    adc_to_current_ma,
    adc_to_temp_c,
    adc_to_voltage,
    build_clear_fault,
    build_set_current,
    build_set_cutoff,
    build_set_load_state,
    build_set_pwm_mode,
    compute_checksum,
    current_ma_to_dac,
    decode_telemetry,
    encode_frame,
    voltage_to_adc,
)
from serial_client import SimulatedPICDevice


class TestProtocolEncoding(unittest.TestCase):
    def test_dac_scaling_matches_rev16_pinout(self):
        self.assertEqual(current_ma_to_dac(0), 0)
        self.assertEqual(current_ma_to_dac(300), 31)
        self.assertEqual(current_ma_to_dac(600), 61)
        self.assertEqual(current_ma_to_dac(1000), 102)
        self.assertEqual(current_ma_to_dac(1500), DAC_MAX_CODE)

    def test_adc_scaling_formulas(self):
        self.assertEqual(voltage_to_adc(3.00), 196)
        self.assertEqual(voltage_to_adc(4.50), 294)
        self.assertAlmostEqual(adc_to_voltage(196), 3.005, places=2)
        self.assertAlmostEqual(adc_to_voltage(1023), 15.68, places=2)
        self.assertAlmostEqual(adc_to_current_ma(205), 1001.95, places=1)
        self.assertAlmostEqual(adc_to_temp_c(246), 60.12, places=1)

    def test_command_frames_and_checksum(self):
        f_cur = build_set_current(600)
        self.assertEqual(f_cur, bytes([FRAME_START, CMD_SET_CURRENT, 1, 61, 0x01 ^ 1 ^ 61, FRAME_END]))

        f_cut = build_set_cutoff(4.50)
        self.assertEqual(f_cut, bytes([FRAME_START, CMD_SET_CUTOFF, 2, 0x01, 0x26, 0x02 ^ 2 ^ 0x01 ^ 0x26, FRAME_END]))

        f_load = build_set_load_state(True)
        self.assertEqual(f_load, bytes([FRAME_START, CMD_SET_LOAD_STATE, 1, 1, 0x03 ^ 1 ^ 1, FRAME_END]))

        f_pwm = build_set_pwm_mode(True, 200)
        self.assertEqual(f_pwm, bytes([FRAME_START, CMD_SET_PWM_MODE, 2, 1, 200, 0x04 ^ 2 ^ 1 ^ 200, FRAME_END]))

        f_clr = build_clear_fault()
        self.assertEqual(f_clr, bytes([FRAME_START, CMD_CLEAR_FAULT, 0, 0x05 ^ 0, FRAME_END]))

    def test_parser_handles_noise_fragmentation_and_bad_checksum(self):
        parser = FrameParser()
        valid1 = build_set_current(300)
        bad_chk = bytes([FRAME_START, CMD_SET_CURRENT, 1, 31, 0x00, FRAME_END])
        bad_len = bytes([FRAME_START, CMD_SET_CURRENT, 9, 0x00])
        valid2 = build_clear_fault()

        stream = b"\x00\xFF\x12" + valid1 + bad_chk + bad_len + valid2
        out = []
        # Feed 2 bytes at a time to verify fragmentation reassembly
        for i in range(0, len(stream), 2):
            out.extend(parser.feed(stream[i : i + 2]))

        self.assertEqual(len(out), 2)
        self.assertEqual((out[0].cmd, out[0].payload), (CMD_SET_CURRENT, bytes([31])))
        self.assertEqual((out[1].cmd, out[1].payload), (CMD_CLEAR_FAULT, b""))

    def test_decode_telemetry_and_flags(self):
        payload = bytes([0x01, 0x4E, 0x00, 0x7B, 0x00, 0x80, 128, FLAG_LOAD_ON | FLAG_PWM_MANUAL])
        sample = decode_telemetry(payload, now_ts=1.0)
        self.assertIsNotNone(sample)
        self.assertTrue(sample.load_on)
        self.assertTrue(sample.pwm_manual)
        self.assertFalse(sample.has_fault)
        self.assertEqual(sample.pwm_duty, 128)
        self.assertIsNone(decode_telemetry(b"\x00\x01"))


class TestSimulatorAndIntegrator(unittest.TestCase):
    def test_demo_scenario_cc_cutoff_and_estop(self):
        sim = SimulatedPICDevice(initial_voltage_v=5.10, ambient_temp_c=24.0)
        parser = FrameParser()
        integ = CapacityIntegrator()

        # Set 600 mA and 4.50 V cutoff, enable load
        sim.feed_bytes(build_set_current(600))
        sim.feed_bytes(build_set_cutoff(4.50))
        sim.feed_bytes(build_set_load_state(True))

        uvlo_reached = False
        for tick in range(200):
            frames = parser.feed(sim.step_100ms())
            self.assertEqual(len(frames), 1)
            self.assertEqual(frames[0].cmd, CMD_TELEMETRY)
            sample = decode_telemetry(frames[0].payload, now_ts=tick * 0.1)
            self.assertIsNotNone(sample)
            integ.update(sample)
            if sample.fault_uvlo:
                uvlo_reached = True
                self.assertFalse(sample.load_on)
                break

        self.assertTrue(uvlo_reached)
        self.assertGreater(integ.capacity_mah, 0.5)

        # Clear fault, re-enable, trigger E-Stop
        sim.feed_bytes(build_clear_fault())
        sim.feed_bytes(build_set_load_state(True))
        sim.trigger_estop()
        frames = parser.feed(sim.step_100ms())
        sample = decode_telemetry(frames[0].payload)
        self.assertTrue(sample.fault_estop)
        self.assertFalse(sample.load_on)


if __name__ == "__main__":
    unittest.main(verbosity=2)

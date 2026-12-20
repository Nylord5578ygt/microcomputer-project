"""Unit tests for binary protocol framing, Rev 2.0 direct DAC scaling, and PIC simulator."""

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
    CMD_SET_DAC,
    CMD_SET_LOAD_STATE,
    CMD_SET_PWM_MODE,
    CMD_TELEMETRY,
    DAC_FULL_SCALE_VOLTS,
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
    adc_to_drain_voltage,
    adc_to_temp_c,
    adc_to_voltage,
    build_clear_fault,
    build_set_cutoff,
    build_set_dac,
    build_set_load_state,
    build_set_pwm_mode,
    dac_to_gate_volts,
    decode_telemetry,
    gate_volts_to_dac,
    highside_current_ma,
    voltage_to_adc,
)
from types import SimpleNamespace

from serial_client import (
    SimulatedPICDevice,
    extract_port_device,
    format_port_choice,
    sort_and_filter_ports,
)


class TestProtocolEncoding(unittest.TestCase):
    def test_dac_scaling_matches_rev20_direct_gate_drive(self):
        self.assertEqual(DAC_MAX_CODE, 255)
        self.assertEqual(CMD_SET_DAC, CMD_SET_CURRENT)
        self.assertAlmostEqual(dac_to_gate_volts(0), 0.0, places=2)
        self.assertAlmostEqual(dac_to_gate_volts(255), DAC_FULL_SCALE_VOLTS, places=2)
        self.assertEqual(gate_volts_to_dac(4.65), 255)
        self.assertEqual(gate_volts_to_dac(6.0), 255)
        self.assertEqual(gate_volts_to_dac(-1.0), 0)

    def test_adc_scaling_formulas(self):
        self.assertEqual(voltage_to_adc(3.00), 196)
        self.assertEqual(voltage_to_adc(4.50), 294)
        self.assertAlmostEqual(adc_to_voltage(196), 3.005, places=2)
        self.assertAlmostEqual(adc_to_voltage(1023), 15.68, places=2)
        self.assertAlmostEqual(adc_to_drain_voltage(1023), 15.68, places=2)
        self.assertAlmostEqual(highside_current_ma(5.00, 4.40, True), 600.0, places=1)
        self.assertEqual(highside_current_ma(5.00, 0.00, False), 0.0)
        self.assertAlmostEqual(adc_to_current_ma(voltage_to_adc(5.00), voltage_to_adc(4.40), True), 600.0, delta=25.0)
        self.assertAlmostEqual(adc_to_temp_c(246), 60.12, places=1)

    def test_command_frames_and_checksum(self):
        f_dac = build_set_dac(200)
        self.assertEqual(f_dac, bytes([FRAME_START, CMD_SET_DAC, 1, 200, 0x01 ^ 1 ^ 200, FRAME_END]))

        f_dac_clamp = build_set_dac(300)
        self.assertEqual(f_dac_clamp, bytes([FRAME_START, CMD_SET_DAC, 1, 255, 0x01 ^ 1 ^ 255, FRAME_END]))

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
        valid1 = build_set_dac(192)
        bad_chk = bytes([FRAME_START, CMD_SET_DAC, 1, 192, 0x00, FRAME_END])
        bad_len = bytes([FRAME_START, CMD_SET_DAC, 9, 0x00])
        valid2 = build_clear_fault()

        stream = b"\x00\xFF\x12" + valid1 + bad_chk + bad_len + valid2
        out = []
        for i in range(0, len(stream), 2):
            out.extend(parser.feed(stream[i : i + 2]))

        self.assertEqual(len(out), 2)
        self.assertEqual((out[0].cmd, out[0].payload), (CMD_SET_DAC, bytes([192])))
        self.assertEqual((out[1].cmd, out[1].payload), (CMD_CLEAR_FAULT, b""))

    def test_decode_telemetry_and_flags(self):
        vin_raw = voltage_to_adc(5.00)
        vdr_raw = voltage_to_adc(4.40)
        payload_on = bytes([
            (vin_raw >> 8) & 0x03, vin_raw & 0xFF,
            (vdr_raw >> 8) & 0x03, vdr_raw & 0xFF,
            0x00, 0x80, 128, FLAG_LOAD_ON | FLAG_PWM_MANUAL,
        ])
        sample = decode_telemetry(payload_on, now_ts=1.0)
        self.assertIsNotNone(sample)
        self.assertTrue(sample.load_on)
        self.assertTrue(sample.pwm_manual)
        self.assertFalse(sample.has_fault)
        self.assertAlmostEqual(sample.current_ma, 600.0, delta=25.0)
        self.assertEqual(sample.pwm_duty, 128)

        # When relay is OFF (LOAD_ON=0), current must decode as 0 mA even with V_drain=0
        payload_off = bytes([(vin_raw >> 8) & 0x03, vin_raw & 0xFF, 0x00, 0x00, 0x00, 0x80, 0, 0])
        sample_off = decode_telemetry(payload_off, now_ts=2.0)
        self.assertEqual(sample_off.current_ma, 0.0)
        self.assertIsNone(decode_telemetry(b"\x00\x01"))


class TestSimulatorAndIntegrator(unittest.TestCase):
    def test_demo_scenario_cc_cutoff_and_estop(self):
        sim = SimulatedPICDevice(initial_voltage_v=5.10, ambient_temp_c=24.0)
        parser = FrameParser()
        integ = CapacityIntegrator()

        # Set DAC=200 (~3.65 V Gate -> ~650 mA) and 4.50 V cutoff, enable load
        sim.feed_bytes(build_set_dac(200))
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

    def test_linux_serial_port_discovery_and_formatting(self):
        fake_ports = [
            SimpleNamespace(device="/dev/ttyS0", description="n/a", hwid="n/a", vid=None),
            SimpleNamespace(device="/dev/ttyS1", description="n/a", hwid="n/a", vid=None),
            SimpleNamespace(device="/dev/ttyACM0", description="USB ACM", hwid="USB VID:PID=2341:0043", vid=0x2341),
            SimpleNamespace(device="/dev/ttyUSB0", description="USB2.0-Serial", hwid="USB VID:PID=1A86:7523", vid=0x1A86),
        ]
        filtered = sort_and_filter_ports(fake_ports, platform="linux")
        self.assertEqual([d for d, _ in filtered], ["/dev/ttyUSB0", "/dev/ttyACM0"])
        formatted = format_port_choice("/dev/ttyUSB0", "USB2.0-Serial")
        self.assertEqual(formatted, "/dev/ttyUSB0 (USB2.0-Serial)")
        self.assertEqual(extract_port_device(formatted), "/dev/ttyUSB0")
        self.assertEqual(extract_port_device("/dev/ttyUSB0"), "/dev/ttyUSB0")


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""Tkinter + Matplotlib host GUI for PIC16F877A Electronic DC Load (Rev 2.0).

Usage (Linux / macOS / Windows):
    python3 software/src/app.py
    python3 software/src/app.py --port /dev/ttyUSB0 --baud 9600
    python3 software/src/app.py --sim
"""

from __future__ import annotations

import argparse
import csv
import os
import queue
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

if sys.platform.startswith("linux"):
    UI_FONT = "DejaVu Sans"
    MONO_FONT = "DejaVu Sans Mono"
elif sys.platform == "darwin":
    UI_FONT = "Helvetica"
    MONO_FONT = "Menlo"
else:
    UI_FONT = "Segoe UI"
    MONO_FONT = "Consolas"

try:
    from .protocol import (
        CMD_TELEMETRY,
        CapacityIntegrator,
        FrameParser,
        RawFrame,
        TelemetrySample,
        build_clear_fault,
        build_set_cutoff,
        build_set_dac,
        build_set_load_state,
        build_set_pwm_mode,
        dac_to_gate_volts,
        decode_telemetry,
    )
    from .serial_client import (
        SERIAL_AVAILABLE,
        SerialClient,
        SimulatedPICDevice,
        extract_port_device,
        format_port_choice,
        list_serial_ports_detailed,
    )
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from protocol import (
        CMD_TELEMETRY,
        CapacityIntegrator,
        FrameParser,
        RawFrame,
        TelemetrySample,
        build_clear_fault,
        build_set_cutoff,
        build_set_dac,
        build_set_load_state,
        build_set_pwm_mode,
        dac_to_gate_volts,
        decode_telemetry,
    )
    from serial_client import (
        SERIAL_AVAILABLE,
        SerialClient,
        SimulatedPICDevice,
        extract_port_device,
        format_port_choice,
        list_serial_ports_detailed,
    )


class DCLoadApp:
    def __init__(
        self,
        root: tk.Tk,
        initial_port: str = "",
        initial_baud: int = 9600,
        start_sim: bool = False,
    ) -> None:
        self.root = root
        self.root.title("PIC16F877A Programmable DC Load & Battery Tester (Rev 2.0)")
        self.root.geometry("1220x810")
        self.root.minsize(1020, 700)

        style = ttk.Style(self.root)
        if sys.platform.startswith("linux") and "clam" in style.theme_names():
            style.theme_use("clam")

        self.client = SerialClient()
        self.sim_mode = False
        self.sim_device = SimulatedPICDevice()
        self.sim_parser = FrameParser()
        self.sim_job: Optional[str] = None

        self.integrator = CapacityIntegrator()
        self.times: List[float] = []
        self.voltages: List[float] = []
        self.currents: List[float] = []
        self.temps: List[float] = []
        self.log_rows: List[dict] = []
        self.t0: Optional[float] = None
        self._sample_count = 0

        self.port_var = tk.StringVar(value=initial_port)
        self.baud_var = tk.StringVar(value=str(initial_baud))
        self.dac_code_var = tk.IntVar(value=0)
        self.cutoff_v_var = tk.StringVar(value="3.00")
        self.pwm_mode_var = tk.StringVar(value="AUTO")
        self.pwm_duty_var = tk.IntVar(value=128)
        self.status_bar_var = tk.StringVar(
            value="Ready. Select a serial port or start Simulation Mode."
        )

        self._build_ui()
        self._refresh_ports(preserve=initial_port)
        self._poll_queues()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if start_sim:
            self._toggle_simulation()

    def _build_ui(self) -> None:
        top = ttk.LabelFrame(self.root, text=" Serial Connection (CH340 5V UART, 9600 8N1) ", padding=8)
        top.pack(fill=tk.X, padx=10, pady=(8, 4))

        ttk.Label(top, text="Port:").pack(side=tk.LEFT, padx=(0, 4))
        self.port_combo = ttk.Combobox(top, textvariable=self.port_var, width=32)
        self.port_combo.pack(side=tk.LEFT, padx=3)
        ttk.Button(top, text="Refresh", command=self._refresh_ports).pack(side=tk.LEFT, padx=3)

        ttk.Label(top, text="Baud:").pack(side=tk.LEFT, padx=(8, 4))
        ttk.Combobox(top, textvariable=self.baud_var, values=["9600"], width=7, state="readonly").pack(
            side=tk.LEFT, padx=3
        )
        self.btn_connect = ttk.Button(top, text="Connect", command=self._toggle_connection)
        self.btn_connect.pack(side=tk.LEFT, padx=6)

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        self.btn_sim = ttk.Button(top, text="Start Simulation", command=self._toggle_simulation)
        self.btn_sim.pack(side=tk.LEFT, padx=4)
        self.btn_sim_estop = ttk.Button(top, text="Sim E-Stop", command=self._sim_estop, state=tk.DISABLED)
        self.btn_sim_estop.pack(side=tk.LEFT, padx=4)

        body = ttk.Frame(self.root)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        left = ttk.Frame(body, width=360)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        left.pack_propagate(False)

        self.state_banner = tk.Label(
            left, text="IDLE / STANDBY", bg="#475569", fg="white",
            font=(UI_FONT, 11, "bold"), pady=9
        )
        self.state_banner.pack(fill=tk.X, pady=(0, 6))

        metrics = ttk.LabelFrame(left, text=" Live Telemetry (10 Hz Binary Protocol) ", padding=9)
        metrics.pack(fill=tk.X, pady=(0, 6))
        self.lbl_volt = self._metric_row(metrics, "Input Voltage (AN0):", "0.00 V", 0)
        self.lbl_curr = self._metric_row(metrics, "Load Current (AN0-AN1):", "0.0 mA", 1)
        self.lbl_pwr = self._metric_row(metrics, "Load Power:", "0.00 W", 2)
        self.lbl_temp = self._metric_row(metrics, "Heatsink Temp (AN2):", "0.0 C", 3)
        self.lbl_pwm = self._metric_row(metrics, "PWM LED (RC2/CCP1):", "0% (AUTO)", 4)
        ttk.Separator(metrics, orient=tk.HORIZONTAL).grid(row=5, column=0, columnspan=2, sticky="ew", pady=5)
        self.lbl_mah = self._metric_row(metrics, "Capacity:", "0.00 mAh", 6, color="#0f766e")
        self.lbl_mwh = self._metric_row(metrics, "Energy:", "0.00 mWh", 7)
        self.lbl_time = self._metric_row(metrics, "Active Time:", "00:00:00", 8)

        ctrl = ttk.LabelFrame(left, text=" Load & Protection Control ", padding=9)
        ctrl.pack(fill=tk.X, pady=(0, 6))

        row_load = ttk.Frame(ctrl)
        row_load.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(row_load, text="Load ON", command=lambda: self._cmd_load(True)).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3)
        )
        ttk.Button(row_load, text="Load OFF", command=lambda: self._cmd_load(False)).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=3
        )
        ttk.Button(row_load, text="Clear Fault", command=self._cmd_clear_fault).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(3, 0)
        )

        self.lbl_dac_set = ttk.Label(ctrl, text="DAC Gate Output: 0/255 (~0.00 V)")
        self.lbl_dac_set.pack(anchor=tk.W)
        ttk.Scale(
            ctrl, from_=0, to=255, orient=tk.HORIZONTAL,
            variable=self.dac_code_var, command=self._on_dac_slide
        ).pack(fill=tk.X, pady=(1, 4))

        row_preset = ttk.Frame(ctrl)
        row_preset.pack(fill=tk.X, pady=(0, 6))
        for code in (0, 150, 190, 255):
            v_est = dac_to_gate_volts(code)
            ttk.Button(
                row_preset,
                text=f"{code} ({v_est:.1f}V)",
                width=9,
                command=lambda c=code: self._set_dac_preset(c),
            ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        row_cut = ttk.Frame(ctrl)
        row_cut.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(row_cut, text="Cut-off (V):").pack(side=tk.LEFT)
        ttk.Entry(row_cut, textvariable=self.cutoff_v_var, width=8).pack(side=tk.LEFT, padx=5)
        ttk.Button(row_cut, text="Apply DAC + Cut-off", command=self._apply_dac_and_cutoff).pack(
            side=tk.RIGHT, fill=tk.X, expand=True
        )

        ttk.Separator(ctrl, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=4)
        row_pwm_mode = ttk.Frame(ctrl)
        row_pwm_mode.pack(fill=tk.X, pady=(0, 3))
        ttk.Label(row_pwm_mode, text="PWM Mode:").pack(side=tk.LEFT)
        ttk.Radiobutton(
            row_pwm_mode, text="Auto (Temp)", variable=self.pwm_mode_var, value="AUTO",
            command=self._cmd_pwm
        ).pack(side=tk.LEFT, padx=6)
        ttk.Radiobutton(
            row_pwm_mode, text="Manual", variable=self.pwm_mode_var, value="MANUAL",
            command=self._cmd_pwm
        ).pack(side=tk.LEFT)

        self.lbl_pwm_set = ttk.Label(ctrl, text="Manual PWM Duty: 50% (128/255)")
        self.lbl_pwm_set.pack(anchor=tk.W)
        ttk.Scale(
            ctrl, from_=0, to=255, orient=tk.HORIZONTAL,
            variable=self.pwm_duty_var, command=self._on_pwm_slide
        ).pack(fill=tk.X, pady=(1, 4))
        ttk.Button(ctrl, text="Apply PWM Setting", command=self._cmd_pwm).pack(fill=tk.X, pady=(0, 5))

        row_data = ttk.Frame(ctrl)
        row_data.pack(fill=tk.X)
        ttk.Button(row_data, text="Reset Session", command=self._reset_session).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3)
        )
        ttk.Button(row_data, text="Export CSV", command=self._export_csv).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(3, 0)
        )

        log_box = ttk.LabelFrame(left, text=" Binary Frame Log ", padding=5)
        log_box.pack(fill=tk.BOTH, expand=True)
        self.log_text = tk.Text(log_box, height=5, font=(MONO_FONT, 8), state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        right = ttk.LabelFrame(body, text=" Real-Time Discharge Plots ", padding=5)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.fig = Figure(figsize=(7, 6.4), dpi=100)
        self.ax_volt = self.fig.add_subplot(311)
        self.ax_curr = self.fig.add_subplot(312)
        self.ax_temp = self.fig.add_subplot(313)
        self.fig.tight_layout(pad=2.4)

        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self._on_dac_slide("")
        self._on_pwm_slide("")
        self._redraw_plots()

        ttk.Label(self.root, textvariable=self.status_bar_var, relief=tk.SUNKEN, anchor=tk.W, padding=(8, 3)).pack(
            fill=tk.X, side=tk.BOTTOM
        )

    @staticmethod
    def _metric_row(parent: tk.Widget, label: str, initial: str, row: int, color: str = "#0f172a") -> ttk.Label:
        ttk.Label(parent, text=label, font=(UI_FONT, 9)).grid(row=row, column=0, sticky=tk.W, pady=1)
        lbl = ttk.Label(parent, text=initial, font=(UI_FONT, 9, "bold"), foreground=color)
        lbl.grid(row=row, column=1, sticky=tk.E, pady=1)
        parent.columnconfigure(1, weight=1)
        return lbl

    def _refresh_ports(self, preserve: str = "") -> None:
        detailed = list_serial_ports_detailed()
        choices = [format_port_choice(dev, desc) for dev, desc in detailed]
        self.port_combo["values"] = choices
        if preserve:
            matched = next((c for c, (dev, _) in zip(choices, detailed) if dev == preserve), preserve)
            self.port_var.set(matched)
        elif choices:
            current_dev = extract_port_device(self.port_var.get())
            if current_dev not in [dev for dev, _ in detailed]:
                self.port_var.set(choices[0])
        else:
            if not SERIAL_AVAILABLE:
                self.status_bar_var.set("pyserial not installed. Simulation Mode is available.")
            else:
                self.status_bar_var.set("No USB-UART port detected. Plug in CH340 (/dev/ttyUSB0) and click Refresh.")

    def _toggle_connection(self) -> None:
        if self.client.is_connected:
            self.client.disconnect()
            self.btn_connect.config(text="Connect")
            self.status_bar_var.set("Serial connection closed.")
            self._append_log("[SYS] Disconnected")
            return

        if self.sim_mode:
            self._toggle_simulation()

        port = extract_port_device(self.port_var.get())
        if not port:
            messagebox.showwarning("No Port", "Select or type a serial port (e.g. /dev/ttyUSB0, /dev/ttyACM0, or COM3).")
            return
        try:
            baud = int(self.baud_var.get())
            self.client.connect(port=port, baudrate=baud)
            self.btn_connect.config(text="Disconnect")
            self.status_bar_var.set(f"Connected to {port} at {baud} bps.")
            self._append_log(f"[SYS] Connected: {port} @ {baud}")
        except Exception as exc:
            messagebox.showerror("Connection Error", str(exc))

    def _toggle_simulation(self) -> None:
        if self.sim_mode:
            self.sim_mode = False
            if self.sim_job:
                self.root.after_cancel(self.sim_job)
                self.sim_job = None
            self.btn_sim.config(text="Start Simulation")
            self.btn_sim_estop.config(state=tk.DISABLED)
            self.status_bar_var.set("Simulation stopped.")
            return

        if self.client.is_connected:
            self.client.disconnect()
            self.btn_connect.config(text="Connect")

        self.sim_mode = True
        self.sim_device = SimulatedPICDevice()
        self.sim_parser.reset()
        self.btn_sim.config(text="Stop Simulation")
        self.btn_sim_estop.config(state=tk.NORMAL)
        self.status_bar_var.set("Simulation active (10 Hz). Click 'Apply DAC + Cut-off' then 'Load ON'.")
        self._append_log("[SIM] Started PIC16F877A Rev 2.0 simulator")
        self._sim_tick()

    def _sim_tick(self) -> None:
        if not self.sim_mode:
            return
        raw = self.sim_device.step_100ms()
        for frame in self.sim_parser.feed(raw):
            self._handle_frame(frame)
        self.sim_job = self.root.after(100, self._sim_tick)

    def _sim_estop(self) -> None:
        if self.sim_mode:
            self.sim_device.trigger_estop()
            self._append_log("[SIM] Hardware E-STOP triggered")

    def _poll_queues(self) -> None:
        try:
            while True:
                err = self.client.error_queue.get_nowait()
                self.client.disconnect()
                self.btn_connect.config(text="Connect")
                self.status_bar_var.set(f"Connection lost: {err}")
                messagebox.showwarning("Connection Lost", f"Serial port disconnected:\n{err}")
        except queue.Empty:
            pass

        try:
            while True:
                frame = self.client.rx_queue.get_nowait()
                self._handle_frame(frame)
        except queue.Empty:
            pass

        self.root.after(40, self._poll_queues)

    def _send_frame(self, frame: bytes, desc: str) -> None:
        if self.sim_mode:
            self.sim_device.feed_bytes(frame)
            self._append_log(f"TX [SIM] {desc}: {frame.hex(' ').upper()}")
            return
        if not self.client.is_connected:
            messagebox.showwarning("Not Connected", "Connect to a serial port or start Simulation Mode first.")
            return
        try:
            self.client.send(frame)
            self._append_log(f"TX {desc}: {frame.hex(' ').upper()}")
        except Exception as exc:
            messagebox.showerror("Send Error", str(exc))

    def _on_dac_slide(self, _val: str) -> None:
        code = int(float(self.dac_code_var.get()))
        v_est = dac_to_gate_volts(code)
        self.lbl_dac_set.config(text=f"DAC Gate Output: {code}/255 (~{v_est:.2f} V)")

    def _on_pwm_slide(self, _val: str) -> None:
        duty = int(float(self.pwm_duty_var.get()))
        pct = int(round(duty * 100.0 / 255.0))
        self.lbl_pwm_set.config(text=f"Manual PWM Duty: {pct}% ({duty}/255)")

    def _set_dac_preset(self, code: int) -> None:
        self.dac_code_var.set(code)
        self._on_dac_slide("")
        if self.sim_mode or self.client.is_connected:
            self._send_frame(build_set_dac(code), f"SET_DAC({code})")

    def _get_cutoff_v(self) -> float:
        try:
            v = float(self.cutoff_v_var.get().replace(",", "."))
            return max(0.0, min(15.6, v))
        except ValueError:
            return 3.00

    def _apply_dac_and_cutoff(self) -> None:
        code = int(self.dac_code_var.get())
        cutoff_v = self._get_cutoff_v()
        self._send_frame(build_set_dac(code), f"SET_DAC({code})")
        self._send_frame(build_set_cutoff(cutoff_v), f"SET_CUTOFF({cutoff_v:.2f}V)")

    def _cmd_load(self, enable: bool) -> None:
        if enable:
            self._apply_dac_and_cutoff()
        self._send_frame(build_set_load_state(enable), f"SET_LOAD({'ON' if enable else 'OFF'})")

    def _cmd_pwm(self) -> None:
        manual = self.pwm_mode_var.get() == "MANUAL"
        duty = int(self.pwm_duty_var.get())
        self._send_frame(build_set_pwm_mode(manual, duty), f"SET_PWM({'MAN' if manual else 'AUTO'},{duty})")

    def _cmd_clear_fault(self) -> None:
        self._send_frame(build_clear_fault(), "CLEAR_FAULT")

    def _handle_frame(self, frame: RawFrame) -> None:
        if frame.cmd != CMD_TELEMETRY:
            return
        sample = decode_telemetry(frame.payload)
        if sample is None:
            return

        self._sample_count += 1
        self.integrator.update(sample)
        if self.t0 is None:
            self.t0 = sample.timestamp
        elapsed = sample.timestamp - self.t0

        self.times.append(elapsed)
        self.voltages.append(sample.voltage_v)
        self.currents.append(sample.current_ma)
        self.temps.append(sample.temp_c)

        status_text, bg_color = sample.status_text
        self.state_banner.config(text=status_text, bg=bg_color)
        self.lbl_volt.config(text=f"{sample.voltage_v:.2f} V (ADC:{sample.raw_vin})")
        self.lbl_curr.config(text=f"{sample.current_ma:.1f} mA (Vd:{sample.drain_v:.2f}V)")
        self.lbl_pwr.config(text=f"{sample.power_w:.2f} W")
        self.lbl_temp.config(text=f"{sample.temp_c:.1f} C (ADC:{sample.raw_temp})")
        mode_str = "MANUAL" if sample.pwm_manual else "AUTO"
        self.lbl_pwm.config(text=f"{sample.pwm_percent:.0f}% ({sample.pwm_duty}/255, {mode_str})")
        self.lbl_mah.config(text=f"{self.integrator.capacity_mah:.2f} mAh")
        self.lbl_mwh.config(text=f"{self.integrator.energy_mwh:.2f} mWh")

        secs = int(self.integrator.active_seconds)
        hh, rem = divmod(secs, 3600)
        mm, ss = divmod(rem, 60)
        self.lbl_time.config(text=f"{hh:02d}:{mm:02d}:{ss:02d}")

        self.log_rows.append({
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "elapsed_s": round(elapsed, 2),
            "voltage_v": round(sample.voltage_v, 3),
            "drain_v": round(sample.drain_v, 3),
            "current_ma": round(sample.current_ma, 1),
            "power_w": round(sample.power_w, 3),
            "temp_c": round(sample.temp_c, 2),
            "pwm_duty": sample.pwm_duty,
            "flags_hex": f"0x{sample.flags:02X}",
            "capacity_mah": round(self.integrator.capacity_mah, 3),
            "energy_mwh": round(self.integrator.energy_mwh, 3),
            "status": status_text,
        })

        # Redraw plots at ~2 Hz (every 5th 100 ms sample) for smooth Tkinter UI responsiveness
        if self._sample_count % 5 == 0 or sample.has_fault:
            self._redraw_plots()

    def _reset_session(self) -> None:
        self.integrator.reset()
        self.times.clear()
        self.voltages.clear()
        self.currents.clear()
        self.temps.clear()
        self.log_rows.clear()
        self.t0 = None
        self._sample_count = 0
        self.lbl_mah.config(text="0.00 mAh")
        self.lbl_mwh.config(text="0.00 mWh")
        self.lbl_time.config(text="00:00:00")
        self._redraw_plots()

    def _export_csv(self) -> None:
        if not self.log_rows:
            messagebox.showinfo("No Data", "No telemetry samples to export.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV File", "*.csv")],
            initialfile=f"dc_load_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(self.log_rows[0].keys()))
            writer.writeheader()
            writer.writerows(self.log_rows)
        self.status_bar_var.set(f"Exported {len(self.log_rows)} rows to {path}")

    def _redraw_plots(self) -> None:
        cutoff_v = self._get_cutoff_v()

        self.ax_volt.clear()
        self.ax_volt.set_title("Input Voltage (V)", fontsize=9, fontweight="bold")
        self.ax_volt.set_ylabel("V")
        self.ax_volt.grid(True, linestyle="--", alpha=0.5)
        self.ax_volt.axhline(cutoff_v, color="#dc2626", linestyle=":", linewidth=1.1, label=f"Cut-off {cutoff_v:.2f}V")
        if self.times:
            self.ax_volt.plot(self.times, self.voltages, color="#2563eb", linewidth=1.6, label="AN0 Voltage")
        self.ax_volt.legend(loc="upper right", fontsize=7)

        self.ax_curr.clear()
        self.ax_curr.set_title("Load Current (mA)", fontsize=9, fontweight="bold")
        self.ax_curr.set_ylabel("mA")
        self.ax_curr.grid(True, linestyle="--", alpha=0.5)
        self.ax_curr.axhline(1000.0, color="#991b1b", linestyle=":", linewidth=1.1, label="1.0 A Max")
        if self.times:
            self.ax_curr.plot(self.times, self.currents, color="#0f766e", linewidth=1.6, label="AN1 Shunt")
        self.ax_curr.legend(loc="upper right", fontsize=7)

        self.ax_temp.clear()
        self.ax_temp.set_title("Heatsink Temperature (C)", fontsize=9, fontweight="bold")
        self.ax_temp.set_xlabel("Time (s)")
        self.ax_temp.set_ylabel("C")
        self.ax_temp.grid(True, linestyle="--", alpha=0.5)
        self.ax_temp.axhline(60.0, color="#dc2626", linestyle=":", linewidth=1.1, label="60 C Alarm")
        if self.times:
            self.ax_temp.plot(self.times, self.temps, color="#ea580c", linewidth=1.6, label="AN2 LM35")
        self.ax_temp.legend(loc="upper right", fontsize=7)

        self.canvas.draw_idle()

    def _append_log(self, msg: str) -> None:
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _on_close(self) -> None:
        self.client.disconnect()
        if self.sim_job:
            self.root.after_cancel(self.sim_job)
        self.root.destroy()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PIC16F877A Electronic DC Load Host GUI")
    parser.add_argument(
        "--port",
        default=os.environ.get("DC_LOAD_PORT", ""),
        help="Serial port path (e.g. /dev/ttyUSB0, /dev/ttyACM0, COM3)",
    )
    parser.add_argument("--baud", type=int, default=9600, help="UART baud rate (default: 9600)")
    parser.add_argument("--sim", action="store_true", help="Start immediately in simulation mode")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = tk.Tk()
    DCLoadApp(root, initial_port=args.port, initial_baud=args.baud, start_sim=args.sim)
    root.mainloop()


if __name__ == "__main__":
    main()

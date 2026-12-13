import json
import os
import threading
import tkinter as tk
from datetime import datetime
from tkinter import scrolledtext, ttk
from adb_helper import ADBHelper
from farmer import ABTFarmer

CONFIG_FILE = "config.json"


class ABTAutomatorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ABT ADB Automator - LDPlayer Edition")
        self.root.geometry("560x530")
        self.root.resizable(False, False)

        self.config = self._load_config()
        self.farmer = None

        self._build_ui()

    def _load_config(self):
        default = {
            "config_version": 2,
            "adb_address": "emulator-5554",
            "skip_x": 590,
            "skip_y": 805,
            "mode": "streak",
            "cycles": 70,
            "start_date": datetime.now().strftime("%Y-%m-%d"),
        }
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    data = json.load(f)
                    if data.get("config_version") != 2 and data.get("skip_y") == 740:
                        data["skip_y"] = 805
                    data["config_version"] = 2
                    default.update(data)
            except Exception:
                pass
        return default

    def _save_config(self):
        try:
            self.config["config_version"] = 2
            self.config["adb_address"] = self.addr_var.get().strip() or "emulator-5554"
            self.config["skip_x"] = int(self.x_var.get())
            self.config["skip_y"] = int(self.y_var.get())
            self.config["mode"] = self.mode_var.get()
            self.config["cycles"] = int(self.cycles_var.get())
            self.config["start_date"] = self.date_var.get().strip() or datetime.now().strftime("%Y-%m-%d")
            with open(CONFIG_FILE, "w") as f:
                json.dump(self.config, f, indent=2)
        except Exception:
            pass

    def _build_ui(self):
        pad = {"padx": 10, "pady": 5}

        conn_frame = ttk.LabelFrame(self.root, text="Pengaturan Koneksi & Tombol SKIP BONUS (1600x900)")
        conn_frame.pack(fill="x", **pad)

        ttk.Label(conn_frame, text="ADB Address:").grid(row=0, column=0, sticky="w", padx=8, pady=5)
        self.addr_var = tk.StringVar(value=self.config["adb_address"])
        ttk.Entry(conn_frame, textvariable=self.addr_var, width=22).grid(row=0, column=1, sticky="w", padx=5)

        ttk.Label(conn_frame, text="Koordinat SKIP BONUS:").grid(row=1, column=0, sticky="w", padx=8, pady=5)
        coord_box = ttk.Frame(conn_frame)
        coord_box.grid(row=1, column=1, sticky="w", padx=5)
        self.x_var = tk.StringVar(value=str(self.config["skip_x"]))
        self.y_var = tk.StringVar(value=str(self.config["skip_y"]))
        ttk.Entry(coord_box, textvariable=self.x_var, width=6).pack(side="left")
        ttk.Label(coord_box, text=" , ").pack(side="left")
        ttk.Entry(coord_box, textvariable=self.y_var, width=6).pack(side="left")

        ttk.Button(conn_frame, text="🎯 Tes Klik", command=self._test_click).grid(
            row=0, column=2, rowspan=2, padx=15, ipadx=8, ipady=6
        )

        mode_frame = ttk.LabelFrame(self.root, text="Mode Farming & Kalender Mulai")
        mode_frame.pack(fill="x", **pad)

        self.mode_var = tk.StringVar(value=self.config["mode"])
        ttk.Radiobutton(
            mode_frame,
            text="7-Day Full Streak (+1 Hari Berurutan - Gems + Coins + Pigs)",
            variable=self.mode_var,
            value="streak",
        ).pack(anchor="w", padx=8, pady=2)
        ttk.Radiobutton(
            mode_frame,
            text="Gems Only (+2 Hari / Reset Day 1 Terus)",
            variable=self.mode_var,
            value="gems",
        ).pack(anchor="w", padx=8, pady=2)

        date_box = ttk.Frame(mode_frame)
        date_box.pack(fill="x", padx=8, pady=4)
        ttk.Label(date_box, text="Tanggal Mulai (YYYY-MM-DD):").pack(side="left")
        self.date_var = tk.StringVar(value=self.config["start_date"])
        ttk.Entry(date_box, textvariable=self.date_var, width=14).pack(side="left", padx=6)
        ttk.Button(date_box, text="📅 Ambil dari Android", command=self._fetch_android_date).pack(
            side="left", padx=4
        )

        cyc_box = ttk.Frame(mode_frame)
        cyc_box.pack(fill="x", padx=8, pady=6)
        ttk.Label(cyc_box, text="Jumlah Siklus (Maks 3650):").pack(side="left")
        self.cycles_var = tk.StringVar(value=str(self.config["cycles"]))
        ttk.Entry(cyc_box, textvariable=self.cycles_var, width=8).pack(side="left", padx=6)

        for preset in [7, 70, 365, 1460]:
            ttk.Button(
                cyc_box,
                text=str(preset),
                width=5,
                command=lambda p=preset: self.cycles_var.set(str(p)),
            ).pack(side="left", padx=2)

        ctrl_frame = ttk.Frame(self.root)
        ctrl_frame.pack(fill="x", **pad)

        self.start_btn = ttk.Button(ctrl_frame, text="▶ START", command=self._on_start)
        self.start_btn.pack(side="left", expand=True, fill="x", padx=2)

        self.stop_btn = ttk.Button(ctrl_frame, text="⏹ STOP", command=self._on_stop, state="disabled")
        self.stop_btn.pack(side="left", expand=True, fill="x", padx=2)

        self.sync_btn = ttk.Button(ctrl_frame, text="🔄 Reset Tanggal & Sync", command=self._on_sync)
        self.sync_btn.pack(side="left", expand=True, fill="x", padx=2)

        self.wifi_btn = ttk.Button(ctrl_frame, text="🌐 Wi-Fi ON (Cloud Save)", command=self._on_wifi_on)
        self.wifi_btn.pack(side="left", expand=True, fill="x", padx=2)

        log_frame = ttk.LabelFrame(self.root, text="Activity Log")
        log_frame.pack(fill="both", expand=True, **pad)

        self.log_box = scrolledtext.ScrolledText(log_frame, height=11, font=("Consolas", 9), state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=5, pady=5)

    def _log(self, msg):
        def append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", msg + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")

        self.root.after(0, append)

    def _update_progress(self, current, total):
        self.root.after(0, lambda: self.root.title(f"ABT ADB Automator - Siklus {current}/{total}"))

    def _on_finish(self):
        def reset_ui():
            self.start_btn.configure(state="normal")
            self.stop_btn.configure(state="disabled")
            self.sync_btn.configure(state="normal")
            self.wifi_btn.configure(state="normal")
            self.root.title("ABT ADB Automator - LDPlayer Edition")

        self.root.after(0, reset_ui)

    def _fetch_android_date(self):
        def worker():
            try:
                adb = ADBHelper(self.addr_var.get())
                adb.connect()
                d_str = adb.get_system_date_str()
                if d_str:
                    self.root.after(0, lambda: self.date_var.set(d_str))
                    self._log(f"[DATE] Tanggal dari Android: {d_str}")
                else:
                    self._log("[WARN] Tanggal Android kosong, silakan ketik manual di kotak Tanggal Mulai.")
            except Exception as e:
                self._log(f"[ERROR DATE] {e}")

        threading.Thread(target=worker, daemon=True).start()

    def _test_click(self):
        self._save_config()

        def worker():
            try:
                adb = ADBHelper(self.addr_var.get())
                adb.connect()
                x, y = int(self.x_var.get()), int(self.y_var.get())
                adb.tap(x, y)
                self._log(f"[TEST] Klik dikirim ke ({x}, {y}) pada {adb.device}.")
            except Exception as e:
                self._log(f"[ERROR TEST] {e}")

        threading.Thread(target=worker, daemon=True).start()

    def _on_start(self):
        self._save_config()
        try:
            cycles = min(max(1, int(self.cycles_var.get())), 3650)
            skip_coords = (int(self.x_var.get()), int(self.y_var.get()))
            start_date_str = self.date_var.get().strip()
        except ValueError:
            self._log("[ERROR] Koordinat dan jumlah siklus harus berupa angka.")
            return

        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.sync_btn.configure(state="disabled")
        self.wifi_btn.configure(state="disabled")

        adb = ADBHelper(self.addr_var.get())
        self.farmer = ABTFarmer(adb, self._log, self._update_progress, self._on_finish)
        threading.Thread(
            target=self.farmer.start_farming,
            args=(self.mode_var.get(), cycles, skip_coords, start_date_str),
            daemon=True,
        ).start()

    def _on_stop(self):
        if self.farmer:
            self.farmer.stop()
            self._log("[INFO] Menghentikan proses setelah langkah aktif selesai...")

    def _on_sync(self):
        self._save_config()

        def worker():
            adb = ADBHelper(self.addr_var.get())
            farmer = ABTFarmer(adb, self._log, self._update_progress, self._on_finish)
            farmer.reset_time_and_sync()

        threading.Thread(target=worker, daemon=True).start()

    def _on_wifi_on(self):
        def worker():
            adb = ADBHelper(self.addr_var.get())
            farmer = ABTFarmer(adb, self._log, self._update_progress, self._on_finish)
            farmer.enable_wifi_for_cloud()

        threading.Thread(target=worker, daemon=True).start()


if __name__ == "__main__":
    root = tk.Tk()
    app = ABTAutomatorApp(root)
    root.mainloop()
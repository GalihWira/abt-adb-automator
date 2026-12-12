import json
import os
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext
from adb_helper import ADBHelper
from farmer import ABTFarmer

CONFIG_FILE = "config.json"


class FarmerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("ABT ADB Automator - LDPlayer Edition")
        self.root.geometry("490x570")
        self.root.resizable(False, False)

        self.farmer = None
        self.config = self._load_config()
        self._build_ui()

    def _load_config(self):
        """Memuat pengaturan dari config.json jika ada."""
        default_cfg = {
            "adb_address": "emulator-5554",
            "claim_x": 800,
            "claim_y": 740,
            "close_x": 800,
            "close_y": 740
        }
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    return {**default_cfg, **json.load(f)}
            except Exception:
                return default_cfg
        return default_cfg

    def _save_config(self, addr, cx, cy, clx, cly):
        """Menyimpan pengaturan terakhir ke config.json."""
        data = {
            "adb_address": addr,
            "claim_x": cx,
            "claim_y": cy,
            "close_x": clx,
            "close_y": cly
        }
        with open(CONFIG_FILE, "w") as f:
            json.dump(data, f, indent=4)

    def _build_ui(self):
        main_frame = ttk.Frame(self.root, padding=15)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 1. Konfigurasi ADB & Koordinat
        config_frame = ttk.LabelFrame(main_frame, text="Pengaturan Koneksi & Koordinat (Resolusi 1600x900)", padding=10)
        config_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(config_frame, text="ADB Address:").grid(row=0, column=0, sticky=tk.W, pady=3)
        self.adb_entry = ttk.Entry(config_frame, width=22)
        self.adb_entry.insert(0, self.config["adb_address"])
        self.adb_entry.grid(row=0, column=1, sticky=tk.W, padx=5)

        ttk.Label(config_frame, text="Koordinat Claim (X, Y):").grid(row=1, column=0, sticky=tk.W, pady=3)
        claim_box = ttk.Frame(config_frame)
        claim_box.grid(row=1, column=1, sticky=tk.W, padx=5)

        self.x_entry = ttk.Entry(claim_box, width=8)
        self.x_entry.insert(0, str(self.config["claim_x"]))
        self.x_entry.pack(side=tk.LEFT)
        ttk.Label(claim_box, text=" , ").pack(side=tk.LEFT)
        self.y_entry = ttk.Entry(claim_box, width=8)
        self.y_entry.insert(0, str(self.config["claim_y"]))
        self.y_entry.pack(side=tk.LEFT)

        ttk.Label(config_frame, text="Koordinat Tutup Pop-up:").grid(row=2, column=0, sticky=tk.W, pady=3)
        close_box = ttk.Frame(config_frame)
        close_box.grid(row=2, column=1, sticky=tk.W, padx=5)

        self.close_x_entry = ttk.Entry(close_box, width=8)
        self.close_x_entry.insert(0, str(self.config["close_x"]))
        self.close_x_entry.pack(side=tk.LEFT)
        ttk.Label(close_box, text=" , ").pack(side=tk.LEFT)
        self.close_y_entry = ttk.Entry(close_box, width=8)
        self.close_y_entry.insert(0, str(self.config["close_y"]))
        self.close_y_entry.pack(side=tk.LEFT)

        self.test_btn = ttk.Button(config_frame, text="🎯 Tes Klik", command=self.test_click)
        self.test_btn.grid(row=1, column=2, rowspan=2, padx=(10, 0), sticky=tk.NS)

        # 2. Pengaturan Mode & Siklus Farming
        farm_frame = ttk.LabelFrame(main_frame, text="Mode Farming Otomatis", padding=10)
        farm_frame.pack(fill=tk.X, pady=(0, 10))

        self.mode_var = tk.IntVar(value=1)
        ttk.Radiobutton(
            farm_frame,
            text="7-Day Full Streak (+1 Hari Berurutan - Gems + Coins + Peti)",
            variable=self.mode_var,
            value=1
        ).grid(row=0, column=0, columnspan=3, sticky=tk.W)

        ttk.Radiobutton(
            farm_frame,
            text="Gems Only (+2 Hari / Reset Day 1 Terus)",
            variable=self.mode_var,
            value=2
        ).grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=(2, 6))

        ttk.Label(farm_frame, text="Jumlah Siklus (Maks 3650):").grid(row=2, column=0, sticky=tk.W)
        self.cycles_entry = ttk.Entry(farm_frame, width=10)
        self.cycles_entry.insert(0, "70")
        self.cycles_entry.grid(row=2, column=1, sticky=tk.W, padx=5)

        preset_box = ttk.Frame(farm_frame)
        preset_box.grid(row=2, column=2, sticky=tk.W)
        for val in ["7", "70", "365", "1460"]:
            ttk.Button(
                preset_box,
                text=val,
                width=5,
                command=lambda v=val: self._set_cycles(v)
            ).pack(side=tk.LEFT, padx=2)

        # 3. Tombol Kontrol Start / Stop
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 10))

        self.start_btn = ttk.Button(btn_frame, text="▶ START", command=self.start_process)
        self.start_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        self.stop_btn = ttk.Button(btn_frame, text="⏹ STOP", command=self.stop_process, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 0))

        # 4. Kotak Log Aktivitas
        log_frame = ttk.LabelFrame(main_frame, text="Activity Log", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_area = scrolledtext.ScrolledText(log_frame, height=10, state=tk.DISABLED, font=("Consolas", 9))
        self.log_area.pack(fill=tk.BOTH, expand=True)

    def _set_cycles(self, val):
        self.cycles_entry.delete(0, tk.END)
        self.cycles_entry.insert(0, val)

    def write_log(self, message):
        def _append():
            self.log_area.config(state=tk.NORMAL)
            self.log_area.insert(tk.END, message + "\n")
            self.log_area.see(tk.END)
            self.log_area.config(state=tk.DISABLED)

        self.root.after(0, _append)

    def _get_inputs(self):
        addr = self.adb_entry.get().strip()
        cx = int(self.x_entry.get().strip())
        cy = int(self.y_entry.get().strip())
        clx = int(self.close_x_entry.get().strip())
        cly = int(self.close_y_entry.get().strip())
        return addr, cx, cy, clx, cly

    def test_click(self):
        try:
            addr, cx, cy, clx, cly = self._get_inputs()
        except ValueError:
            self.write_log("[ERROR] Pastikan koordinat berupa angka!")
            return

        self._save_config(addr, cx, cy, clx, cly)
        adb = ADBHelper(device_address=addr)
        farmer = ABTFarmer(adb=adb, claim_coords=(cx, cy), close_coords=(clx, cly))
        threading.Thread(
            target=farmer.test_click_sequence,
            args=(self.write_log,),
            daemon=True
        ).start()

    def start_process(self):
        try:
            addr, cx, cy, clx, cly = self._get_inputs()
            cycles = int(self.cycles_entry.get().strip())
            day_step = self.mode_var.get()

            if cycles < 1:
                self.write_log("[WARNING] Jumlah siklus minimal 1.")
                return
        except ValueError:
            self.write_log("[ERROR] Pastikan koordinat dan jumlah siklus berupa angka!")
            return

        self._save_config(addr, cx, cy, clx, cly)

        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)

        adb = ADBHelper(device_address=addr)
        self.farmer = ABTFarmer(
            adb=adb,
            claim_coords=(cx, cy),
            close_coords=(clx, cly)
        )

        worker = threading.Thread(
            target=self._run_worker,
            args=(cycles, day_step),
            daemon=True
        )
        worker.start()

    def _run_worker(self, cycles, day_step):
        self.farmer.start_farming(
            cycles=cycles,
            day_step=day_step,
            log_callback=self.write_log
        )
        self.root.after(0, self._reset_buttons)

    def stop_process(self):
        if self.farmer:
            self.write_log("[INFO] Menghentikan proses setelah siklus saat ini selesai...")
            self.farmer.stop()
            self.stop_btn.config(state=tk.DISABLED)

    def _reset_buttons(self):
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)


if __name__ == "__main__":
    root = tk.Tk()
    app = FarmerGUI(root)
    root.mainloop()
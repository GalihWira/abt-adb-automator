import threading
import tkinter as tk
from tkinter import ttk, scrolledtext
from adb_helper import ADBHelper
from farmer import ABTFarmer


class FarmerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("ABT ADB Automator")
        self.root.geometry("460x480")
        self.root.resizable(False, False)

        self.farmer = None
        self._build_ui()

    def _build_ui(self):
        main_frame = ttk.Frame(self.root, padding=15)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 1. Konfigurasi ADB & Koordinat
        config_frame = ttk.LabelFrame(main_frame, text="Pengaturan Koneksi & Koordinat", padding=10)
        config_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(config_frame, text="ADB Address:").grid(row=0, column=0, sticky=tk.W, pady=3)
        self.adb_entry = ttk.Entry(config_frame, width=22)
        self.adb_entry.insert(0, "127.0.0.1:5555")
        self.adb_entry.grid(row=0, column=1, sticky=tk.W, padx=5)

        ttk.Label(config_frame, text="Koordinat Claim (X, Y):").grid(row=1, column=0, sticky=tk.W, pady=3)
        coord_box = ttk.Frame(config_frame)
        coord_box.grid(row=1, column=1, sticky=tk.W, padx=5)

        self.x_entry = ttk.Entry(coord_box, width=8)
        self.x_entry.insert(0, "720")
        self.x_entry.pack(side=tk.LEFT)

        ttk.Label(coord_box, text=" , ").pack(side=tk.LEFT)

        self.y_entry = ttk.Entry(coord_box, width=8)
        self.y_entry.insert(0, "890")
        self.y_entry.pack(side=tk.LEFT)

        # 2. Pengaturan Mode & Siklus Farming
        farm_frame = ttk.LabelFrame(main_frame, text="Mode Farming", padding=10)
        farm_frame.pack(fill=tk.X, pady=(0, 10))

        self.mode_var = tk.IntVar(value=2)  # 2 = Gems (+2 hari), 1 = Resources (+1 hari)
        ttk.Radiobutton(
            farm_frame, text="Farm Gems (+2 Hari / Siklus)", variable=self.mode_var, value=2
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W)

        ttk.Radiobutton(
            farm_frame, text="Farm Resources (+1 Hari / Siklus)", variable=self.mode_var, value=1
        ).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(2, 6))

        ttk.Label(farm_frame, text="Jumlah Siklus (Min. 5):").grid(row=2, column=0, sticky=tk.W)
        self.cycles_entry = ttk.Entry(farm_frame, width=10)
        self.cycles_entry.insert(0, "5")
        self.cycles_entry.grid(row=2, column=1, sticky=tk.W, padx=5)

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

    def write_log(self, message):
        """Menampilkan pesan log ke kotak teks secara thread-safe."""
        def _append():
            self.log_area.config(state=tk.NORMAL)
            self.log_area.insert(tk.END, message + "\n")
            self.log_area.see(tk.END)
            self.log_area.config(state=tk.DISABLED)

        self.root.after(0, _append)

    def start_process(self):
        try:
            addr = self.adb_entry.get().strip()
            x = int(self.x_entry.get().strip())
            y = int(self.y_entry.get().strip())
            cycles = int(self.cycles_entry.get().strip())
            day_step = self.mode_var.get()

            if cycles < 1:
                self.write_log("[WARNING] Jumlah siklus minimal 1.")
                return
        except ValueError:
            self.write_log("[ERROR] Pastikan koordinat X, Y, dan jumlah siklus berupa angka!")
            return

        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)

        adb = ADBHelper(device_address=addr)
        self.farmer = ABTFarmer(adb=adb, claim_coords=(x, y))

        # Jalankan farming di thread terpisah agar UI tidak freeze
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
        # Kembalikan status tombol setelah selesai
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
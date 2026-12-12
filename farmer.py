import time
from datetime import datetime, timedelta
from adb_helper import ADBHelper, ADBConnectionError


class ABTFarmer:
    def __init__(self, adb: ADBHelper, claim_coords=(800, 740), close_coords=(800, 740)):
        self.adb = adb
        self.claim_x, self.claim_y = claim_coords
        self.close_x, self.close_y = close_coords
        self.package_name = "com.rovio.angrybirdstransformers"
        self.is_running = False
        self.current_sim_date = datetime.now()

    def start_farming(self, cycles=70, day_step=1, log_callback=print):
        """
        Menjalankan siklus time-skip otomatis:
        - day_step = 1 -> Mode 7-Day Streak (Hari 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 berulang)
        - day_step = 2 -> Mode Gems Only (memutus streak agar dapat hadiah Day 1 terus)
        """
        self.is_running = True
        self.current_sim_date = datetime.now()
        max_safe_date = datetime(2037, 12, 1)

        try:
            log_callback("[INIT] Menghubungkan ke LDPlayer 9...")
            self.adb.connect()
            self.adb.check_root()
            self.adb.set_auto_time(False)

            for i in range(1, cycles + 1):
                if not self.is_running:
                    log_callback("[STOP] Proses dihentikan oleh pengguna.")
                    break

                # Majukan tanggal simulasi (+1 hari untuk 7-Day Streak)
                self.current_sim_date += timedelta(days=day_step)

                # Pengaman agar Android tidak crash melewati batas tahun 2038
                if self.current_sim_date >= max_safe_date:
                    log_callback("[WARN] Mendekati batas kalender Android 2038. Menghentikan loop dengan aman.")
                    break

                streak_day = ((i - 1) % 7) + 1
                mode_label = f"Hari ke-{streak_day}/7" if day_step == 1 else "Reset Day 1"
                log_callback(
                    f"[Siklus {i}/{cycles} | {mode_label}] Tanggal -> {self.current_sim_date.strftime('%Y-%m-%d %H:%M')}"
                )

                self.adb.set_system_time(self.current_sim_date)
                time.sleep(2.5)  # Jeda agar pop-up Daily Reward muncul

                # Klik 1: Tekan tombol CLAIM
                self.adb.tap(self.claim_x, self.claim_y)
                time.sleep(1.8)  # Jeda animasi peti/hadiah terbuka

                # Klik 2: Tutup pop-up konfirmasi/peti hadiah (penting untuk Hari ke-3, 5, dan 7)
                self.adb.tap(self.close_x, self.close_y)
                time.sleep(1.2)

            # Kembalikan tanggal ke normal di akhir sesi agar aman disinkronkan ke HP
            self.apply_time_fix(log_callback)

        except ADBConnectionError as e:
            log_callback(f"[ERROR] {e}")
        finally:
            self.is_running = False

    def stop(self):
        """Memicu penghentian loop secara aman."""
        self.is_running = False

    def apply_time_fix(self, log_callback=print):
        """Mengembalikan jam ke 23:59 hari kemarin dan me-restart game."""
        log_callback("[TIME FIX] Mengembalikan kalender ke waktu normal...")
        yesterday_night = (datetime.now() - timedelta(days=1)).replace(hour=23, minute=59, second=30)

        self.adb.set_system_time(yesterday_night)
        self.adb.restart_app(self.package_name)
        self.adb.set_auto_time(True)
        log_callback("[SELESAI] Kalender normal. Mainkan 1 misi di emulator sebelum sync ke HP.")
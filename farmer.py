import time
from datetime import datetime, timedelta
from adb_helper import ADBHelper, ADBConnectionError


class ABTFarmer:
    def __init__(self, adb: ADBHelper, claim_coords=(590, 740), close_coords=(250, 500)):
        self.adb = adb
        self.claim_x, self.claim_y = claim_coords
        self.close_x, self.close_y = close_coords
        self.package_name = "com.rovio.angrybirdstransformers"
        self.is_running = False
        self.current_sim_date = datetime.now()

    def _get_device_date(self):
        """Membaca tanggal dan jam yang sedang aktif di LDPlayer."""
        epoch_str = self.adb.shell("date +%s").strip()
        if epoch_str.isdigit():
            return datetime.fromtimestamp(int(epoch_str))
        return datetime.now()

    def test_click_sequence(self, log_callback=print):
        """Menguji klik tombol SKIP BONUS dan Tutup Pop-up sekali tanpa mengubah tanggal."""
        try:
            log_callback("[TEST] Menghubungkan ke LDPlayer...")
            self.adb.connect()
            log_callback(f"[TEST] Klik 1 (SKIP BONUS) di ({self.claim_x}, {self.claim_y})...")
            self.adb.tap(self.claim_x, self.claim_y)
            time.sleep(2.0)
            log_callback(f"[TEST] Klik 2 (Tutup Pop-up) di ({self.close_x}, {self.close_y})...")
            self.adb.tap(self.close_x, self.close_y)
            log_callback("[TEST] Selesai! Cek apakah hadiah ter-claim di layar LDPlayer.")
        except ADBConnectionError as e:
            log_callback(f"[ERROR] {e}")

    def start_farming(self, cycles=70, day_step=1, log_callback=print):
        """
        Melanjutkan farming dari tanggal yang sedang aktif di LDPlayer:
        - day_step = 1 -> Mode 7-Day Streak (Hari 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 berulang)
        - day_step = 2 -> Mode Gems Only (memutus streak agar dapat hadiah Day 1 terus)
        """
        self.is_running = True
        max_safe_date = datetime(2037, 12, 1)

        try:
            log_callback("[INIT] Menghubungkan ke LDPlayer 9...")
            self.adb.connect()
            self.adb.check_root()
            self.adb.set_auto_time(False)

            # Mulai dari tanggal yang sedang aktif di emulator (bukan tanggal PC)
            self.current_sim_date = self._get_device_date()
            log_callback(f"[INIT] Tanggal awal emulator: {self.current_sim_date.strftime('%Y-%m-%d %H:%M')}")

            for i in range(1, cycles + 1):
                if not self.is_running:
                    log_callback("[STOP] Proses dihentikan oleh pengguna.")
                    break

                self.current_sim_date += timedelta(days=day_step)

                if self.current_sim_date >= max_safe_date:
                    log_callback("[WARN] Mendekati batas kalender Android 2038. Menghentikan loop dengan aman.")
                    break

                streak_day = ((i - 1) % 7) + 1
                mode_label = f"Hari ke-{streak_day}/7" if day_step == 1 else "Reset Day 1"
                log_callback(
                    f"[Siklus {i}/{cycles} | {mode_label}] Tanggal -> {self.current_sim_date.strftime('%Y-%m-%d %H:%M')}"
                )

                self.adb.set_system_time(self.current_sim_date)
                time.sleep(3.5)  # Tunggu pop-up Daily Reward muncul

                # Klik 1: Tekan tombol SKIP BONUS
                self.adb.tap(self.claim_x, self.claim_y)
                time.sleep(2.2)

                # Klik 2 & 3: Tutup animasi/dialog hadiah dengan aman tanpa kena tombol iklan
                self.adb.tap(self.close_x, self.close_y)
                time.sleep(1.2)
                self.adb.tap(self.close_x, self.close_y)
                time.sleep(1.0)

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
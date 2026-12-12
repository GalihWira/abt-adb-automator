import time
from datetime import datetime, timedelta
from adb_helper import ADBHelper, ADBConnectionError


class ABTFarmer:
    def __init__(self, adb: ADBHelper, claim_coords=(720, 890)):
        self.adb = adb
        self.claim_x, self.claim_y = claim_coords
        self.package_name = "com.rovio.angrybirdstransformers"
        self.is_running = False
        self.current_sim_date = datetime.now()

    def start_farming(self, cycles=5, day_step=2, log_callback=print):
        """
        Menjalankan siklus time-skip:
        - day_step = 2 -> Mode Gems (memutus streak agar dapat hadiah Day 1 = 5 Gems)
        - day_step = 1 -> Mode Resources (menjaga streak kalender 7 hari)
        """
        self.is_running = True
        self.current_sim_date = datetime.now()

        try:
            log_callback("[INIT] Menghubungkan ke BlueStacks...")
            self.adb.connect()
            self.adb.set_auto_time(False)

            for i in range(1, cycles + 1):
                if not self.is_running:
                    log_callback("[STOP] Proses dihentikan oleh pengguna.")
                    break

                # Majukan tanggal simulasi
                self.current_sim_date += timedelta(days=day_step)
                log_callback(f"[Siklus {i}/{cycles}] Lompat ke tanggal: {self.current_sim_date.strftime('%Y-%m-%d %H:%M')}")

                self.adb.set_system_time(self.current_sim_date)
                time.sleep(2.5)  # Jeda agar pop-up Daily Reward muncul

                # Klik tombol Claim
                self.adb.tap(self.claim_x, self.claim_y)
                time.sleep(2.0)  # Jeda animasi klaim hadiah

            # Jalankan pemulihan kalender di akhir sesi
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
        log_callback("[TIME FIX] Mengembalikan kalender ke kondisi normal...")
        yesterday_night = (datetime.now() - timedelta(days=1)).replace(hour=23, minute=59, second=30)

        self.adb.set_system_time(yesterday_night)
        self.adb.restart_app(self.package_name)
        self.adb.set_auto_time(True)
        log_callback("[SELESAI] Tunggu di layar peta game sampai jam melewati 00:00 (sekitar 30 detik).")


# Uji coba mode CLI sebelum membuat GUI
if __name__ == "__main__":
    adb = ADBHelper("127.0.0.1:5555")
    farmer = ABTFarmer(adb=adb, claim_coords=(720, 890))

    # Contoh uji coba 5 siklus mode Gems (+2 hari per siklus)
    farmer.start_farming(cycles=5, day_step=2)
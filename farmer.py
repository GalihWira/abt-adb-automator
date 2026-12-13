import time
from datetime import datetime, timedelta
from adb_helper import ADBConnectionError


class ABTFarmer:
    PACKAGE_NAME = "com.rovio.angrybirdstransformers"

    def __init__(self, adb_helper, log_callback, progress_callback, finish_callback):
        self.adb = adb_helper
        self.log = log_callback
        self.update_progress = progress_callback
        self.on_finish = finish_callback
        self.is_running = False

    def _sleep(self, seconds):
        steps = int(seconds * 5)
        for _ in range(steps):
            if not self.is_running:
                return False
            time.sleep(0.2)
        return self.is_running

    def start_farming(self, mode, cycles, skip_coords, start_date_str):
        self.is_running = True
        step_days = 1 if mode == "streak" else 2
        max_safe_date = datetime(2037, 12, 1)

        try:
            current_dt = datetime.strptime(start_date_str.strip(), "%Y-%m-%d").replace(
                hour=8, minute=0, second=0
            )
        except ValueError:
            self.log("[ERROR] Format Tanggal Mulai harus YYYY-MM-DD (contoh: 2027-01-01).")
            self.is_running = False
            self.on_finish()
            return

        if current_dt >= max_safe_date:
            self.log("[ERROR] Tanggal mulai harus sebelum 2037-12-01 agar sistem Android tidak crash.")
            self.is_running = False
            self.on_finish()
            return

        try:
            self.log("[INIT] Menghubungkan ke LDPlayer 9...")
            self.adb.connect()
            self.adb.check_root()

            # Matikan Wi-Fi & auto_time agar bebas pop-up Teletran-1
            self.adb.set_wifi(False)
            self.adb.set_auto_time(False)
            time.sleep(0.5)

            # Set tanggal Android ke Tanggal Mulai pilihan user
            self.adb.set_system_time(current_dt)
            time.sleep(1.5)
            verified_start = self.adb.get_system_date_str() or current_dt.strftime("%Y-%m-%d")
            self.log(f"[INIT] Kalender Android diset ke: {verified_start}")

            # Klaim reward pertama pada tanggal mulai
            self.adb.tap(skip_coords[0], skip_coords[1])
            if not self._sleep(1.5):
                return

            for cycle in range(1, cycles + 1):
                if not self.is_running:
                    self.log("[STOP] Farming dihentikan oleh pengguna.")
                    break

                current_dt += timedelta(days=step_days)
                if current_dt >= max_safe_date:
                    self.log("[WARN] Mencapai batas aman kalender Android (2037). Loop dihentikan.")
                    break

                self.adb.set_system_time(current_dt)
                if not self._sleep(2.0):
                    break

                actual_date = self.adb.get_system_date_str() or current_dt.strftime("%Y-%m-%d")
                self.log(
                    f"[SIKLUS {cycle}/{cycles}] Tanggal Android: {actual_date} "
                    f"(+{step_days} hari) -> Klik SKIP BONUS ({skip_coords[0]}, {skip_coords[1]})"
                )

                # Ketuk 2x dengan jeda agar pop-up reward ter-klaim penuh
                self.adb.tap(skip_coords[0], skip_coords[1])
                if not self._sleep(1.2):
                    break
                self.adb.tap(skip_coords[0], skip_coords[1])

                self.update_progress(cycle, cycles)
                if not self._sleep(1.2):
                    break

            if self.is_running:
                self.log("[DONE] Seluruh siklus farming selesai!")

        except ADBConnectionError as e:
            self.log(f"[ERROR] {e}")
        except Exception as e:
            self.log(f"[ERROR] Kesalahan tak terduga: {e}")
        finally:
            self.is_running = False
            self.on_finish()

    def stop(self):
        self.is_running = False

    def reset_time_and_sync(self):
        try:
            self.log("[SYNC] Mengembalikan tanggal Android ke waktu asli...")
            self.adb.connect()
            self.adb.check_root()

            now_dt = datetime.now()
            self.adb.set_system_time(now_dt)
            self.adb.set_auto_time(True)
            self.adb.set_wifi(False)
            self.log(f"[SYNC] Waktu dikembalikan ke {now_dt.strftime('%Y-%m-%d %H:%M')} (Wi-Fi tetap OFF).")

            self.log("[SYNC] Memuat ulang game...")
            self.adb.restart_app(self.PACKAGE_NAME)
            self.log(
                "[SYNC] Game dibuka ulang! Lakukan 1x upgrade/misi offline dulu, "
                "lalu klik 'Wi-Fi ON (Cloud Save)' untuk unggah save ke akun HP."
            )
        except Exception as e:
            self.log(f"[ERROR SYNC] {e}")

    def enable_wifi_for_cloud(self):
        try:
            self.adb.connect()
            self.adb.set_wifi(True)
            self.log("[CLOUD] Wi-Fi LDPlayer dinyalakan! Buka Settings -> Account/Facebook di game untuk Cloud Save.")
        except Exception as e:
            self.log(f"[ERROR WIFI] {e}")
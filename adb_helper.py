import subprocess
import os


class ADBConnectionError(Exception):
    """Custom exception ketika gagal terhubung atau menjalankan perintah ke ADB"""
    pass


class ADBHelper:
    def __init__(self, device_address="127.0.0.1:5555", timeout=10):
        self.device = device_address
        self.timeout = timeout
        self.adb_path = self._resolve_adb_path()

    def _resolve_adb_path(self):
        """Mencari lokasi adb.exe di folder proyek atau PATH sistem"""
        local_adb = os.path.join(os.getcwd(), "adb.exe")
        if os.path.exists(local_adb):
            return local_adb
        return "adb"

    def run_cmd(self, args):
        """Menjalankan perintah ADB dengan penanganan exception"""
        cmd = [self.adb_path] + args
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout
            )
            return result.stdout.strip(), result.stderr.strip()

        except FileNotFoundError:
            raise ADBConnectionError(
                "File 'adb.exe' tidak ditemukan"
            )
        except subprocess.TimeoutExpired:
            raise ADBConnectionError(
                f"Perintah ADB timeout setelah {self.timeout} detik. Cek apakah BlueStacks merespons"
            )
        except Exception as e:
            raise ADBConnectionError(f"Terjadi kesalahan tak terduga pada ADB: {e}")

    def connect(self):
        """Menghubungkan ADB ke BlueStacks dan melempar exception jika gagal"""
        out, err = self.run_cmd(["connect", self.device])
        output_text = (out or err).lower()

        if "connected" in output_text or "already connected" in output_text:
            print(f"[ADB Connect] Berhasil terhubung ke {self.device}")
            return True

        raise ADBConnectionError(f"Gagal terhubung ke {self.device}. Pesan: {out or err}")

    def shell(self, command):
        """Menjalankan perintah shell di dalam Android"""
        out, err = self.run_cmd(["-s", self.device, "shell", command])
        if "device offline" in err.lower() or "not found" in err.lower():
            raise ADBConnectionError(f"Koneksi ke {self.device} terputus saat menjalankan perintah")
        return out

    def tap(self, x, y):
        """Mensimulasikan sentuhan layar pada koordinat (x, y)"""
        print(f"[ADB Tap] Klik koordinat ({x}, {y})")
        self.shell(f"input tap {x} {y}")

    def set_auto_time(self, enabled=False):
        """Mematikan atau menyalakan sinkronisasi jam otomatis Android."""
        val = "1" if enabled else "0"
        self.shell(f"settings put global auto_time {val}")

    def set_system_time(self, dt_obj):
        """Mengubah tanggal & jam sistem Android (membutuhkan akses Root / su)."""
        # Format wajib perintah date Android: MMDDhhmmYYYY.ss
        formatted_time = dt_obj.strftime("%m%d%H%M%Y.%S")
        out = self.shell(f"su -c 'date {formatted_time}'")
        if "permission denied" in out.lower() or "not found" in out.lower():
            raise ADBConnectionError("Gagal mengubah tanggal! Pastikan BlueStacks sudah di-Root.")

    def restart_app(self, package_name):
        """Menutup paksa lalu membuka kembali aplikasi game."""
        self.shell(f"am force-stop {package_name}")
        self.shell(f"monkey -p {package_name} -c android.intent.category.LAUNCHER 1")

if __name__ == "__main__":
    adb = ADBHelper(device_address="127.0.0.1:5555")

    try:
        adb.connect()
        android_ver = adb.shell("getprop ro.build.version.release")
        print(f"Versi Android Emulator: {android_ver}")
        adb.tap(960, 540)

    except ADBConnectionError as e:
        print(f"[ERROR] {e}")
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


if __name__ == "__main__":
    adb = ADBHelper(device_address="127.0.0.1:5555")

    try:
        adb.connect()
        android_ver = adb.shell("getprop ro.build.version.release")
        print(f"Versi Android Emulator: {android_ver}")
        adb.tap(960, 540)

    except ADBConnectionError as e:
        print(f"[ERROR] {e}")
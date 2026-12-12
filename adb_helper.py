import subprocess
import os


class ADBConnectionError(Exception):
    """Custom exception ketika gagal terhubung atau menjalankan perintah ke ADB"""
    pass


class ADBHelper:
    def __init__(self, device_address="emulator-5554", timeout=10):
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
            raise ADBConnectionError("File 'adb.exe' tidak ditemukan.")
        except subprocess.TimeoutExpired:
            raise ADBConnectionError(
                f"Perintah ADB timeout setelah {self.timeout} detik. Cek apakah LDPlayer merespons."
            )
        except Exception as e:
            raise ADBConnectionError(f"Terjadi kesalahan tak terduga pada ADB: {e}")

    def connect(self):
        """Menghubungkan ADB ke Emulator (mendukung emulator-5554 dan IP:Port)"""
        # Jika memakai emulator-5554, perangkat sudah terhubung otomatis secara lokal
        if self.device.startswith("emulator-"):
            out, _ = self.run_cmd(["devices"])
            if f"{self.device}\tdevice" in out or f"{self.device} device" in out:
                print(f"[ADB Connect] Perangkat lokal {self.device} siap.")
                return True
            raise ADBConnectionError(
                f"Perangkat {self.device} tidak ditemukan. Pastikan LDPlayer 9 sudah terbuka."
            )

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
            raise ADBConnectionError(f"Koneksi ke {self.device} terputus saat menjalankan perintah.")
        return out

    def check_root(self):
        """Memastikan akses root aktif di LDPlayer"""
        out = self.shell("su -c id")
        if "uid=0(root)" not in out:
            raise ADBConnectionError(
                "Akses Root ditolak! Aktifkan 'Hak root' di Pengaturan LDPlayer -> Lainnya."
            )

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
        formatted_time = dt_obj.strftime("%m%d%H%M%Y.%S")
        out = self.shell(f"su -c 'date {formatted_time}'")
        if "permission denied" in out.lower() or "not found" in out.lower():
            raise ADBConnectionError("Gagal mengubah tanggal! Pastikan LDPlayer sudah di-Root.")

    def restart_app(self, package_name):
        """Menutup paksa lalu membuka kembali aplikasi game."""
        self.shell(f"am force-stop {package_name}")
        self.shell(f"monkey -p {package_name} -c android.intent.category.LAUNCHER 1")
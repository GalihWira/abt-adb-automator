import os
import shutil
import subprocess
import sys
import time
from datetime import datetime


class ADBConnectionError(Exception):
    pass


class ADBHelper:
    def __init__(self, device_address="emulator-5554", timeout=5):
        self.device = device_address.strip() or "emulator-5554"
        self.timeout = timeout
        self.adb_path = self._find_adb()

    def _find_adb(self):
        candidates = [
            r"D:\LDPlayer\LDPlayer9\adb.exe",
            r"C:\LDPlayer\LDPlayer9\adb.exe",
            shutil.which("adb") or "adb",
        ]
        for path in candidates:
            if path and (os.path.exists(path) or path == "adb"):
                return path
        return "adb"

    def run_cmd(self, args, custom_timeout=None):
        cmd = [self.adb_path] + args
        t_out = custom_timeout if custom_timeout is not None else self.timeout
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=t_out,
                creationflags=flags,
            )
            return res.stdout.strip(), res.stderr.strip()
        except subprocess.TimeoutExpired:
            return "", "TIMEOUT"
        except Exception as e:
            raise ADBConnectionError(f"Kesalahan ADB: {e}")

    def connect(self):
        out, _ = self.run_cmd(["devices"])
        if f"{self.device}\toffline" in out:
            self.run_cmd(["reconnect", "offline"])
            time.sleep(1.0)
            out, _ = self.run_cmd(["devices"])

        if f"{self.device}\tdevice" not in out:
            raise ADBConnectionError(
                f"Perangkat '{self.device}' tidak terhubung. Pastikan LDPlayer 9 sudah terbuka."
            )
        return True

    def shell(self, command, retry=True, custom_timeout=None):
        out, err = self.run_cmd(["-s", self.device, "shell", command], custom_timeout=custom_timeout)
        if err == "TIMEOUT":
            return ""
        if ("offline" in err.lower() or "not found" in err.lower()) and retry:
            time.sleep(1.0)
            self.connect()
            return self.shell(command, retry=False, custom_timeout=custom_timeout)
        return out

    def shell_root(self, command, custom_timeout=3):
        # LDPlayer 9 memakai 'su 0 <cmd>', fallback ke perintah langsung & 'su -c'
        out = self.shell(f"su 0 {command}", retry=False, custom_timeout=custom_timeout)
        if not out:
            out = self.shell(command, retry=False, custom_timeout=custom_timeout)
        return out

    def check_root(self):
        self.shell_root("settings put global auto_time 0")
        self.shell_root("settings put global auto_time_zone 0")

    def set_auto_time(self, enabled=False):
        val = "1" if enabled else "0"
        self.shell_root(f"settings put global auto_time {val}")

    def set_wifi(self, enabled=False):
        state = "enable" if enabled else "disable"
        self.shell_root(f"svc wifi {state}")

    def get_system_date_str(self):
        for cmd in ["date +%Y-%m-%d", "su 0 date +%Y-%m-%d"]:
            out = self.shell(cmd, custom_timeout=3)
            for line in reversed(out.splitlines()):
                token = line.strip()
                if len(token) == 10 and token[4] == "-" and token[7] == "-":
                    try:
                        datetime.strptime(token, "%Y-%m-%d")
                        return token
                    except ValueError:
                        continue
        return None

    def set_system_time(self, dt_obj):
        # Format standar Android toybox/toolbox: MMDDhhmmYYYY.ss
        fmt_mmdd = dt_obj.strftime("%m%d%H%M%Y.%S")
        self.shell(f"su 0 date {fmt_mmdd}", retry=False, custom_timeout=3)
        self.shell(f"date {fmt_mmdd}", retry=False, custom_timeout=3)
        self.shell(f'su -c "date {fmt_mmdd}"', retry=False, custom_timeout=3)
        # Paksa Android & game segera membaca perubahan hari
        self.shell("su 0 am broadcast -a android.intent.action.TIME_SET", retry=False, custom_timeout=3)

    def tap(self, x, y):
        self.shell(f"input tap {x} {y}")

    def restart_app(self, package_name):
        self.shell(f"am force-stop {package_name}")
        time.sleep(0.8)
        self.shell(f"monkey -p {package_name} -c android.intent.category.LAUNCHER 1")
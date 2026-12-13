"""
ABT Automator (all-in-one) - LDPlayer 9
Cara pakai: klik 2x file ini (atau: python abt_automator.py), lalu tekan START.
Config otomatis tersimpan di config.json (dibuat sendiri).
Opsional: taruh adb.exe di folder yang sama kalau adb LDPlayer tidak ketemu.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import scrolledtext, ttk

PACKAGE = "com.rovio.angrybirdstransformers"
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "config.json")
NOFLAG = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

DEFAULT_CONFIG = {
    "adb_address": "emulator-5554",
    # Koordinat = koordinat LAYAR emulator (1600x900), BUKAN koordinat screenshot jendela.
    # Screenshot jendela LDPlayer punya title bar ~32px, jadi y layar = y screenshot - 32.
    "skip_x": 590, "skip_y": 773,       # tombol SKIP BONUS
    "acc_x": 775, "acc_y": 743,         # centang hijau ACC training / tutup pop-up
    "tri_x": 95, "tri_y": 813,          # tombol segitiga (training/play)
    "use_acc": True,
    "use_tri": True,
    "mode": "streak",                   # streak (+1 hari) / gems (+2 hari)
    "cycles": 0,                        # 0 = tanpa batas (AFK sampai STOP)
    "start_date": "",                   # YYYY-MM-DD, kosong = pakai tanggal Android saat ini
}


class ADBError(Exception):
    pass


# ---------------------------------------------------------------- ADB
class ADB:
    def __init__(self, device):
        self.device = device.strip() or "emulator-5554"
        self.path = self._find_adb()
        self.last_debug = []

    def _running_ld_dir(self):
        if sys.platform != "win32":
            return None
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-Process dnplayer -ErrorAction SilentlyContinue | Select-Object -First 1).Path"],
                capture_output=True, text=True, timeout=4, creationflags=NOFLAG)
            p = r.stdout.strip()
            if p and os.path.exists(p):
                return os.path.dirname(p)
        except Exception:
            pass
        return None

    def _find_adb(self):
        c = []
        d = self._running_ld_dir()
        if d:
            c.append(os.path.join(d, "adb.exe"))
        for drive in "CDEFG":
            c += [rf"{drive}:\LDPlayer\LDPlayer9\adb.exe",
                  rf"{drive}:\Program Files\LDPlayer\LDPlayer9\adb.exe",
                  rf"{drive}:\LDPlayer9\adb.exe"]
        c.append(os.path.join(BASE_DIR, "adb.exe"))
        c.append(shutil.which("adb") or "")
        for p in c:
            if p and os.path.exists(p):
                return p
        return "adb"

    def run(self, args, timeout=5):
        try:
            r = subprocess.run([self.path] + args, capture_output=True, text=True,
                               timeout=timeout, creationflags=NOFLAG)
            return r.stdout.strip(), r.stderr.strip()
        except subprocess.TimeoutExpired:
            return "", "TIMEOUT"
        except Exception as e:
            raise ADBError(f"ADB gagal dijalankan ({self.path}): {e}")

    @staticmethod
    def _online(out):
        res = []
        for ln in out.splitlines():
            p = ln.split()
            if len(p) >= 2 and p[1] == "device":
                res.append(p[0])
        return res

    def _scan(self):
        out, _ = self.run(["devices"])
        if "offline" in out:
            self.run(["reconnect", "offline"])
            time.sleep(0.8)
            out, _ = self.run(["devices"])
        on = self._online(out)
        if not on:
            for port in ("127.0.0.1:5555", "127.0.0.1:5557"):
                self.run(["connect", port], timeout=3)
            time.sleep(0.5)
            out, _ = self.run(["devices"])
            on = self._online(out)
        return on

    def _hard_reset(self):
        self.run(["disconnect"], timeout=4)
        self.run(["kill-server"], timeout=5)
        if sys.platform == "win32":
            try:
                subprocess.run(["taskkill", "/F", "/IM", "adb.exe"], capture_output=True,
                               timeout=5, creationflags=NOFLAG)
            except Exception:
                pass
        time.sleep(1.0)
        self.run(["start-server"], timeout=10)
        time.sleep(1.5)

    def connect(self):
        self.run(["start-server"], timeout=8)
        out, _ = self.run(["devices"])
        if "offline" in out:
            self._hard_reset()
        on = self._scan()
        if not on:
            self._hard_reset()
            time.sleep(2.0)
            on = self._scan()
        if not on:
            out, err = self.run(["devices"])
            raise ADBError("LDPlayer tidak terdeteksi.\n"
                           f"  adb yang dipakai: {self.path}\n"
                           f"  hasil 'adb devices': {out.replace(chr(10), ' | ') or '(kosong)'} {err}\n"
                           "  Cek: ADB debugging = Buka koneksi lokal, klik Menyimpan, lalu restart LDPlayer.")
        if self.device not in on:
            self.device = on[0]

    def shell(self, cmd, timeout=3, retry=False):
        out, err = self.run(["-s", self.device, "shell", cmd], timeout=timeout)
        if err == "TIMEOUT":
            return ""
        if retry and ("offline" in err.lower() or "not found" in err.lower()):
            time.sleep(0.8)
            self.connect()
            return self.shell(cmd, timeout=timeout, retry=False)
        return out

    def tap(self, x, y):
        self.shell(f"input tap {x} {y}", retry=True)

    def read_date(self):
        for cmd in ("date +%Y-%m-%d", "su 0 date +%Y-%m-%d"):
            out = self.shell(cmd)
            for ln in reversed(out.splitlines()):
                try:
                    return datetime.strptime(ln.strip(), "%Y-%m-%d")
                except ValueError:
                    continue
        return None

    def set_time(self, dt):
        """Set tanggal lalu verifikasi baca-balik. Return True kalau berhasil."""
        fmt = dt.strftime("%m%d%H%M%Y.%S")
        iso = dt.strftime("%Y-%m-%d %H:%M:%S")
        cmds = (
            f"su 0 date {fmt}",
            f"su -c 'date {fmt}'",
            f"su root date {fmt}",
            f"su 0 date -s '{iso}'",
            f"su -c \"date -s '{iso}'\"",
            f"date {fmt}",
            f"date -s '{iso}'",
        )
        self.last_debug = []
        for cmd in cmds:
            out = self.shell(cmd, timeout=8)
            d = self.read_date()
            self.last_debug.append(f"{cmd} -> {out[:80] or '(kosong)'} | tanggal sekarang: {d.date() if d else '?'}")
            if d and d.date() == dt.date():
                self.shell("su 0 am broadcast -a android.intent.action.TIME_SET", timeout=6)
                return True
        return False

    def set_auto_time(self, on):
        v = "1" if on else "0"
        self.shell(f"su 0 settings put global auto_time {v}")
        self.shell(f"su 0 settings put global auto_time_zone {v}")

    def set_wifi(self, on):
        self.shell(f"su 0 svc wifi {'enable' if on else 'disable'}")

    def restart_app(self):
        self.shell(f"am force-stop {PACKAGE}")
        time.sleep(0.8)
        self.shell(f"monkey -p {PACKAGE} -c android.intent.category.LAUNCHER 1", timeout=4)


# ---------------------------------------------------------------- FARMER
class Farmer:
    MAX_DATE = datetime(2037, 12, 1)

    def __init__(self, adb, cfg, log, progress, on_finish):
        self.adb, self.cfg = adb, cfg
        self.log, self.progress, self.on_finish = log, progress, on_finish
        self.running = False

    def _sleep(self, sec):
        for _ in range(max(1, int(sec * 5))):
            if not self.running:
                return False
            time.sleep(0.2)
        return self.running

    def _taps(self):
        c = self.cfg
        self.adb.tap(c["skip_x"], c["skip_y"])               # SKIP BONUS / klaim
        if not self._sleep(0.7):
            return False
        if c["use_acc"]:
            self.adb.tap(c["acc_x"], c["acc_y"])             # centang hijau
            if not self._sleep(0.7):
                return False
        if c["use_tri"]:
            self.adb.tap(c["tri_x"], c["tri_y"])             # tombol segitiga
            if not self._sleep(0.7):
                return False
        return True

    def run(self):
        self.running = True
        c = self.cfg
        step = 1 if c["mode"] == "streak" else 2
        total = c["cycles"]
        try:
            self.log("[INIT] Menghubungkan ke LDPlayer...")
            self.adb.connect()
            cur = (self.adb.read_date() or datetime.now()).replace(hour=8, minute=0, second=0)
            self.adb.set_wifi(False)
            self.adb.set_auto_time(False)
            sd = (c.get("start_date") or "").strip()
            if sd:
                cur = datetime.strptime(sd, "%Y-%m-%d").replace(hour=8, minute=0, second=0)
                if not self.adb.set_time(cur):
                    self.log("[ERROR] Gagal set tanggal mulai. Root LDPlayer = ON & klik IZINKAN di popup Superuser.")
                    for ln in getattr(self.adb, "last_debug", []):
                        self.log("   " + ln)
                    return
                self.log(f"[INIT] Tanggal Android diset ke {cur:%Y-%m-%d}")
                if not self._sleep(1.4):
                    return
            self.log(f"[INIT] Mulai dari tanggal Android: {cur:%Y-%m-%d} | adb: {self.adb.path}")

            if not self._taps():
                return
            n = 0
            while self.running and (total == 0 or n < total):
                n += 1
                cur += timedelta(days=step)
                if cur >= self.MAX_DATE:
                    self.log("[WARN] Batas kalender Android (2037) tercapai.")
                    break
                if not self.adb.set_time(cur):
                    self.log("[ERROR] Gagal ubah tanggal. Root LDPlayer = ON & klik IZINKAN di popup Superuser.")
                    for ln in getattr(self.adb, "last_debug", []):
                        self.log("   " + ln)
                    break
                if not self._sleep(1.4):
                    break
                self.log(f"[SIKLUS {n}{'/' + str(total) if total else ''}] {cur:%Y-%m-%d} (+{step} hari)")
                if not self._taps():
                    break
                self.progress(n, total)
            self.log("[STOP] Dihentikan." if not self.running else "[DONE] Selesai!")
        except ADBError as e:
            self.log(f"[ERROR] {e}")
        except Exception as e:
            self.log(f"[ERROR] {e}")
        finally:
            self.running = False
            self.on_finish()

    def stop(self):
        self.running = False


# ---------------------------------------------------------------- GUI
class App:
    def __init__(self, root):
        self.root = root
        root.title("ABT Automator - LDPlayer 9")
        root.geometry("640x640")
        self.cfg = self._load()
        self.farmer = None
        self._build()

    def _load(self):
        cfg = dict(DEFAULT_CONFIG)
        try:
            with open(CONFIG_FILE) as f:
                cfg.update(json.load(f))
        except Exception:
            pass
        return cfg

    def _save(self):
        try:
            c = self.cfg
            c["adb_address"] = self.v_addr.get().strip() or "emulator-5554"
            for k in ("skip_x", "skip_y", "acc_x", "acc_y", "tri_x", "tri_y"):
                c[k] = int(self.v[k].get())
            c["cycles"] = max(0, min(int(self.v_cyc.get() or 0), 3650))
            c["mode"] = self.v_mode.get()
            c["use_acc"] = bool(self.v_acc.get())
            c["use_tri"] = bool(self.v_tri.get())
            sd = self.v_date.get().strip()
            if sd:
                datetime.strptime(sd, "%Y-%m-%d")
            c["start_date"] = sd
            with open(CONFIG_FILE, "w") as f:
                json.dump(c, f, indent=2)
            return True
        except ValueError:
            self.log("[ERROR] Koordinat & siklus harus angka, tanggal format YYYY-MM-DD (contoh 2026-12-14).")
            return False

    def _coord_row(self, parent, row, label, kx, ky):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=3)
        box = ttk.Frame(parent)
        box.grid(row=row, column=1, sticky="w")
        self.v[kx] = tk.StringVar(value=str(self.cfg[kx]))
        self.v[ky] = tk.StringVar(value=str(self.cfg[ky]))
        ttk.Entry(box, textvariable=self.v[kx], width=6).pack(side="left")
        ttk.Label(box, text=" , ").pack(side="left")
        ttk.Entry(box, textvariable=self.v[ky], width=6).pack(side="left")
        ttk.Button(box, text="Tes", width=5,
                   command=lambda: self._test(kx, ky)).pack(side="left", padx=8)

    def _build(self):
        pad = {"padx": 10, "pady": 5}
        self.v = {}

        f = ttk.LabelFrame(self.root, text="Koneksi & Koordinat (layar emulator 1600x900)")
        f.pack(fill="x", **pad)
        ttk.Label(f, text="ADB Address:").grid(row=0, column=0, sticky="w", padx=8, pady=3)
        self.v_addr = tk.StringVar(value=self.cfg["adb_address"])
        ttk.Entry(f, textvariable=self.v_addr, width=22).grid(row=0, column=1, sticky="w")
        self._coord_row(f, 1, "SKIP BONUS:", "skip_x", "skip_y")
        self._coord_row(f, 2, "Centang hijau (ACC):", "acc_x", "acc_y")
        self._coord_row(f, 3, "Tombol segitiga:", "tri_x", "tri_y")

        m = ttk.LabelFrame(self.root, text="Mode")
        m.pack(fill="x", **pad)
        self.v_mode = tk.StringVar(value=self.cfg["mode"])
        ttk.Radiobutton(m, text="7-Day Full Streak (+1 hari berurutan)",
                        variable=self.v_mode, value="streak").pack(anchor="w", padx=8)
        ttk.Radiobutton(m, text="Gems Only (+2 hari)",
                        variable=self.v_mode, value="gems").pack(anchor="w", padx=8)
        self.v_acc = tk.BooleanVar(value=self.cfg["use_acc"])
        self.v_tri = tk.BooleanVar(value=self.cfg["use_tri"])
        ttk.Checkbutton(m, text="Auto klik centang hijau (ACC training / tutup pop-up)",
                        variable=self.v_acc).pack(anchor="w", padx=8)
        ttk.Checkbutton(m, text="Auto klik tombol segitiga (training)",
                        variable=self.v_tri).pack(anchor="w", padx=8)
        db = ttk.Frame(m)
        db.pack(fill="x", padx=8, pady=3)
        ttk.Label(db, text="Tanggal mulai (YYYY-MM-DD, kosong = tanggal Android sekarang):").pack(side="left")
        self.v_date = tk.StringVar(value=self.cfg.get("start_date", ""))
        ttk.Entry(db, textvariable=self.v_date, width=12).pack(side="left", padx=6)
        ttk.Button(db, text="Hari ini", width=8,
                   command=lambda: self.v_date.set(datetime.now().strftime("%Y-%m-%d"))).pack(side="left")
        cb = ttk.Frame(m)
        cb.pack(fill="x", padx=8, pady=5)
        ttk.Label(cb, text="Jumlah siklus (0 = AFK terus sampai STOP):").pack(side="left")
        self.v_cyc = tk.StringVar(value=str(self.cfg["cycles"]))
        ttk.Entry(cb, textvariable=self.v_cyc, width=7).pack(side="left", padx=6)

        b = ttk.Frame(self.root)
        b.pack(fill="x", **pad)
        self.b_start = ttk.Button(b, text="▶ START", command=self.start)
        self.b_stop = ttk.Button(b, text="⏹ STOP", command=self.stop, state="disabled")
        self.b_sync = ttk.Button(b, text="🔄 Reset Tanggal", command=self.sync)
        self.b_wifi = ttk.Button(b, text="🌐 Wi-Fi ON", command=self.wifi)
        for w in (self.b_start, self.b_stop, self.b_sync, self.b_wifi):
            w.pack(side="left", expand=True, fill="x", padx=2)

        lf = ttk.LabelFrame(self.root, text="Log")
        lf.pack(fill="both", expand=True, **pad)
        self.box = scrolledtext.ScrolledText(lf, height=10, font=("Consolas", 9), state="disabled")
        self.box.pack(fill="both", expand=True, padx=5, pady=5)

    # ---- helpers
    def log(self, msg):
        def w():
            self.box.configure(state="normal")
            self.box.insert("end", msg + "\n")
            self.box.see("end")
            self.box.configure(state="disabled")
        self.root.after(0, w)

    def progress(self, n, total):
        t = f"{n}/{total}" if total else str(n)
        self.root.after(0, lambda: self.root.title(f"ABT Automator - Siklus {t}"))

    def finished(self):
        def w():
            self.b_start.configure(state="normal")
            self.b_stop.configure(state="disabled")
            self.b_sync.configure(state="normal")
            self.b_wifi.configure(state="normal")
            self.root.title("ABT Automator - LDPlayer 9")
        self.root.after(0, w)

    def _bg(self, fn):
        threading.Thread(target=fn, daemon=True).start()

    # ---- actions
    def _test(self, kx, ky):
        if not self._save():
            return
        def w():
            try:
                a = ADB(self.cfg["adb_address"])
                a.connect()
                a.tap(self.cfg[kx], self.cfg[ky])
                self.log(f"[TES] Klik ({self.cfg[kx]}, {self.cfg[ky]})")
            except Exception as e:
                self.log(f"[ERROR] {e}")
        self._bg(w)

    def start(self):
        if not self._save():
            return
        self.b_start.configure(state="disabled")
        self.b_stop.configure(state="normal")
        self.b_sync.configure(state="disabled")
        self.b_wifi.configure(state="disabled")
        self.farmer = Farmer(ADB(self.cfg["adb_address"]), dict(self.cfg),
                             self.log, self.progress, self.finished)
        self._bg(self.farmer.run)

    def stop(self):
        if self.farmer:
            self.farmer.stop()
            self.log("[INFO] Menghentikan...")

    def sync(self):
        if not self._save():
            return
        def w():
            try:
                a = ADB(self.cfg["adb_address"])
                a.connect()
                now = datetime.now()
                a.set_time(now)
                a.set_auto_time(True)
                a.set_wifi(False)
                a.restart_app()
                self.log(f"[SYNC] Tanggal kembali ke {now:%Y-%m-%d %H:%M}, game di-restart.")
            except Exception as e:
                self.log(f"[ERROR] {e}")
        self._bg(w)

    def wifi(self):
        if not self._save():
            return
        def w():
            try:
                a = ADB(self.cfg["adb_address"])
                a.connect()
                a.set_wifi(True)
                self.log("[WIFI] Wi-Fi ON. Lakukan sync/cloud save di game.")
            except Exception as e:
                self.log(f"[ERROR] {e}")
        self._bg(w)


if __name__ == "__main__":
    r = tk.Tk()
    App(r)
    r.mainloop()
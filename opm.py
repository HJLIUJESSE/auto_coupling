import socket
import threading
import time


class MAP300_OPM:
    def __init__(self, ip, port, timeout=5):
        self.ip = ip
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.settimeout(timeout)
        self.sock.connect((self.ip, self.port))

    def write(self, cmd):
        full_cmd = (cmd + "\r\n").encode("utf-8")
        self.sock.sendall(full_cmd)

    def query(self, cmd, size=1024):
        self.write(cmd)
        data = self.sock.recv(size).decode("utf-8").strip()
        return data

    def get_power(self, device=1):
        res = self.query(f":READ:POW? {device}")
        if "---" in res:
            return -999.0
        if "+++" in res:
            return 999.0
        try:
            return float(res)
        except ValueError:
            return res

    def close(self):
        self.sock.close()


class PowerMonitor(threading.Thread):
    def __init__(self, opm, device=1, interval_s=0.2):
        super().__init__(daemon=True)
        self.opm = opm
        self.device = device
        self.interval_s = interval_s
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._latest_power = None
        self._latest_ts = 0.0

    def run(self):
        while not self._stop_event.is_set():
            try:
                pwr = self.opm.get_power(self.device)
                with self._lock:
                    self._latest_power = pwr
                    self._latest_ts = time.time()
            except Exception:
                pass
            time.sleep(self.interval_s)

    def stop(self):
        self._stop_event.set()

    def latest(self):
        with self._lock:
            return self._latest_power, self._latest_ts

"""自动变化模拟：按模式定时改 holding 寄存器值。后台线程运行。

modes:
- off    停止 / stop
- inc    每拍 +1（各寄存器独立递增，溢出回绕）/ increment, wraps on overflow
- wave   正弦波 0~10000 / sine wave
- random 随机 0~65535 / random
"""
import math
import random
import threading


class Simulator:
    def __init__(self, store):
        self.store = store
        self._thread = None
        self._stop = threading.Event()
        self.mode = "off"
        self.interval = 1.0
        self.unit_id = 1
        self._tick = 0

    def start(self, mode, interval, unit_id):
        self.stop()
        if mode == "off":
            return
        self.mode = mode
        self.interval = max(0.1, interval)
        self.unit_id = unit_id
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        self.mode = "off"

    def status(self):
        return {"active": self.mode != "off", "mode": self.mode,
                "interval": self.interval, "unit_id": self.unit_id}

    def _run(self):
        while not self._stop.wait(self.interval):
            self._tick += 1
            self._apply()

    def _apply(self):
        store, uid = self.store, self.unit_id
        for addr in store.holding_addresses(uid):
            cur = store.read_holding(uid, addr)
            if self.mode == "inc":
                store.write_holding(uid, addr, (cur + 1) & 0xFFFF)
            elif self.mode == "wave":
                val = int((math.sin(self._tick * 0.3) * 0.5 + 0.5) * 10000) & 0xFFFF
                store.write_holding(uid, addr, val)
            elif self.mode == "random":
                store.write_holding(uid, addr, random.randint(0, 0xFFFF))

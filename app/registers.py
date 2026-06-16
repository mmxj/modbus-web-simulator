"""线程安全的寄存器存储，支持多 unit-id。每个 unit 有 4 种区。

Thread-safe register storage backing multiple Modbus slave units.
Each unit holds four regions: holding / input / coil / discrete.

地址键统一为 int —— 从 config.json 加载时 JSON 对象键是字符串，
构造时强制转换，避免 str/int 键不匹配的坑。
"""
import threading

UNIT16_MAX = 0xFFFF


def _int_keys(d):
    """把 dict 的键强制转成 int（兼容 config.json 的字符串键）。"""
    return {int(k): v for k, v in (d or {}).items()}


class RegisterStore:
    def __init__(self, units):
        # units: [{"unit_id":1, "holding_registers":{...}, "input_registers":{},
        #          "coils":{}, "discrete_inputs":{}}]
        self._lock = threading.RLock()
        self._units = {}
        for u in units:
            uid = int(u["unit_id"])
            self._units[uid] = {
                "holding": _int_keys(u.get("holding_registers", {})),
                "input": _int_keys(u.get("input_registers", {})),
                "coil": _int_keys(u.get("coils", {})),
                "discrete": _int_keys(u.get("discrete_inputs", {})),
            }

    def _ensure_unit(self, uid):
        if uid not in self._units:
            self._units[uid] = {"holding": {}, "input": {}, "coil": {}, "discrete": {}}
        return self._units[uid]

    def list_unit_ids(self):
        with self._lock:
            return list(self._units.keys())

    def holding_addresses(self, uid):
        """返回某 unit 当前所有 holding 地址（供模拟器遍历）。"""
        with self._lock:
            return list(self._units.get(uid, {}).get("holding", {}).keys())

    def add_unit(self, uid, holding=None, input=None, coil=None, discrete=None):
        """新增/合并一个从站 unit（运行时）。键可为 str/int（来自 JSON 或代码）。"""
        with self._lock:
            uid = int(uid)
            u = self._ensure_unit(uid)
            for region, vals in (("holding", holding), ("input", input),
                                 ("coil", coil), ("discrete", discrete)):
                if vals:
                    u[region].update(_int_keys(vals))
            return uid

    def remove_unit(self, uid):
        """删除一个从站 unit。返回是否删除成功。"""
        with self._lock:
            return self._units.pop(int(uid), None) is not None

    # ---- holding (FC3 读 / FC6, FC16 写) ----
    def read_holding(self, uid, addr):
        with self._lock:
            return self._units.get(uid, {}).get("holding", {}).get(addr, 0) & UNIT16_MAX

    def read_holding_batch(self, uid, addr, count):
        with self._lock:
            h = self._units.get(uid, {}).get("holding", {})
            return [h.get(addr + i, 0) & UNIT16_MAX for i in range(count)]

    def write_holding(self, uid, addr, value):
        with self._lock:
            self._ensure_unit(uid)["holding"][addr] = value & UNIT16_MAX

    def write_holding_batch(self, uid, addr, values):
        with self._lock:
            h = self._ensure_unit(uid)["holding"]
            for i, v in enumerate(values):
                h[addr + i] = v & UNIT16_MAX

    # ---- input (FC4 读；只读，但允许模拟器内部写) ----
    def read_input(self, uid, addr):
        with self._lock:
            return self._units.get(uid, {}).get("input", {}).get(addr, 0) & UNIT16_MAX

    def read_input_batch(self, uid, addr, count):
        with self._lock:
            inp = self._units.get(uid, {}).get("input", {})
            return [inp.get(addr + i, 0) & UNIT16_MAX for i in range(count)]

    def write_input(self, uid, addr, value):
        with self._lock:
            self._ensure_unit(uid)["input"][addr] = value & UNIT16_MAX

    # ---- coils (FC1 读 / FC5, FC15 写) ----
    def read_coil(self, uid, addr):
        with self._lock:
            return self._units.get(uid, {}).get("coil", {}).get(addr, 0) & 1

    def write_coil(self, uid, addr, value):
        with self._lock:
            self._ensure_unit(uid)["coil"][addr] = value & 1

    # ---- discrete inputs (FC2 读) ----
    def read_discrete(self, uid, addr):
        with self._lock:
            return self._units.get(uid, {}).get("discrete", {}).get(addr, 0) & 1

    def write_discrete(self, uid, addr, value):
        with self._lock:
            self._ensure_unit(uid)["discrete"][addr] = value & 1

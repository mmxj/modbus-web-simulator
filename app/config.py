"""默认配置。可被 CONFIG_PATH 指向的 config.json 覆盖。"""
import json
import os

DEFAULT_CONFIG = {
    "modbus_port": 5020,          # Modbus-TCP 监听端口 / Modbus-TCP listen port
    "rtu_tcp_port": 5021,         # Modbus-RTU over TCP 端口 / RTU-over-TCP port
    "web_port": 8080,             # Web/API 端口 / Web console + REST API port
    "units": [                    # 初始从站列表 / initial slave units
        {
            "unit_id": 1,
            "holding_registers": {0: 2576, 1: 0, 2: 270, 6: 35, 7: 5,
                                  24: 1, 25: 15, 26: 40, 27: 51,
                                  304: 8888, 305: 9999},
            "input_registers": {0: 100, 1: 200, 300: 555},
            "coils": {0: 0},
            "discrete_inputs": {0: 0, 1: 1},
        }
    ],
}


def load_config():
    """优先读环境变量 CONFIG_PATH 指向的 config.json，否则用默认。

    Prefer the JSON file at env CONFIG_PATH; fall back to DEFAULT_CONFIG.
    """
    path = os.environ.get("CONFIG_PATH", "config.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return DEFAULT_CONFIG

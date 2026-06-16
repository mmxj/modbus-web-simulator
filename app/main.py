"""入口：后台线程跑两个 Modbus server（MBAP/TCP + RTU-over-TCP），主线程跑 uvicorn Web。

三个 server 各自在独立线程的独立 asyncio loop 中运行（互不共享 loop）。
"""
import asyncio
import threading

import uvicorn

from app.config import load_config
from app.registers import RegisterStore
from app.modbus_server import run_modbus_server, run_rtu_tcp_server
from app.web_api import create_app


def start_server_in_thread(coro_fn, *args, name="server"):
    """在新线程的独立 asyncio loop 中运行一个 server 协程。"""
    def _run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(coro_fn(*args))
        except Exception as e:  # noqa: BLE001
            print(f"{name} 异常 / error:", e)

    t = threading.Thread(target=_run, daemon=True, name=name)
    t.start()
    return t


def main():
    cfg = load_config()
    store = RegisterStore(units=cfg["units"])

    # 后台线程 1：Modbus-TCP（MBAP）
    start_server_in_thread(run_modbus_server, store, cfg["modbus_port"], name="modbus-tcp")
    print(f"Modbus-TCP (MBAP)    0.0.0.0:{cfg['modbus_port']}  (units={store.list_unit_ids()})")

    # 后台线程 2：Modbus-RTU over TCP
    rtu_port = cfg.get("rtu_tcp_port", 5021)
    start_server_in_thread(run_rtu_tcp_server, store, rtu_port, name="modbus-rtu-tcp")
    print(f"Modbus-RTU over TCP  0.0.0.0:{rtu_port}")

    # 主线程：Web 控制台 + REST API
    app = create_app(store, {"modbus": cfg["modbus_port"],
                             "rtu": cfg.get("rtu_tcp_port", 5021),
                             "web": cfg["web_port"]})
    print(f"Web console          http://0.0.0.0:{cfg['web_port']}")
    uvicorn.run(app, host="0.0.0.0", port=cfg["web_port"])


if __name__ == "__main__":
    main()

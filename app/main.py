"""入口：后台线程跑 pymodbus(asyncio) server，主线程跑 uvicorn Web。

Modbus server 用 asyncio，uvicorn 也是 asyncio，两者不能共享事件循环，
所以把 Modbus server 放到独立线程的独立 loop 里。
"""
import asyncio
import threading

import uvicorn

from app.config import load_config
from app.registers import RegisterStore
from app.modbus_server import run_modbus_server
from app.web_api import create_app


def start_modbus_in_thread(store, port):
    """在新线程的独立 asyncio loop 中运行 Modbus server。"""
    def _run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(run_modbus_server(store, port))
        except Exception as e:  # noqa: BLE001
            print("Modbus server 异常 / error:", e)

    t = threading.Thread(target=_run, daemon=True, name="modbus-server")
    t.start()
    return t


def main():
    cfg = load_config()
    store = RegisterStore(units=cfg["units"])

    # 后台线程：Modbus-TCP server
    start_modbus_in_thread(store, cfg["modbus_port"])
    print(f"Modbus-TCP server  0.0.0.0:{cfg['modbus_port']}  (units={store.list_unit_ids()})")

    # 主线程：Web 控制台 + REST API
    app = create_app(store)
    print(f"Web console        http://0.0.0.0:{cfg['web_port']}")
    uvicorn.run(app, host="0.0.0.0", port=cfg["web_port"])


if __name__ == "__main__":
    main()

"""验证运行时新增 unit 能被 Modbus 服务（DynamicServerContext 动态路由）。

启动 TCP(5050)+RTU(5051) server（初始只有 unit1），运行时 store.add_unit(7)，
用 Modbus 客户端读 slave=7 → 期望读到新值。证明 API 新增的从站无需重启即可被访问。

运行: .venv/Scripts/python.exe scripts/verify_add_unit_modbus.py
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asyncio
from pymodbus.client import AsyncModbusTcpClient
from pymodbus.framer import Framer
from app.registers import RegisterStore
from app.modbus_server import run_modbus_server, run_rtu_tcp_server


async def main():
    store = RegisterStore(units=[{"unit_id": 1, "holding_registers": {0: 111}}])
    tcp = asyncio.create_task(run_modbus_server(store, 5050))
    rtu = asyncio.create_task(run_rtu_tcp_server(store, 5051))
    await asyncio.sleep(1.0)

    store.add_unit(7, holding={0: 7777})   # 运行时新增 unit 7

    ct = AsyncModbusTcpClient("127.0.0.1", 5050)
    cr = AsyncModbusTcpClient("127.0.0.1", 5051, framer=Framer.RTU)
    await ct.connect()
    await cr.connect()
    try:
        vt = (await ct.read_holding_registers(address=0, count=1, slave=7)).registers[0]
        vr = (await cr.read_holding_registers(address=0, count=1, slave=7)).registers[0]
        print(f"TCP slave7 addr0 = {vt} (期望 7777)")
        print(f"RTU slave7 addr0 = {vr} (期望 7777)")
        print("RESULT:", "PASS" if vt == 7777 and vr == 7777 else "FAIL")
    finally:
        ct.close()
        cr.close()
        tcp.cancel()
        rtu.cancel()
        for t in (tcp, rtu):
            try:
                await t
            except asyncio.CancelledError:
                pass


if __name__ == "__main__":
    asyncio.run(main())

"""集成验证：RTU over TCP server。

启动 MBAP/TCP(5030) + RTU-over-TCP(5031) 两个 server（共享同一 store），
用 RTU-framer TCP client 按 unit_id 读/写，确认：
  1) RTU 多 unit 隔离（unit1=111 / unit2=222）
  2) RTU 写 unit1=999 → MBAP/TCP client 读到 999（共享同一 store）

运行: .venv/Scripts/python.exe scripts/verify_rtu_tcp.py
期望末行: RESULT: PASS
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
    store = RegisterStore(units=[
        {"unit_id": 1, "holding_registers": {0: 111}},
        {"unit_id": 2, "holding_registers": {0: 222}},
    ])
    tcp_task = asyncio.create_task(run_modbus_server(store, 5030))    # MBAP/SOCKET
    rtu_task = asyncio.create_task(run_rtu_tcp_server(store, 5031))   # RTU over TCP
    await asyncio.sleep(1.0)

    rc = AsyncModbusTcpClient("127.0.0.1", 5031, framer=Framer.RTU)   # RTU client
    tc = AsyncModbusTcpClient("127.0.0.1", 5030)                      # MBAP client（默认 SOCKET）
    await rc.connect()
    await tc.connect()
    try:
        r1 = await rc.read_holding_registers(address=0, count=1, slave=1)
        r2 = await rc.read_holding_registers(address=0, count=1, slave=2)
        print(f"[RTU] unit1 addr0 = {r1.registers[0]} (期望 111)")
        print(f"[RTU] unit2 addr0 = {r2.registers[0]} (期望 222)")

        await rc.write_registers(address=0, values=[999], slave=1)
        tr = await tc.read_holding_registers(address=0, count=1, slave=1)
        print(f"[TCP] unit1 addr0 写后 = {tr.registers[0]} (期望 999，共享store)")

        ok = (r1.registers[0] == 111 and r2.registers[0] == 222 and tr.registers[0] == 999)
        print("RESULT:", "PASS" if ok else "FAIL")
    finally:
        rc.close()
        tc.close()
        tcp_task.cancel()
        rtu_task.cancel()
        for t in (tcp_task, rtu_task):
            try:
                await t
            except asyncio.CancelledError:
                pass


if __name__ == "__main__":
    asyncio.run(main())

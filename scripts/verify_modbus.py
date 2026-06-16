"""集成验证：启动 server，用 client 按 unit_id 读/写，确认多 unit 隔离。

Task 3 的硬门槛脚本。运行:
    .venv/Scripts/python.exe scripts/verify_modbus.py

期望输出末行: RESULT: PASS
（unit1 addr0=111, unit2 addr0=222, 写 unit1 后 unit1=999 且 unit2 仍=222）
"""
import os
import sys
# 让脚本可从任意目录运行：把项目根加入 sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asyncio
from app.registers import RegisterStore
from app.modbus_server import run_modbus_server
from pymodbus.client import AsyncModbusTcpClient


async def main():
    store = RegisterStore(units=[
        {"unit_id": 1, "holding_registers": {0: 111}},
        {"unit_id": 2, "holding_registers": {0: 222}},
    ])
    server_task = asyncio.create_task(run_modbus_server(store, 5021))
    await asyncio.sleep(1.0)  # 等 server 起来

    c = AsyncModbusTcpClient("127.0.0.1", 5021)
    await c.connect()
    try:
        r1 = await c.read_holding_registers(address=0, count=1, slave=1)
        r2 = await c.read_holding_registers(address=0, count=1, slave=2)
        v1, v2 = r1.registers[0], r2.registers[0]
        print(f"unit1 addr0 = {v1} (期望 111)")
        print(f"unit2 addr0 = {v2} (期望 222)")

        # 写 unit1 addr0=999，确认隔离
        await c.write_registers(address=0, values=[999], slave=1)
        r1b = await c.read_holding_registers(address=0, count=1, slave=1)
        r2b = await c.read_holding_registers(address=0, count=1, slave=2)
        print(f"unit1 addr0 写后 = {r1b.registers[0]} (期望 999)")
        print(f"unit2 addr0 写unit1后 = {r2b.registers[0]} (期望 222，隔离)")

        ok = (v1 == 111 and v2 == 222
              and r1b.registers[0] == 999 and r2b.registers[0] == 222)
        print("RESULT:", "PASS" if ok else "FAIL")
    finally:
        c.close()
        server_task.cancel()
        try:
            await server_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    asyncio.run(main())

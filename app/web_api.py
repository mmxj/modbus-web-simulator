"""FastAPI Web API + 页面路由。操作 RegisterStore。

REST API 路由（Task 4）：
- GET  /api/units                                  列出所有从站
- GET  /api/unit/{uid}/holding/{addr}              读单个 holding 寄存器
- PUT  /api/unit/{uid}/holding/{addr}              改单个 holding 寄存器
- GET  /api/unit/{uid}/holding?start=&count=       批量读 holding

后续 Task 5 挂载模板/静态文件 + 根路由；Task 6 加 /api/simulator。
"""
from fastapi import FastAPI, HTTPException
from app.registers import RegisterStore


def create_app(store: RegisterStore) -> FastAPI:
    app = FastAPI(title="Modbus Web Simulator")

    @app.get("/api/units")
    def list_units():
        return {"unit_ids": store.list_unit_ids()}

    @app.get("/api/unit/{unit_id}/holding/{address}")
    def get_holding(unit_id: int, address: int):
        return {"address": address, "value": store.read_holding(unit_id, address)}

    @app.put("/api/unit/{unit_id}/holding/{address}")
    def put_holding(unit_id: int, address: int, body: dict):
        if "value" not in body:
            raise HTTPException(status_code=400, detail="缺少 value 字段 / missing 'value'")
        store.write_holding(unit_id, address, int(body["value"]))
        return {"address": address, "value": store.read_holding(unit_id, address)}

    @app.get("/api/unit/{unit_id}/holding", response_model=None)
    def list_holding(unit_id: int, start: int = 0, count: int = 20):
        count = max(0, min(count, 1000))  # 上限防滥用 / cap to avoid abuse
        return {"values": store.read_holding_batch(unit_id, start, count)}

    return app

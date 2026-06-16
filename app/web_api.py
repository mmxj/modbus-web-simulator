"""FastAPI Web API + 页面路由。操作 RegisterStore。

REST API 路由：
- GET  /api/units                                  列出所有从站
- GET  /api/unit/{uid}/holding/{addr}              读单个 holding 寄存器
- PUT  /api/unit/{uid}/holding/{addr}              改单个 holding 寄存器
- GET  /api/unit/{uid}/holding?start=&count=       批量读 holding
- PUT  /api/simulator  / GET /api/simulator        自动变化模拟（Task 6）

页面：GET / 返回 templates/index.html（深色工业控制台）。
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from app.registers import RegisterStore

BASE_DIR = Path(__file__).resolve().parent


def create_app(store: RegisterStore) -> FastAPI:
    app = FastAPI(title="Modbus Web Simulator")

    # ---- 静态资源 + 模板 / static + templates ----
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        return templates.TemplateResponse("index.html", {"request": request})

    # ---- 寄存器 API / register API ----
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

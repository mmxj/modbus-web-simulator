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


def create_app(store: RegisterStore, ports: dict | None = None) -> FastAPI:
    app = FastAPI(title="Modbus Web Simulator")
    ports = ports or {"modbus": 5020, "rtu": 5021, "web": 8080}

    # 静态资源不缓存：避免改了 app.js/style.css 后浏览器仍用旧版（“点了没反应”的常见根因）
    @app.middleware("http")
    async def nocache_static(request: Request, call_next):
        resp = await call_next(request)
        if request.url.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return resp

    # ---- 静态资源 + 模板 / static + templates ----
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

    # ---- 自动变化模拟器 / auto simulator ----
    from app.simulator import Simulator
    sim = Simulator(store)

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        return templates.TemplateResponse(request, "index.html")

    # ---- 服务信息 / server info（供界面显示连接端口）----
    @app.get("/api/info")
    def info():
        return {"modbus_port": ports["modbus"], "rtu_tcp_port": ports["rtu"], "web_port": ports["web"]}

    # ---- 从站管理 / unit management（运行时增删）----
    @app.get("/api/units")
    def list_units():
        return {"unit_ids": store.list_unit_ids()}

    @app.post("/api/units/{unit_id}")
    def add_unit(unit_id: int, body: dict = None):
        if not (1 <= unit_id <= 247):
            raise HTTPException(status_code=400, detail="unit_id 必须在 1..247 / must be 1..247")
        body = body or {}
        store.add_unit(unit_id,
                       holding=body.get("holding_registers"),
                       input=body.get("input_registers"),
                       coil=body.get("coils"),
                       discrete=body.get("discrete_inputs"))
        return {"unit_ids": store.list_unit_ids()}

    @app.delete("/api/units/{unit_id}")
    def delete_unit(unit_id: int):
        if not store.remove_unit(unit_id):
            raise HTTPException(status_code=404, detail="unit 不存在 / unit not found")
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

    # ---- 模拟器 API / simulator API ----
    @app.put("/api/simulator")
    def set_simulator(body: dict):
        mode = body.get("mode", "off")
        interval = float(body.get("interval", 1))
        unit_id = int(body.get("unit_id", 1))
        sim.start(mode, interval, unit_id)
        return sim.status()

    @app.get("/api/simulator")
    def get_simulator():
        return sim.status()

    return app

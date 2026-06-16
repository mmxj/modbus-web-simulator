# Modbus Web 模拟器 · Modbus Web Simulator

[中文](#中文) ｜ [English](#english)

> 带浏览器控制台的 Modbus-TCP 设备模拟器 —— 单 Docker 镜像，一行启动。
> A Modbus-TCP device simulator with a browser control console — single Docker image, one command to run.

---

## 中文

### 这是什么
在浏览器里实时读取/修改 Modbus 寄存器，同时对外提供标准 Modbus-TCP 服务（可被任意 Modbus 客户端 / PLC / 上位机读取）。Web 改值与 Modbus 协议读写**共享同一份内存寄存器，实时联动**。

适合：Modbus 设备 / 网关开发调试、协议演示、教学、没有真实设备时的占位模拟。

### 功能
- 🖥️ **浏览器控制台**：表格展示寄存器、点击改值、1s 自动刷新、值变化高亮
- 🏭 **多从站**：多 unit-id 隔离，各自独立的 holding/input/coil/discrete 区
- 📈 **自动变化模拟**：递增 / 正弦波 / 随机，可配间隔
- 🔌 **标准 Modbus-TCP**：FC1/2/3/4 读，FC5/6/15/16 写
- 🔌 **Modbus-RTU over TCP**：5021 端口提供 RTU 帧（二进制+CRC）模拟，供「RTU over TCP」模式客户端接入，与 TCP 端口共享同一份寄存器
- 🐳 **单镜像部署**：`docker run` 一行启动
- 🌙 **深色工业风 UI**：设计令牌、`tabular-nums`、无障碍、`prefers-reduced-motion`

### 快速启动
```bash
docker run -d --name modbus-sim -p 5020:5020 -p 5021:5021 -p 8080:8080 modbus-web-sim:latest
```
打开浏览器：http://localhost:8080 （Web 控制台，顶部显示连接地址）
Modbus-TCP 连接：`127.0.0.1:5020`　Modbus-RTU/TCP 连接：`127.0.0.1:5021`（unit_id = 1）

或用 docker-compose：
```bash
docker compose up -d --build
```

### 端口
| 端口 | 用途 |
|---|---|
| 5020 | Modbus-TCP（MBAP）服务 |
| 5021 | Modbus-RTU over TCP（RTU 帧+CRC 走 TCP）|
| 8080 | Web 控制台 + REST API |

### 配置
编辑 `config.json` 改寄存器初值 / 多从站，重启容器生效（docker-compose 已默认挂载 `./config.json`）：
```json
{
  "modbus_port": 5020,
  "web_port": 8080,
  "units": [
    {"unit_id": 1, "holding_registers": {"0": 100, "304": 8888}, "input_registers": {"9": 7}},
    {"unit_id": 2, "holding_registers": {"0": 200}}
  ]
}
```
> JSON 对象的键是字符串（如 `"0"`），程序内部会自动转成 int，无需手动处理。

### Web API
| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/units` | 列出所有从站 unit-id |
| POST | `/api/units/{uid}` | **运行时新增从站**，body 可带初值 `{"holding_registers":{"0":100}}`（无需重启）|
| DELETE | `/api/units/{uid}` | 删除从站 |
| GET | `/api/info` | 服务端口信息（modbus/rtu/web 端口，供界面显示）|
| GET | `/api/unit/{uid}/holding/{addr}` | 读单个 holding 寄存器 |
| PUT | `/api/unit/{uid}/holding/{addr}` | 改值，body `{"value": 123}` |
| GET | `/api/unit/{uid}/holding?start=0&count=20` | 批量读 holding |
| PUT | `/api/simulator` | 自动变化模拟，body `{"mode":"inc","interval":1,"unit_id":1}` |
| GET | `/api/simulator` | 查询模拟器状态 |

`mode` 取值：`off` 关闭 / `inc` 递增 / `wave` 正弦波 / `random` 随机

### RTU over TCP 接入
客户端软件选「Modbus RTU over TCP」模式，连接 `127.0.0.1:5021`，unit_id=1。
（pymodbus 示例：`ModbusTcpClient("127.0.0.1", 5021, framer=Framer.RTU)`）
5020（MBAP/TCP）与 5021（RTU/TCP）**共享同一份寄存器**，Web 控制台改值两边都实时生效。

### 运行时增删从站
- **界面**：点「➕ 新增从站」→ 右侧抽屉填 Unit ID（1–247，可带地址0初值）→ 添加；选中从站点「删除 Del」移除。新从站**立即**在 TCP/RTU 可访问，无需重启。
- **API**：`POST /api/units/{uid}` 新增（body 可带 `{"holding_registers":{"0":100}}`）、`DELETE /api/units/{uid}` 删除。
- **一个从站 = 一份寄存器，TCP 与 RTU 共享**，所以新增时无需（也无法）选协议；两个端口都读到同一个从站。
- ⚠️ 运行时新增是**临时**的，容器重启后回到 `config.json`；要永久保留就写进 `config.json`。

### 本地开发
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
pytest -v            # 运行测试 / run tests
python -m app.main   # 本地启动（需在项目根目录）/ run locally (from repo root)
```

### 工作原理
单进程 Python 服务：
- `pymodbus` 跑 Modbus-TCP server（后台线程 + 独立 asyncio loop），多 unit-id 路由
- `FastAPI` 提供 Web 控制台 + REST API（主线程，uvicorn）
- 两者共享同一个线程安全的 `RegisterStore`（唯一状态真相源）
- 因此 **Web 改值 ≈ 立刻可被 Modbus 客户端读到**（实测：Web 写 12345 → Modbus 协议读出 12345）
- **动态路由**：Modbus server 用 `DynamicServerContext`，任意 unit_id 按需路由到共享 store —— 运行时通过 API 新增的从站无需重启即被 TCP/RTU 服务。

### 部署到其它机器
镜像可导出为 tar 离线拷贝（无需镜像仓库）：
```bash
docker save modbus-web-sim:latest | gzip > modbus-web-sim.tar.gz   # 本机导出
gunzip -c modbus-web-sim.tar.gz | docker load                       # 部署机载入
docker run -d --name modbus-sim --restart unless-stopped \
  -p 5020:5020 -p 5021:5021 -p 8080:8080 -v "$PWD/config.json:/app/config.json" modbus-web-sim:latest
```

### 项目结构
```
app/
  registers.py     线程安全寄存器存储（多 unit）
  modbus_server.py pymodbus server，读写委托 RegisterStore
  web_api.py       FastAPI Web 控制台 + REST API
  simulator.py     自动变化模拟（后台线程）
  main.py          入口：双线程启动 Modbus + Web
  config.py        默认配置 / config.json 加载
  templates/       index.html（深色控制台）
  static/          style.css, app.js
tests/             pytest 单元 + 集成测试
scripts/           verify_modbus.py（Modbus 多 unit 集成验证）
Dockerfile         单镜像
config.json        默认配置
```

### 技术栈
Python 3.11 · pymodbus 3.6.9 · FastAPI + uvicorn · Jinja2 · Docker

---

## English

### What it is
Read and modify Modbus registers in real time from a browser, while exposing a standard Modbus-TCP service that any Modbus client / PLC / SCADA can read. **The Web UI and the Modbus protocol share one in-memory register store, so writes are reflected instantly on both sides.**

Great for: developing/testing Modbus devices or gateways, protocol demos, teaching, and standing in for real hardware.

### Features
- 🖥️ **Browser console**: register table, click-to-edit, 1s auto-refresh, value-change highlight
- 🏭 **Multiple slaves**: per unit-id isolation, each with holding/input/coil/discrete regions
- 📈 **Auto-simulation**: increment / sine wave / random, configurable interval
- 🔌 **Standard Modbus-TCP**: FC1/2/3/4 read, FC5/6/15/16 write
- 🔌 **Modbus-RTU over TCP**: RTU frames (binary+CRC) on port 5021 for "RTU over TCP" clients; shares the same register store as the TCP port
- 🐳 **Single image**: `docker run` in one line
- 🌙 **Dark industrial UI**: design tokens, `tabular-nums`, accessible, `prefers-reduced-motion`

### Quick start
```bash
docker run -d --name modbus-sim -p 5020:5020 -p 5021:5021 -p 8080:8080 modbus-web-sim:latest
```
Open: http://localhost:8080 (Web console; connection endpoints shown at top)
Modbus-TCP connect: `127.0.0.1:5020`  ·  Modbus-RTU/TCP connect: `127.0.0.1:5021` (unit_id = 1)

Or with docker-compose:
```bash
docker compose up -d --build
```

### Ports
| Port | Purpose |
|---|---|
| 5020 | Modbus-TCP (MBAP) server |
| 5021 | Modbus-RTU over TCP (RTU frames+CRC over TCP) |
| 8080 | Web console + REST API |

### Configuration
Edit `config.json` to set initial values / multiple slaves; restart to apply (compose mounts `./config.json` by default):
```json
{
  "modbus_port": 5020,
  "web_port": 8080,
  "units": [
    {"unit_id": 1, "holding_registers": {"0": 100, "304": 8888}, "input_registers": {"9": 7}},
    {"unit_id": 2, "holding_registers": {"0": 200}}
  ]
}
```
> JSON object keys are strings (e.g. `"0"`); they are coerced to int internally — no manual handling needed.

### Web API
| Method | Path | Description |
|---|---|---|
| GET | `/api/units` | list all unit-ids |
| POST | `/api/units/{uid}` | **add a unit at runtime**, body may carry initial values `{"holding_registers":{"0":100}}` (no restart) |
| DELETE | `/api/units/{uid}` | delete a unit |
| GET | `/api/info` | server port info (modbus/rtu/web ports, for the UI) |
| GET | `/api/unit/{uid}/holding/{addr}` | read one holding register |
| PUT | `/api/unit/{uid}/holding/{addr}` | write, body `{"value": 123}` |
| GET | `/api/unit/{uid}/holding?start=0&count=20` | batch read holding |
| PUT | `/api/simulator` | auto-simulate, body `{"mode":"inc","interval":1,"unit_id":1}` |
| GET | `/api/simulator` | simulator status |

`mode`: `off` / `inc` / `wave` / `random`

### RTU over TCP access
Connect with a client in "Modbus RTU over TCP" mode to `127.0.0.1:5021`, unit_id=1.
(pymodbus example: `ModbusTcpClient("127.0.0.1", 5021, framer=Framer.RTU)`)
Ports 5020 (MBAP/TCP) and 5021 (RTU/TCP) **share one register store** — Web console writes are live on both.

### Add or remove units at runtime
- **UI**: click "➕ 新增从站 Add unit" → in the drawer fill Unit ID (1–247, optional addr-0 initial value) → Add; select a unit and click "删除 Del" to remove. A new unit is **immediately** reachable on both TCP and RTU — no restart.
- **API**: `POST /api/units/{uid}` to add (body may carry `{"holding_registers":{"0":100}}`), `DELETE /api/units/{uid}` to remove.
- **A unit is one register store, shared by TCP and RTU** — there's nothing to choose per protocol; both ports read the same unit.
- ⚠️ Runtime adds are **ephemeral** — they reset to `config.json` on container restart. For permanent units, put them in `config.json`.

### Local development
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
pytest -v            # run tests
python -m app.main   # run locally (from repo root)
```

### How it works
A single Python process:
- `pymodbus` runs the Modbus-TCP server (background thread + its own asyncio loop), routing by unit-id
- `FastAPI` serves the Web console + REST API (main thread, uvicorn)
- Both share one thread-safe `RegisterStore` (single source of truth)
- So a **Web write is readable via the Modbus protocol almost immediately** (verified: Web writes 12345 → Modbus client reads 12345)
- **Dynamic routing**: the Modbus server uses a `DynamicServerContext` that routes any unit_id to the shared store on demand, so units added at runtime via the API are served on TCP/RTU with no restart.

### Deploy to another machine
Export the image as a tar for offline transfer (no registry needed):
```bash
docker save modbus-web-sim:latest | gzip > modbus-web-sim.tar.gz   # export on build machine
gunzip -c modbus-web-sim.tar.gz | docker load                       # load on deploy machine
docker run -d --name modbus-sim --restart unless-stopped \
  -p 5020:5020 -p 5021:5021 -p 8080:8080 -v "$PWD/config.json:/app/config.json" modbus-web-sim:latest
```

### Tech stack
Python 3.11 · pymodbus 3.6.9 · FastAPI + uvicorn · Jinja2 · Docker

## License
[MIT](LICENSE)

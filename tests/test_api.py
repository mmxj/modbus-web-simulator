"""Web API 集成测试（FastAPI TestClient）。/ API integration tests."""
from fastapi.testclient import TestClient
from app.registers import RegisterStore
from app.web_api import create_app


def make_client(units=None):
    store = RegisterStore(units=units or [{"unit_id": 1, "holding_registers": {0: 100}}])
    return TestClient(create_app(store)), store


# ---- 读 / read ----
def test_get_holding_register():
    client, _ = make_client([{"unit_id": 1, "holding_registers": {5: 42}}])
    r = client.get("/api/unit/1/holding/5")
    assert r.status_code == 200
    assert r.json() == {"address": 5, "value": 42}


def test_list_units():
    client, _ = make_client([
        {"unit_id": 3, "holding_registers": {}},
        {"unit_id": 7, "holding_registers": {}},
    ])
    r = client.get("/api/units")
    assert r.status_code == 200
    assert sorted(r.json()["unit_ids"]) == [3, 7]


def test_list_holding_batch():
    client, _ = make_client([{"unit_id": 1, "holding_registers": {0: 10, 1: 20, 2: 30}}])
    r = client.get("/api/unit/1/holding?start=0&count=3")
    assert r.status_code == 200
    assert r.json()["values"] == [10, 20, 30]


# ---- 写 / write ----
def test_put_holding_register():
    client, store = make_client([{"unit_id": 1, "holding_registers": {0: 0}}])
    r = client.put("/api/unit/1/holding/0", json={"value": 999})
    assert r.status_code == 200
    assert store.read_holding(1, 0) == 999


def test_put_holding_missing_value_returns_400():
    client, _ = make_client([{"unit_id": 1, "holding_registers": {0: 0}}])
    r = client.put("/api/unit/1/holding/0", json={})
    assert r.status_code == 400


def test_put_holding_clamps_to_uint16():
    client, store = make_client([{"unit_id": 1, "holding_registers": {0: 0}}])
    r = client.put("/api/unit/1/holding/0", json={"value": 70000})
    assert r.status_code == 200
    assert store.read_holding(1, 0) == (70000 & 0xFFFF)


# ---- 页面 + 静态资源 / page + static assets ----
def test_index_page_served():
    client, _ = make_client([{"unit_id": 1, "holding_registers": {0: 1}}])
    r = client.get("/")
    assert r.status_code == 200
    body = r.text
    assert "Modbus Web" in body
    assert "/static/style.css" in body
    assert "/static/app.js" in body


def test_static_assets_served():
    client, _ = make_client([{"unit_id": 1, "holding_registers": {0: 1}}])
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200


# ---- 自动变化模拟器 / simulator ----
def test_simulator_start_and_stop():
    import time
    client, _ = make_client([{"unit_id": 1, "holding_registers": {0: 0, 1: 0}}])
    r = client.put("/api/simulator", json={"mode": "inc", "interval": 0.2, "unit_id": 1})
    assert r.status_code == 200
    assert r.json()["active"] is True
    time.sleep(0.6)   # 让它跑几拍 / let it tick a few times
    r2 = client.get("/api/unit/1/holding/0")
    assert r2.json()["value"] > 0   # 递增了 / incremented
    client.put("/api/simulator", json={"mode": "off", "interval": 1, "unit_id": 1})


def test_simulator_status_default_off():
    client, _ = make_client([{"unit_id": 1, "holding_registers": {0: 0}}])
    r = client.get("/api/simulator")
    assert r.status_code == 200
    assert r.json()["active"] is False


# ---- 服务信息 / info ----
def test_info_endpoint():
    client, _ = make_client([])
    r = client.get("/api/info")
    assert r.status_code == 200
    assert {"modbus_port", "rtu_tcp_port", "web_port"} <= set(r.json())


# ---- 运行时增删从站 / runtime add+remove unit ----
def test_add_unit_via_api():
    client, store = make_client([{"unit_id": 1, "holding_registers": {0: 1}}])
    r = client.post("/api/units/5", json={"holding_registers": {"0": 777}})
    assert r.status_code == 200
    assert 5 in r.json()["unit_ids"]
    assert store.read_holding(5, 0) == 777


def test_add_unit_rejects_invalid_id():
    client, _ = make_client([])
    assert client.post("/api/units/300").status_code == 400
    assert client.post("/api/units/0").status_code == 400


def test_delete_unit():
    client, _ = make_client([
        {"unit_id": 1, "holding_registers": {}},
        {"unit_id": 2, "holding_registers": {}},
    ])
    r = client.delete("/api/units/2")
    assert r.status_code == 200
    assert 2 not in r.json()["unit_ids"]
    assert client.delete("/api/units/2").status_code == 404




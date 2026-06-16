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


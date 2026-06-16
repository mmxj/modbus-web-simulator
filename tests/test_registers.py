"""RegisterStore 单元测试。/ Unit tests for the thread-safe register store."""
import pytest
from app.registers import RegisterStore


# ---- 基本 holding 读写 / basic holding read+write ----
def test_holding_register_read_write():
    store = RegisterStore(units=[{"unit_id": 1, "holding_registers": {0: 100}}])
    assert store.read_holding(1, 0) == 100
    store.write_holding(1, 0, 200)
    assert store.read_holding(1, 0) == 200


def test_uninitialized_register_defaults_zero():
    store = RegisterStore(units=[{"unit_id": 1, "holding_registers": {}}])
    assert store.read_holding(1, 999) == 0


def test_unit_not_exist_returns_zero():
    store = RegisterStore(units=[{"unit_id": 1, "holding_registers": {0: 5}}])
    assert store.read_holding(99, 0) == 0


# ---- 批量 + 多 unit 隔离 / batch + multi-unit isolation ----
def test_read_write_batch_holding():
    store = RegisterStore(units=[{"unit_id": 1, "holding_registers": {0: 10, 1: 20, 2: 30}}])
    assert store.read_holding_batch(1, 0, 3) == [10, 20, 30]
    store.write_holding_batch(1, 0, [100, 200, 300])
    assert store.read_holding_batch(1, 0, 3) == [100, 200, 300]


def test_multiple_units_isolated():
    store = RegisterStore(units=[
        {"unit_id": 1, "holding_registers": {0: 111}},
        {"unit_id": 2, "holding_registers": {0: 222}},
    ])
    assert store.read_holding(1, 0) == 111
    assert store.read_holding(2, 0) == 222
    store.write_holding(1, 0, 999)
    assert store.read_holding(2, 0) == 222   # unit2 不受影响


# ---- 其它区 / other regions ----
def test_input_register_separate_from_holding():
    store = RegisterStore(units=[{"unit_id": 1, "input_registers": {0: 555}}])
    assert store.read_input(1, 0) == 555
    assert store.read_holding(1, 0) == 0     # holding 与 input 独立


def test_coil_and_discrete_single_bit():
    store = RegisterStore(units=[{
        "unit_id": 1,
        "coils": {0: 1, 1: 0},
        "discrete_inputs": {3: 1},
    }])
    assert store.read_coil(1, 0) == 1
    assert store.read_coil(1, 1) == 0
    assert store.read_discrete(1, 3) == 1
    store.write_coil(1, 0, 0)
    assert store.read_coil(1, 0) == 0


# ---- uint16 截断 / clamp ----
def test_value_clamped_to_uint16():
    store = RegisterStore(units=[{"unit_id": 1, "holding_registers": {}}])
    store.write_holding(1, 0, 70000)         # 超 65535
    assert store.read_holding(1, 0) == 70000 & 0xFFFF   # 4464


# ---- 列出 unit ----
def test_list_unit_ids():
    store = RegisterStore(units=[{"unit_id": 5, "holding_registers": {}},
                                 {"unit_id": 8, "holding_registers": {}}])
    assert sorted(store.list_unit_ids()) == [5, 8]


# ---- JSON 字符串键 → int 转换 / str keys (from config.json) coerced to int ----
def test_string_keys_from_json_converted_to_int():
    # 模拟从 config.json 加载：JSON 对象的键是字符串
    store = RegisterStore(units=[{
        "unit_id": 1,
        "holding_registers": {"0": 100, "304": 8888},   # str 键
        "input_registers": {"9": 7},
        "coils": {"2": 1},
        "discrete_inputs": {"5": 1},
    }])
    assert store.read_holding(1, 0) == 100
    assert store.read_holding(1, 304) == 8888
    assert store.read_input(1, 9) == 7
    assert store.read_coil(1, 2) == 1
    assert store.read_discrete(1, 5) == 1

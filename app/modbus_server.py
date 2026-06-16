"""pymodbus Modbus-TCP server，读写委托给 RegisterStore。多 unit-id 由 unit-id 路由。

关键 API 事实（pymodbus 3.6.9，源码已核实）：
- server 处理请求时执行 `context = self.server.context[request.slave_id]`，
  按 unit_id 选取 slave context，再调用该 context 的 getValues/setValues。
- ModbusSlaveContext.getValues/setValues 的签名里 **没有 unit_id 参数**。
所以「单 context 通配所有 unit」的写法拿不到 unit_id。正确做法：
为每个配置的 unit_id 注册一个独立的 BridgeSlaveContext，各自捕获自己的 uid，
把读写委托给同一份共享的 RegisterStore。
"""
from pymodbus.server import StartAsyncTcpServer
from pymodbus.datastore import ModbusServerContext, ModbusSlaveContext
from pymodbus.framer import Framer
from app.registers import RegisterStore


class BridgeSlaveContext(ModbusSlaveContext):
    """单个 unit_id 的 slave context：把读写委托给共享的 RegisterStore。"""

    def __init__(self, store: RegisterStore, unit_id: int):
        super().__init__()          # 占位的内部 store，实际不使用
        self._store = store
        self._uid = unit_id
        self.zero_mode = True       # 地址 0-indexed，不加 1

    def validate(self, fc_as_hex, address, count=1):
        return True                 # 模拟器不限制地址范围

    def getValues(self, fc_as_hex, address, count=1):
        store, uid = self._store, self._uid
        if fc_as_hex in (0x03,):            # holding registers (FC3)
            return [store.read_holding(uid, address + i) for i in range(count)]
        if fc_as_hex in (0x04,):            # input registers (FC4)
            return [store.read_input(uid, address + i) for i in range(count)]
        if fc_as_hex in (0x01,):            # coils (FC1)
            return [bool(store.read_coil(uid, address + i)) for i in range(count)]
        if fc_as_hex in (0x02,):            # discrete inputs (FC2)
            return [bool(store.read_discrete(uid, address + i)) for i in range(count)]
        return [0] * count

    def setValues(self, fc_as_hex, address, values):
        store, uid = self._store, self._uid
        if fc_as_hex in (0x03, 0x06, 0x10, 0x16):     # holding 写 (FC6/FC16; 0x16掩码写也归holding)
            for i, v in enumerate(values):
                store.write_holding(uid, address + i, int(v))
        elif fc_as_hex in (0x05, 0x0F):                # coil 写 (FC5/FC15)
            for i, v in enumerate(values):
                store.write_coil(uid, address + i, 1 if v else 0)


def build_context(store: RegisterStore) -> ModbusServerContext:
    """构造多 unit 的 server context：为每个 unit_id 注册一个 bridge。"""
    slaves = {uid: BridgeSlaveContext(store, uid) for uid in store.list_unit_ids()}
    if not slaves:
        slaves = {1: BridgeSlaveContext(store, 1)}     # 兜底：至少响应 unit 1
    return ModbusServerContext(slaves=slaves, single=False)


def run_modbus_server(store: RegisterStore, port: int):
    """在当前 asyncio loop 中运行 Modbus server（MBAP/SOCKET）。阻塞调用（协程）。"""
    context = build_context(store)
    return StartAsyncTcpServer(context=context, address=("0.0.0.0", port))


def run_rtu_tcp_server(store: RegisterStore, port: int):
    """RTU over TCP server：RTU 帧+CRC 跑在 TCP 端口，复用同一 RegisterStore/context。

    与 run_modbus_server（MBAP/SOCKET）共享 build_context(store) 产生的同一份 context，
    因此两个 server 看到的是同一份寄存器。framer 只影响线协议解析，不影响 unit-id 路由。
    """
    context = build_context(store)
    return StartAsyncTcpServer(context=context, framer=Framer.RTU, address=("0.0.0.0", port))

// Modbus Web 模拟器 — 前端交互 / frontend behavior
// 轮询刷新、改值提交、自动变化开关、值变化高亮。
const $ = (id) => document.getElementById(id);
const prev = {};   // addr -> 上次值，用于变化检测

function curUnit() { return $('unitSel').value; }

function setConn(state) {
  const dot = $('statusDot'), txt = $('statusText');
  dot.classList.remove('ok', 'err');
  if (state === 'ok')  { dot.classList.add('ok');  txt.textContent = '已连接 Connected'; }
  else if (state === 'err') { dot.classList.add('err'); txt.textContent = '连接失败 Offline'; }
  else { txt.textContent = '连接中… Connecting'; }
}

function stamp() {
  const d = new Date(), p = (n) => String(n).padStart(2, '0');
  $('lastUpdate').textContent = `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

async function fillEndpoints() {
  // 用浏览器当前访问的主机名 + 后端返回的端口，显示三条连接地址
  const h = window.location.hostname || 'localhost';
  let info = { modbus_port: 5020, rtu_tcp_port: 5021, web_port: 8080 };
  try { info = await (await fetch('/api/info')).json(); } catch (e) { /* 用默认端口 */ }
  $('epWeb').textContent = `http://${h}:${info.web_port}`;
  $('epTcp').textContent = `${h}:${info.modbus_port}`;
  $('epRtu').textContent = `${h}:${info.rtu_tcp_port}`;
}

async function loadUnits() {
  try {
    const d = await (await fetch('/api/units')).json();
    const sel = $('unitSel');
    sel.innerHTML = '';
    (d.unit_ids || []).forEach((uid) => {
      const o = document.createElement('option');
      o.value = uid; o.textContent = `Unit ${uid}`;
      sel.appendChild(o);
    });
    setConn('ok');
    refresh();
  } catch (e) {
    setConn('err');
  }
}

async function refresh() {
  const uid = curUnit();
  if (uid === '') return;
  const start = parseInt($('startAddr').value) || 0;
  const count = parseInt($('count').value) || 20;
  let d;
  try {
    d = await (await fetch(`/api/unit/${uid}/holding?start=${start}&count=${count}`)).json();
    setConn('ok');
  } catch (e) {
    setConn('err');
    return;
  }
  const body = $('regBody');
  const hadRows = body.children.length > 0;
  body.innerHTML = '';
  (d.values || []).forEach((v, i) => {
    const addr = start + i;
    const tr = document.createElement('tr');

    const tdAddr = document.createElement('td');
    tdAddr.className = 'mono'; tdAddr.textContent = addr;

    const tdVal = document.createElement('td');
    tdVal.className = 'num';
    const span = document.createElement('span');
    span.className = 'val'; span.textContent = v;
    tdVal.appendChild(span);

    const tdIn = document.createElement('td');
    const input = document.createElement('input');
    input.type = 'number'; input.value = v;
    input.dataset.addr = addr;
    input.setAttribute('aria-label', `地址 ${addr} 新值`);
    input.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') writeReg(addr, input); });
    tdIn.appendChild(input);

    const tdAct = document.createElement('td');
    tdAct.className = 'act';
    const btn = document.createElement('button');
    btn.className = 'row-act'; btn.type = 'button'; btn.textContent = '写入 Write';
    btn.addEventListener('click', () => writeReg(addr, input));
    tdAct.appendChild(btn);

    tr.append(tdAddr, tdVal, tdIn, tdAct);
    body.appendChild(tr);

    // 值变化高亮：仅在已渲染过的刷新里闪烁（首屏不闪）
    if (hadRows && prev[addr] !== undefined && prev[addr] !== v) {
      tdVal.classList.add('flash');
      setTimeout(() => tdVal.classList.remove('flash'), 500);
    }
    prev[addr] = v;
  });
  $('emptyHint').hidden = (d.values || []).length > 0;
  stamp();
}

async function writeReg(addr, input) {
  const uid = curUnit();
  const val = parseInt(input.value);
  if (Number.isNaN(val)) return;
  try {
    await fetch(`/api/unit/${uid}/holding/${addr}`, {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ value: val }),
    });
    await refresh();
  } catch (e) {
    setConn('err');
  }
}

function renderSim(d) {
  const el = $('simStatus');
  if (d.active) { el.textContent = `● 运行中 Running · ${d.mode}`; el.classList.add('active'); }
  else { el.textContent = '○ 已停止 Stopped'; el.classList.remove('active'); }
}

async function setSim() {
  const mode = $('simMode').value;
  const interval = parseFloat($('simInterval').value) || 1;
  try {
    const d = await (await fetch('/api/simulator', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode, interval, unit_id: parseInt(curUnit()) }),
    })).json();
    renderSim(d);
  } catch (e) {
    setConn('err');
  }
}

async function loadSim() {
  try { renderSim(await (await fetch('/api/simulator')).json()); } catch (e) { /* ignore */ }
}

function openDrawer() {
  $('addDrawer').classList.add('open');
  $('drawerBackdrop').hidden = false;
  $('newUid').value = ''; $('newInitVal').value = '';
  setTimeout(() => $('newUid').focus(), 50);
}
function closeDrawer() {
  $('addDrawer').classList.remove('open');
  $('drawerBackdrop').hidden = true;
}
async function submitAdd() {
  const uid = parseInt($('newUid').value);
  if (!(uid >= 1 && uid <= 247)) { alert('Unit ID 需在 1..247'); return; }
  const init = $('newInitVal').value;
  const body = (init !== '' && !Number.isNaN(parseInt(init)))
    ? JSON.stringify({ holding_registers: { "0": parseInt(init) } })
    : '{}';
  try {
    await fetch(`/api/units/${uid}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body,
    });
    closeDrawer();
    for (const k in prev) delete prev[k];
    await loadUnits();
    $('unitSel').value = String(uid);   // 选中新加的从站
    refresh();
  } catch (e) { setConn('err'); }
}

async function delUnit() {
  const uid = curUnit();
  if (uid === '' || !confirm(`删除从站 Unit ${uid}？`)) return;
  try {
    const r = await fetch(`/api/units/${uid}`, { method: 'DELETE' });
    if (r.ok) { for (const k in prev) delete prev[k]; await loadUnits(); }
    else { alert('删除失败 / delete failed: ' + (await r.json()).detail); }
  } catch (e) { setConn('err'); }
}

// 事件绑定 / wiring
$('refreshBtn').addEventListener('click', refresh);
$('simBtn').addEventListener('click', setSim);
$('unitSel').addEventListener('change', () => { for (const k in prev) delete prev[k]; refresh(); });
$('delUnitBtn').addEventListener('click', delUnit);
$('openAddDrawer').addEventListener('click', openDrawer);
$('drawerClose').addEventListener('click', closeDrawer);
$('drawerCancel').addEventListener('click', closeDrawer);
$('drawerBackdrop').addEventListener('click', closeDrawer);
$('drawerAdd').addEventListener('click', submitAdd);
$('newUid').addEventListener('keydown', (ev) => { if (ev.key === 'Enter') submitAdd(); });
$('newInitVal').addEventListener('keydown', (ev) => { if (ev.key === 'Enter') submitAdd(); });

setInterval(() => { if ($('autoRefresh').checked) refresh(); }, 1000);

fillEndpoints();
loadSim();
loadUnits();

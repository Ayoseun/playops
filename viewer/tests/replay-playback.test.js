// Drives the THREE-side playback code with stubs: catches runtime errors and checks the state machine completes.
const test = require('node:test'), assert = require('node:assert');
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.join(__dirname, '..', '..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');

function harness() {
  const els = {}, added = [], V3 = class { constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z } copy(o) { this.x = o.x; this.y = o.y; this.z = o.z; return this } clone() { return new V3(this.x, this.y, this.z) } sub(o) { this.x -= o.x; this.y -= o.y; this.z -= o.z; return this } add(o) { this.x += o.x; this.y += o.y; this.z += o.z; return this } multiplyScalar(k) { this.x *= k; this.y *= k; this.z *= k; return this } set(x, y, z) { this.x = x; this.y = y; this.z = z } };
  const mk = () => ({ style: {}, classList: { toggle() {}, contains: () => false }, appendChild() {}, set innerHTML(v) { this._h = v }, get innerHTML() { return this._h }, textContent: '' });
  const Mat = class { constructor(o) { Object.assign(this, o); this.color = { setHex: h => { this.hex = h } } } };
  const Mesh = class { constructor(g, m) { this.geometry = g; this.material = m; this.position = new V3(); this.visible = true; this.parent = null } };
  const scene = { children: [], add(...o) { o.forEach(x => { x.parent = scene; added.push(x) }) }, remove(o) { o.parent = null } };
  const world = JSON.parse(read('examples/vault/world.json'));
  const slim = { ...world, districts: world.districts.map(d => ({ ...d, gate: [d.gate.x, d.gate.z] })) };
  const trace = JSON.parse(read('examples/scenarios/vault/reentrant.trace.json'));
  const meta = Object.fromEntries(world.buildings.map(b => [b.graph_id, { x: b.rect.x + b.rect.w / 2, z: -(b.rect.z + b.rect.d / 2), h: 10 }]));
  const ctx = {
    THREE: { MeshBasicMaterial: Mat, Mesh, SphereGeometry: class {}, CylinderGeometry: class {}, AdditiveBlending: 2, DoubleSide: 2 },
    V: (x, y, z) => new V3(x, y, z), scene, meta, WD: slim, TRACES: [{ ...trace, graph: world.source }], BigInt, Number, Math, Object, JSON,
    controls: { target: new V3() }, camera: { position: new V3() }, lastAct: 0, performance: { now: () => 0 },
    $: id => els[id] || (els[id] = mk()),
    document: { createElement: () => mk(), body: { appendChild() {} }, head: { appendChild() {} } },
  };
  vm.createContext(ctx);
  vm.runInContext(read('viewer/src/replay-core.js') + '\n' + read('viewer/src/replay.js') + '\nthis.__x={get RX(){return RX},resetReplay,updReplay,loadTrace,seek,setStep,get fx(){return fx}};', ctx);
  return { ctx, els, x: ctx.__x };
}

test('playback runs a trace to completion without errors', () => {
  const { els, x } = harness();
  x.resetReplay();
  x.setStep(3); // the re-entry attempt
  assert.ok(x.RX && x.RX.acts.length > 30);
  els.rpl.onclick();
  assert.equal(x.RX.playing, true);
  for (let i = 0; i < 20000 && x.RX.playing; i++) x.updReplay(0.05);
  assert.equal(x.RX.playing, false);
  assert.equal(x.RX.i, x.RX.acts.length);
  assert.match(els.rcap.textContent, /done/);
});

test('stepping forward and back keeps the action index consistent', () => {
  const { els, x } = harness();
  x.resetReplay();
  els.rnx.onclick(); els.rnx.onclick(); els.rnx.onclick();
  assert.equal(x.RX.i, 3);
  els.rpv.onclick();
  assert.equal(x.RX.i, 2);
  els.rrw.onclick();
  assert.equal(x.RX.i, 0);
});

test('every scenario step of every embedded trace compiles and plays', () => {
  const { els, x, ctx } = harness();
  x.resetReplay();
  ctx.TRACES[0].steps.forEach((s, i) => { if (s.do !== 'call') return; x.setStep(i); els.rpl.onclick(); for (let k = 0; k < 20000 && x.RX.playing; k++) x.updReplay(0.1); assert.equal(x.RX.i, x.RX.acts.length) });
});

test('a trace for another world is refused', () => {
  const { els, x, ctx } = harness();
  x.resetReplay();
  ctx.TRACES[0].graph = 'other';
  x.resetReplay();
  assert.equal(x.RX, null);
});

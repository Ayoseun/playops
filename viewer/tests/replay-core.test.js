const test = require('node:test'), assert = require('node:assert');
const fs = require('fs'), path = require('path');
const RC = require('../src/replay-core.js');
const root = path.join(__dirname, '..', '..');
const world = JSON.parse(fs.readFileSync(path.join(root, 'examples/vault/world.json')));
const reentrant = JSON.parse(fs.readFileSync(path.join(root, 'examples/scenarios/vault/reentrant.trace.json')));
const basic = JSON.parse(fs.readFileSync(path.join(root, 'examples/scenarios/vault/basic.trace.json')));
const ix = RC.index(world);
const step = (t, id) => t.steps.findIndex(s => s.id === id);

function inside(p, q, b) { // does an axis-aligned segment pass through a building's interior?
  const r = b.rect, e = 1e-6;
  if (Math.abs(p[0] - q[0]) < e) return r.x + e < p[0] && p[0] < r.x + r.w - e && Math.min(p[1], q[1]) < r.z + r.d - e && Math.max(p[1], q[1]) > r.z + e;
  if (Math.abs(p[1] - q[1]) < e) return r.z + e < p[1] && p[1] < r.z + r.d - e && Math.min(p[0], q[0]) < r.x + r.w - e && Math.max(p[0], q[0]) > r.x + e;
  return true;
}

test('routes between every pair of buildings are orthogonal and never cross a building', () => {
  for (const a of world.buildings) for (const b of world.buildings) {
    if (a === b) continue;
    const p = RC.route(ix, a, b);
    assert.deepEqual(p[0], [a.door.x, a.door.z]); assert.deepEqual(p[p.length - 1], [b.door.x, b.door.z]);
    for (let i = 1; i < p.length; i++) for (const bb of world.buildings) assert.ok(!inside(p[i - 1], p[i], bb), `${a.graph_id} -> ${b.graph_id} crosses ${bb.graph_id}`);
  }
});

test('JS routing matches the world engine\'s link paths for the same endpoints', () => {
  for (const l of world.links) {
    const a = ix.bld[l.from.slice(4)], b = ix.bld[l.to.slice(4)];
    assert.deepEqual(RC.route(ix, a, b), l.path, l.id);
  }
});

test('withdraw replays state writes before the value-sending call', () => {
  const acts = RC.compile(ix, basic, step(basic, 'alice-withdraws'));
  const w1 = acts.findIndex(a => a.kind === 'pulse' && /writes balances/.test(a.caption));
  const w2 = acts.findIndex(a => a.kind === 'pulse' && /writes totalDeposits/.test(a.caption));
  const call = acts.findIndex(a => a.kind === 'move' && a.sub === 'call' && /4 ETH/.test(a.caption));
  assert.ok(w1 >= 0 && w1 < w2 && w2 < call, JSON.stringify([w1, w2, call]));
  assert.match(acts[w1].caption, /balances\[alice\]/);
});

test('modifier code is visited as its own gatehouse', () => {
  const acts = RC.compile(ix, basic, step(basic, 'alice-deposits'));
  assert.ok(acts.some(a => a.kind === 'move' && a.to === 'mod:Vault.whenNotPaused'));
});

test('the re-entry attempt shows a nested call, the actor, and a revert', () => {
  const acts = RC.compile(ix, reentrant, step(reentrant, 'wallet-attacks'));
  assert.ok(acts.some(a => a.kind === 'revert' && /insufficient/.test(a.caption)));
  assert.ok(acts.filter(a => a.sub === 'call' && a.to === 'fn:Vault.withdraw(uint256)').length >= 1);
  const home = ix.home.graph_id;
  const toActor = acts.findIndex(a => a.kind === 'move' && a.sub === 'call' && a.to === home && /ETH/.test(a.caption));
  assert.ok(toActor >= 0, 'the vault sends ether out to the wallet');
  const reenter = acts.findIndex((a, i) => i > toActor && a.kind === 'move' && a.sub === 'call' && a.from === home && a.to === 'fn:Vault.withdraw(uint256)');
  assert.ok(reenter > toActor, 'the wallet calls withdraw again from outside the world');
  assert.ok(acts.findIndex(a => a.kind === 'revert') > reenter, 'the re-entry reverts');
  assert.ok(acts.every(a => a.kind !== 'move' || a.path.length >= 1));
});

test('every action references real world objects and the token ends at home', () => {
  for (const t of [basic, reentrant]) t.steps.forEach((s, i) => {
    if (s.do !== 'call') return;
    const acts = RC.compile(ix, t, i);
    for (const a of acts) for (const k of ['from', 'to', 'at']) if (a[k]) assert.ok(ix.bld[a[k]], a[k]);
    const last = [...acts].reverse().find(a => a.kind === 'move');
    if (last) assert.equal(last.to, ix.home.graph_id);
  });
});

test('formatting helpers', () => {
  assert.equal(RC.eth('0x8ac7230489e80000'), '10 ETH');
  assert.equal(RC.lbl('mod:Vault.whenNotPaused'), 'modifier whenNotPaused');
  assert.equal(RC.short('fn:Vault.withdraw(uint256)'), 'Vault.withdraw()');
});

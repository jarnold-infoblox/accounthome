// Hand-over checks for the page script. Usage: node verify.js /home/user/output/account_home
// Runs the rendered page in Node with a stand-in page and collaboration layer, as offline, owner, editor, viewer and unknown role.
const fs = require('fs'), vm = require('vm'), path = require('path'), assert = require('assert');
const app = process.argv[2] || '/home/user/output/account_home';
const html = fs.readFileSync(path.join(app, path.basename(app) + '.html'), 'utf8');
const state = JSON.parse(fs.readFileSync(path.join(app, '.verify_state.json'), 'utf8'));
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
const dataScript = scripts.find(s => s.includes('window.APP_DATA ='));
const appScript = scripts.find(s => s.includes('window.AccountHome ='));
const staticIds = [...html.replace(/<script>[\s\S]*?<\/script>/g, '').matchAll(/\sid="([^"]+)"/g)].map(m => m[1]);

function makeY() {
  class YMap { constructor() { this._m = new Map(); this._doc = null; }
    get(k) { return this._m.get(k); } has(k) { return this._m.has(k); } delete(k) { this._m.delete(k); this._dirty(); }
    set(k, v) { if (v instanceof YMap) v._doc = this._doc; this._m.set(k, v); this._dirty(); }
    forEach(f) { this._m.forEach((v, k) => f(v, k, this)); } keys() { return this._m.keys(); }
    toJSON() { const o = {}; this._m.forEach((v, k) => { o[k] = v instanceof YMap ? v.toJSON() : v; }); return o; }
    _dirty() { if (this._doc) this._doc._mark(); } }
  class YDoc { constructor() { this.maps = {}; this.ls = []; this.depth = 0; this.dirty = false; this.writes = 0; }
    getMap(n) { if (!this.maps[n]) { const m = new YMap(); m._doc = this; this.maps[n] = m; } return this.maps[n]; }
    transact(f) { this.depth++; try { f(); } finally { this.depth--; if (!this.depth && this.dirty) { this.dirty = false; this.ls.forEach(cb => cb()); } } }
    _mark() { this.writes++; this.dirty = true; if (!this.depth) { this.dirty = false; this.ls.forEach(cb => cb()); } }
    on(e, cb) { if (e === 'update') this.ls.push(cb); } }
  return { Map: YMap, Doc: YDoc };
}
function makeCollab(role, preload) {
  const Y = makeY(); let docRef = null; const handlers = {};
  const provider = { connectionContext: { userId: 'u-' + (role || 'x'), userName: 'Test ' + (role || 'unknown'), role: role || undefined },
    status: 'connected', synced: true, on(e, cb) { (handlers[e] = handlers[e] || []).push(cb); return () => {}; }, destroy() {} };
  return { collab: { Y, connect(doc) { docRef = doc;
      if (preload) for (const [root, val] of Object.entries(preload)) { const m = doc.getMap(root); for (const [k, v] of Object.entries(val)) {
        if (v && typeof v === 'object' && !Array.isArray(v)) { const n = new Y.Map(); m._m.set(k, n); n._doc = doc; for (const [f, x] of Object.entries(v)) n._m.set(f, x); } else m._m.set(k, v); } }
      return provider; } }, handlers, doc: () => docRef };
}
function boot(collab) {
  const els = {};
  class CL { constructor() { this.s = new Set(); } add(c) { this.s.add(c); } remove(c) { this.s.delete(c); } toggle(c, f) { if (f === undefined) f = !this.s.has(c); f ? this.s.add(c) : this.s.delete(c); return f; } contains(c) { return this.s.has(c); } }
  class El { constructor(id) { this.id = id; this._h = ''; this.textContent = ''; this.value = ''; this.checked = false; this.disabled = false; this.dataset = {}; this.classList = new CL(); this.attrs = {}; this.ls = {}; this.style = { setProperty: (k, v) => { this.style[k] = v; } }; }
    set innerHTML(h) { this._h = String(h); for (const m of this._h.matchAll(/\sid="([^"]+)"/g)) if (!els[m[1]]) els[m[1]] = new El(m[1]); }
    get innerHTML() { return this._h; }
    addEventListener(t, f) { (this.ls[t] = this.ls[t] || []).push(f); } fire(t, ev) { (this.ls[t] || []).forEach(f => f(Object.assign({ target: this, preventDefault() {} }, ev || {}))); }
    setAttribute(k, v) { this.attrs[k] = v; } getAttribute(k) { return this.attrs[k]; } closest() { return null; } appendChild() {} remove() {} click() {} }
  staticIds.forEach(id => { els[id] = new El(id); });
  const rag = ['g', 'a', 'r', ''].map(v => { const b = new El(''); b.dataset.v = v; b.closest = () => b; return b; });
  const downloads = [];
  const document = { getElementById: id => els[id] || null, querySelectorAll: s => s === '#dRag button' ? rag : [], querySelector: () => null, addEventListener() {},
    createElement: () => new El(''), body: { appendChild() {} }, activeElement: null, documentElement: { dataset: { mode: 'dark' } }, head: { querySelector: () => null } };
  const win = { document, console, setTimeout, clearTimeout, Promise, JSON, Math, Date, Object, Array, String, Number, isNaN, RegExp, Set, Map, URLSearchParams,
    requestAnimationFrame: f => f(), localStorage: { getItem: () => null, setItem() {} }, addEventListener() {}, print() {},
    Blob: function (p, o) { this.text = p.join(''); this.type = o.type; downloads.push(this); }, URL: { createObjectURL: () => 'blob:x', revokeObjectURL() {} } };
  win.window = win;
  if (collab) win.GleanBridge = { collaboration: collab, postMessage() {}, onMessage() {}, getParams: () => new URLSearchParams() };
  vm.createContext(win); vm.runInContext(dataScript, win); vm.runInContext(appScript, win);
  return { win, els, rag, downloads };
}
const D = (() => { const w = { window: {} }; vm.createContext(w); vm.runInContext(dataScript.replace('window.APP_DATA', 'window.X'), w); return w.window.X; })();
const A0 = D.accounts[0].id, UC0 = D.config.pillars[0].uc[0][0], UC1 = D.config.pillars[1].uc[0][0];
const K = A0 + '|' + UC0, K2 = A0 + '|' + UC1;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const results = [];
async function t(name, fn) { try { await fn(); results.push('PASS ' + name); } catch (e) { results.push('FAIL ' + name + ': ' + (e && e.message || e)); } }
(async () => {
  await t('Offline view is read only', () => { const e = boot(null); assert.strictEqual(e.win.AccountHome.canEdit(), false); assert.strictEqual(e.win.AccountHome.setSq(K, { who: 'x' }), false); });
  const ec = makeCollab('editor', state), ed = boot(ec.collab), A = ed.win.AccountHome;
  await t('Editor can edit and every change is stamped with who and when', async () => {
    assert.strictEqual(A.canEdit(), true); A.openSquare(K);
    ed.els.dProj.value = 'Verify project'; ed.els.dProj.fire('input'); await sleep(450);
    const m = ec.doc().getMap('squares').get(K); assert.strictEqual(m.get('proj'), 'Verify project'); assert.strictEqual(m.get('updatedBy'), 'Test editor');
    assert(ed.els.dAudit.innerHTML.includes('Last updated by:') && ed.els.dAudit.innerHTML.includes('Last updated at:'));
    ed.els.dRag.fire('click', { target: ed.rag[0] }); assert.strictEqual(m.get('fit'), 'g');
    A.openSquare(K2); ed.els.dStage.value = 'Qualifying'; ed.els.dStage.fire('change'); assert(ec.doc().getMap('squares').get(K2).get('stageChangedAt'));
  });
  await t('Opportunity link rules (Quote and non-opportunity IDs rejected, 15 to 18 characters)', () => {
    assert(/Quote/.test(A.parseOppInput('https://infobloxinc.lightning.force.com/lightning/r/Quote/0Q0AB0000012345AAA/view').err));
    assert(/not an opportunity/.test(A.parseOppInput(A0).err));
    assert.strictEqual(A.to18('006AB00000XyZqR'), '006AB00000XyZqRYAV');
  });
  const open = Object.values(D.opps).find(o => !o.isClosed && D.accounts.some(a => a.id === o.accountId));
  await t('One primary square per opportunity', () => {
    if (!open) return;
    const k1 = open.accountId + '|' + UC0, k2 = open.accountId + '|' + UC1;
    A.addOpp(k1, open.id); A.addOpp(k2, open.id); A.makePrimary(k2, open.id);
    const prim = [k1, k2].filter(k => A.view(k).opps.some(o => o.id === open.id && o.primary));
    assert.deepStrictEqual(prim, [k2]); A.removeOpp(k1, open.id); A.removeOpp(k2, open.id);
  });
  await t('Previous and Next step through squares', () => { A.openSquare(K); A.step(1); assert.notStrictEqual(A.current(), K); A.step(-1); assert.strictEqual(A.current(), K); });
  await t('Panels and exports run without errors', () => {
    ['health', 'import', 'unmatched'].forEach(k => A.openModal(k)); A.openModal('acct', A0); A.exportCsv(); A.exportMd();
    let rows = 1, q = false; for (const ch of ed.downloads.find(d => d.type === 'text/csv').text) { if (ch === '"') q = !q; else if (ch === '\n' && !q) rows++; }
    assert.strictEqual(rows, D.accounts.length * 15 + 1);
  });
  await t('Viewer cannot edit', () => {
    const vc = makeCollab('viewer', state), v = boot(vc.collab), w0 = vc.doc().writes;
    assert.strictEqual(v.win.AccountHome.setSq(K, { who: 'x' }), false); v.win.AccountHome.addOpp(K, '006000000000000AAA');
    assert.strictEqual(vc.doc().writes, w0);
  });
  await t('Unknown role is treated as a viewer', () => { const u = boot(makeCollab(null, state).collab); assert.strictEqual(u.win.AccountHome.canEdit(), false); });
  await t('Empty page imports once for an owner, never for a viewer', () => {
    const vc = makeCollab('viewer', null); boot(vc.collab); assert.strictEqual(vc.doc().getMap('meta').get('importId'), undefined);
    const oc = makeCollab('owner', null); boot(oc.collab); assert(oc.doc().getMap('meta').get('importId'));
    const w = oc.doc().writes; oc.handlers.sync.forEach(f => f(true)); assert.strictEqual(oc.doc().writes, w);
  });
  console.log(results.join('\n'));
  console.log('STILL NEEDS INPUT:\n - ' + A.needsInput().join('\n - '));
  process.exit(results.some(r => r.startsWith('FAIL')) ? 1 : 0);
})();

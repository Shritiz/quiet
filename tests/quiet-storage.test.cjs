const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');

test('Quiet loads and saves its own settings without touching the old app’s data', async () => {
  const home = await fs.mkdtemp(path.join(os.tmpdir(), 'quiet-storage-'));
  const legacy = path.join(home, '.other-app', 'settings.json');
  const current = path.join(home, '.quiet', 'quiet-data.json');
  const old = JSON.stringify({ cfg: { wake: 'Other', lang: 'en' }, hist: [{ out: 'hello' }] });
  try {
    await fs.mkdir(path.dirname(legacy));
    await fs.mkdir(path.dirname(current));
    await fs.writeFile(legacy, old);
    await fs.writeFile(current, JSON.stringify({ cfg: { wake: 'Custom', lang: 'fr' }, hist: [{ out: 'bonjour' }] }));
    const html = await fs.readFile(path.join(__dirname, '..', 'index.html'), 'utf8');
    const storage = html.split('/* ---------- storage ---------- */')[1].split('/* ---------- UI ---------- */')[0];
    let write;
    const context = vm.createContext({
      home, dir: path.dirname(current), full: true, localStorage: new Map(),
      D: { fs: { readFile: fs.readFile, writeFile: (...args) => (write = fs.writeFile(...args)) } },
      st: { cfg: { wake: 'Quiet' }, hist: [] },
      clearTimeout() {}, setTimeout(fn) { fn(); }, console
    });
    await vm.runInContext('async function run(){await load(); save()}\n' + storage + '\nrun()', context);
    assert.equal(context.st.hist[0]?.out, 'bonjour');
    assert.equal(context.st.cfg.wake, 'Custom');
    assert.equal(context.st.cfg.lang, 'fr');
    await write;
    assert.equal(await fs.readFile(legacy, 'utf8'), old);
    const saved = JSON.parse(await fs.readFile(current, 'utf8'));
    assert.equal(saved.hist[0].out, 'bonjour');
  } finally {
    await fs.rm(home, { recursive: true, force: true });
  }
});

const { app, BrowserWindow, Tray, Menu, ipcMain, shell, nativeImage, clipboard, Notification } = require('electron');
const path = require('path'), fs = require('fs'), os = require('os'), cp = require('child_process');
const readline = require('node:readline');
const linux = process.platform === 'linux';
const x11 = linux && process.env.XDG_SESSION_TYPE === 'x11' && Boolean(process.env.DISPLAY) && !process.env.WAYLAND_DISPLAY;
if (linux) app.commandLine.appendSwitch('disable-renderer-backgrounding');
if (!app.requestSingleInstanceLock()) { app.quit(); return; }
let win, tray, quitting = false;
const procs = new Map(); let pid = 0;

function show() { if (!win) return; win.show(); win.focus(); }
app.on('second-instance', show);

app.whenReady().then(() => {
  win = new BrowserWindow({
    width: 1040, height: 720, minWidth: 380, minHeight: 560, title: 'Quiet', autoHideMenuBar: true,
    icon: path.join(__dirname, 'tray.png'),
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: false, nodeIntegration: false, sandbox: false, backgroundThrottling: !linux }
  });
  if (linux) win.webContents.on('did-start-navigation', (_, url, inPlace, mainFrame) => {
    if (mainFrame && !inPlace) stopLinux();
  });
  win.setMenu(null);
  win.loadFile(path.join(__dirname, 'index.html'));
  win.on('close', e => { if (!quitting) { e.preventDefault(); win.hide(); } });
  tray = new Tray(nativeImage.createFromPath(path.join(__dirname, 'tray.png')));
  tray.setToolTip('Quiet — hold your talk key to dictate');
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: 'Open Quiet', click: show },
    { label: 'Quit', click: () => { quitting = true; app.quit(); } }
  ]));
  tray.on('click', show);
});

app.on('before-quit', () => { quitting = true; stopLinux(); for (const p of procs.values()) { try { p.kill(); } catch {} } });
app.on('window-all-closed', () => {});

let helper;
function stopLinux() { helper?.process.kill(); helper = null; }
function linuxCall(verb, args = {}) {
  if (!x11) return Promise.resolve(false);
  if (!helper) {
    const handle = win.getNativeWindowHandle();
    const file = path.join(app.isPackaged ? process.resourcesPath : __dirname, 'linux_x11.py');
    const child = cp.spawn('/usr/bin/python3', ['-I', '-u', file, String(handle.readUInt32LE())]);
    const state = helper = { process: child, pending: new Map() };
    let reason = 'X11 listener stopped. You can still use the record button.';
    const notify = msg => { if (!win.isDestroyed()) win.webContents.send('linux.event', msg); };
    readline.createInterface({ input: child.stdout }).on('line', line => {
      if (helper !== state) return;
      let msg; try { msg = JSON.parse(line); } catch { return; }
      if (msg.event === 'error') reason = msg.error;
      else if (msg.event) notify(msg);
      else state.pending.get(msg.id)?.(msg);
    });
    child.stderr.pipe(process.stderr, { end: false });
    child.stdin.on('error', () => {});
    child.on('error', err => { reason = err.message; });
    child.on('close', () => {
      for (const reply of state.pending.values()) reply({ error: reason });
      if (helper === state) { helper = null; notify({ event: 'lost', error: reason }); }
    });
  }
  const state = helper, id = ++pid;
  return new Promise((resolve, reject) => {
    const reply = msg => {
      clearTimeout(timer); state.pending.delete(id);
      if (msg.error) reject(new Error(msg.error)); else resolve(msg.value);
    };
    const timer = setTimeout(() => { reply({ error: 'X11 listener did not respond.' }); if (helper === state) state.process.kill(); }, 2000);
    state.pending.set(id, reply);
    state.process.stdin.write(JSON.stringify({ id, verb, ...args }) + '\n');
  });
}

ipcMain.handle('linux.x11', () => x11);
ipcMain.handle('linux.bind', (_, keys, hands) => linuxCall('bind', { keys, hands }));
ipcMain.handle('linux.focus', () => linuxCall('focus'));
ipcMain.handle('linux.selection', async (_, target) => {
  if (!target) return '';
  const token = await linuxCall('copy', { target });
  if (!token) return '';
  const text = clipboard.readText();
  return await linuxCall('copied', { target, token }) ? text : '';
});
ipcMain.handle('linux.paste', async (_, target, text, enter) => {
  if (typeof text !== 'string' || !text || !target || !await linuxCall('canPaste', { target })) return false;
  const previous = clipboard.readText();
  clipboard.writeText(text);
  let sent;
  try { sent = await linuxCall('paste', { target }); }
  finally { if (!sent && clipboard.readText() === text) clipboard.writeText(previous); }
  if (sent && enter === true) {
    await new Promise(resolve => setTimeout(resolve, 100));
    await linuxCall('enter', { target }).catch(() => {});
  }
  return sent;
});
ipcMain.handle('linux.tray', (_, phase, image) => {
  if (!linux || !tray) return;
  tray.setImage(phase === 'idle' ? path.join(__dirname, 'tray.png') : nativeImage.createFromDataURL(image).resize({ width: 22 }));
  tray.setToolTip(phase === 'rec' ? 'Quiet — Recording' : phase === 'busy' ? 'Quiet — Processing' : 'Quiet — Ready');
});
ipcMain.handle('linux.notify', (_, words) => {
  if (linux && Number.isSafeInteger(words)) new Notification({ title: 'Quiet', body: `Paste sent · ${words} words` }).show();
});

const norm = p => p.replace(/^~/, os.homedir());
ipcMain.handle('fs.readFile', async (_, p, enc) => { const b = await fs.promises.readFile(norm(p)); return enc ? b.toString('utf8') : new Uint8Array(b); });
ipcMain.handle('fs.writeFile', async (_, p, d, enc) => { await fs.promises.writeFile(norm(p), typeof d === 'string' ? d : Buffer.from(d), enc || undefined); return true; });
ipcMain.handle('fs.stat', async (_, p) => { const s = await fs.promises.stat(norm(p)); return { size: s.size, mtimeMs: s.mtimeMs }; });
ipcMain.handle('fs.mkdir', async (_, p, o) => { await fs.promises.mkdir(norm(p), o); return true; });
ipcMain.handle('fs.rm', async (_, p, o) => { await fs.promises.rm(norm(p), { force: true, ...(o || {}) }); return true; });
ipcMain.handle('os.platform', () => process.platform === 'win32' ? 'win32' : process.platform);
ipcMain.handle('os.homedir', () => os.homedir());
ipcMain.handle('shell.openPath', async (_, p) => { const r = await shell.openPath(norm(p)); if (r) throw new Error(r); return true; });
ipcMain.handle('win.show', () => { show(); return true; });
ipcMain.handle('exec', (_, cmd, o) => new Promise(res => {
  cp.exec(cmd, { timeout: (o && o.timeout) || 60000, windowsHide: true, maxBuffer: 64 * 1024 * 1024 }, (err, stdout, stderr) => {
    res({ stdout: stdout || '', stderr: stderr || '', code: err ? (typeof err.code === 'number' ? err.code : 1) : 0 });
  });
}));
ipcMain.handle('spawn', (e, cmd, args) => {
  const id = ++pid, wc = e.sender;
  const p = cp.spawn(cmd, args || [], { windowsHide: true });
  procs.set(id, p);
  const send = (ch, v) => { if (!wc.isDestroyed()) wc.send('proc', id, ch, v); };
  p.stdout.setEncoding('utf8'); p.stderr.setEncoding('utf8');
  p.stdout.on('data', c => send('stdout', c)); p.stderr.on('data', c => send('stderr', c));
  p.on('error', er => send('error', er.message));
  p.on('exit', c => { procs.delete(id); send('exit', c); });
  return id;
});
ipcMain.handle('proc.write', (_, id, d) => { const p = procs.get(id); if (p && p.stdin.writable) p.stdin.write(d); return true; });
ipcMain.handle('proc.kill', (_, id) => { const p = procs.get(id); if (p) { try { p.kill(); } catch {} } return true; });

// Browser preview (fionn-custom): serves the built WebUI (web/dist) on a simulated backend and, under
// /preview/, the round display (sim/wasm/out, built by build.py) next to it.
// The backend mocks /api/settings and /ws: a Gaggia Classic heating up and pulling a 9-bar shot on a
// Bookoo scale every ~70 s. Start: `node sim/wasm/preview_server.mjs`, open http://localhost:8085/preview/
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { WebSocketServer } from 'ws';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = process.argv[2] || path.resolve(HERE, '../..');
const profiles = fs
  .readdirSync(path.join(REPO, 'data/p'))
  .filter(f => f.endsWith('.json'))
  .map(f => JSON.parse(fs.readFileSync(path.join(REPO, 'data/p', f), 'utf8')));
let selected = profiles.find(p => p.id === '9bar')?.id || profiles[0].id;
const favorites = new Set([selected, 'adapt', 'lever']);

const settings = {
  setupDone: true, setupStep: 'done', mode: 1, tt: 93, ct: 92.6, ok: true,
  machineHardwareConfiguration: false, machineHardwareReady: true, machineHardwareError: false,
  steamControlsAvailable: true, startupMode: 'standby', startupProfile: selected,
  targetSteamTemp: 145, targetWaterTemp: 85, homekit: false, homeAssistant: true,
  haUser: 'gaggimate', haPassword: '', haIP: '192.168.178.10', haPort: 1883, haTopic: 'homeassistant',
  pid: '2.4,0.03,24', steamPid: '', wifiSsid: 'Heimnetz', wifiPassword: '', apPassword: '',
  mdnsName: 'gaggimate', temperatureOffset: '0', pressureOffset: '0', pressureScaling: '16',
  preferredScaleSource: 'bluetooth', boilerFillActive: false, startupFillTime: 0, steamFillTime: 0,
  smartDoseActive: false, smartGrindActive: false, mahlkonigActive: false, apMode: false,
  deviceIp: '192.168.178.50', momentaryButtons: false, flushDuration: 5, warnWaterLevel: true,
  warnFlush: true, warnSteamSwitch: true, warnScaleConnected: true, warnScaleBattery: true,
  warnTemperature: true, warnBackflush: true, warnDescaling: true, backflushIntervalDays: 7,
  backflushIntervalShots: 50, descalingIntervalWeeks: 8, descalingIntervalShots: 300,
  shotsSinceBackflush: 12, shotsSinceDescaling: 140, brewDelay: 0, grindDelay: 0, delayAdjust: true,
  timezone: 'CET-1CEST,M3.5.0,M10.5.0/3', clock24hFormat: true, standbyTimeout: 900,
  mainBrightness: 16, standbyBrightness: 8, standbyBrightnessTimeout: 60, themeMode: 0,
  statusDisplayMode: 0, autowakeupEnabled: false, buttonBehavior: '', maxPumpPower: 100, minPumpPower: 0,
};

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://x');
  if (url.pathname === '/api/settings') {
    if (req.method === 'POST') {
      let body = '';
      req.on('data', c => (body += c));
      req.on('end', () => {
        for (const [k, v] of new URLSearchParams(body)) settings[k] = v;
        res.writeHead(200, { 'content-type': 'application/json' }).end(JSON.stringify(settings));
      });
      return;
    }
    return res.writeHead(200, { 'content-type': 'application/json' }).end(JSON.stringify(settings));
  }
  if (url.pathname.startsWith('/api/')) return res.writeHead(404).end();
  if (url.pathname === '/preview') return res.writeHead(301, { location: '/preview/' }).end();
  // /preview/ -> sim/wasm (index.html, out/display.{js,wasm}); everything else -> the firmware's WebUI
  // bundle (web/dist, gzipped in place).
  const isPreview = url.pathname.startsWith('/preview/');
  const dist = isPreview ? HERE : path.join(REPO, 'web/dist');
  if (isPreview) {
    let rel = url.pathname.slice('/preview/'.length) || 'index.html';
    if (!/^(index\.html|out\/display\.(js|wasm)|assets\/[\w.-]+)$/.test(rel)) return res.writeHead(404).end();
    const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.wasm': 'application/wasm',
      '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.png': 'image/png' };
    const file = path.join(HERE, rel);
    if (!fs.existsSync(file)) return res.writeHead(404).end();
    res.writeHead(200, { 'content-type': types[path.extname(file)] || 'application/octet-stream', 'cache-control': 'no-cache' });
    return fs.createReadStream(file).pipe(res);
  }
  let file = path.join(dist, path.normalize(url.pathname).replace(/^([/\\])+/, ''));
  if (!file.startsWith(dist)) return res.writeHead(403).end();
  const types = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.svg': 'image/svg+xml',
    '.png': 'image/png', '.json': 'application/json', '.webmanifest': 'application/manifest+json',
    '.woff2': 'font/woff2' };
  let gz = false;
  if (!fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    if (fs.existsSync(file + '.gz')) gz = true;
    else { file = path.join(dist, 'index.html'); gz = true; }
  }
  const headers = { 'content-type': types[path.extname(file)] || 'application/octet-stream' };
  if (gz) headers['content-encoding'] = 'gzip';
  res.writeHead(200, headers);
  fs.createReadStream(gz ? file + '.gz' : file).pipe(res);
});

const wss = new WebSocketServer({ server, path: '/ws' });
const t0 = Date.now();
const CYCLE = 70_000, SHOT_START = 25_000, SHOT_LEN = 30_000;

function simulate() {
  const now = Date.now() - t0;
  const c = now % CYCLE;
  const heat = Math.min(1, now / 20_000);
  const ct = 22 + (93 - 22) * (1 - Math.exp(-4 * heat)) + Math.sin(now / 3000) * 0.15;
  const shot = c >= SHOT_START && c < SHOT_START + SHOT_LEN && now > CYCLE - 10;
  const e = shot ? c - SHOT_START : 0;
  const preinfusion = e < 7000;
  const pt = shot ? (preinfusion ? 3 : 9) : 0;
  const pr = shot ? (preinfusion ? 3 * Math.min(1, e / 2000) : 3 + 6 * Math.min(1, (e - 7000) / 2500)) + Math.random() * 0.1 : 0;
  const fl = shot ? (preinfusion ? 1.2 : 2.0 - (e / SHOT_LEN) * 0.6) : 0;
  const cw = shot ? Math.max(0, ((e - 8000) / (SHOT_LEN - 8000)) * 36) : 0;
  return { ct, pr, pt, fl, cw, shot, e, preinfusion };
}

function frame(full) {
  const s = simulate();
  const msg = {
    tp: 'evt:status',
    ct: +s.ct.toFixed(1), tt: 93, pr: +s.pr.toFixed(2), pt: s.pt, fl: +s.fl.toFixed(2), cw: +s.cw.toFixed(1),
    tf: 0, pkr: s.shot ? 1.2 : 0, pf: s.shot ? +(s.fl * 0.9).toFixed(2) : 0, pw: s.shot ? 70 : 0,
    hp: s.ct < 92 ? 100 : 18, rssi: -58, lat: 12, rtx: 0,
    process: s.shot
      ? { a: 1, s: s.preinfusion ? 'infusion' : 'brew', l: s.preinfusion ? 'Preinfusion' : 'Pump', e: s.e,
          tt: 'volumetric', pt: 36, pp: +s.cw.toFixed(1) }
      : null,
  };
  if (full) {
    Object.assign(msg, {
      m: 1, p: profiles.find(p => p.id === selected)?.label, puid: selected, bt: 1, btd: 0, bta: true, tw: 36,
      cst: 0, tst: 145, sa: false, sca: true, bc: true, scaleSource: 'bluetooth', sbat: 82, lnk: 'ble',
      awl: false, htl: false, hsl: false, up: false, warn: 0, sys: { s: 'ready', m: '', c: 0 },
      cd: true, cp: true, led: false, tofc: false, gp: false, db: false, hs: false, sd: false, hl: false,
    });
  }
  return JSON.stringify(msg);
}

function listProfiles() {
  return profiles.map(p => ({ ...p, selected: p.id === selected, favorite: favorites.has(p.id) }));
}

function handle(ws, msg) {
  const res = { tp: 'res:' + msg.tp.substring(4), rid: msg.rid };
  switch (msg.tp) {
    case 'req:profiles:list':
      res.profiles = msg.minimal ? profiles.map(({ id, label, utility }) => ({ id, label, utility })) : listProfiles();
      break;
    case 'req:profiles:load':
      res.profile = listProfiles().find(p => p.id === msg.id);
      if (!res.profile) res.error = 'Profile not found';
      break;
    case 'req:profiles:select':
      selected = msg.id;
      break;
    case 'req:profiles:favorite':
      favorites.add(msg.id);
      break;
    case 'req:profiles:unfavorite':
      favorites.delete(msg.id);
      break;
    case 'req:profiles:save': {
      const i = profiles.findIndex(p => p.id === msg.profile.id);
      if (i >= 0) profiles[i] = msg.profile; else profiles.push(msg.profile);
      res.profile = msg.profile;
      break;
    }
    case 'req:ota-settings':
      Object.assign(res, { channel: 'nightly', displayVersion: 'v1.8.1-fionn', controllerVersion: 'v1.8.1-fionn',
        latestVersion: 'v1.8.1-fionn', updateAvailable: false, hardware: 'GaggiMate Pro Rev 1.1' });
      break;
  }
  ws.send(JSON.stringify(res));
}

wss.on('connection', ws => {
  ws.send(frame(true));
  let n = 0;
  const timer = setInterval(() => ws.send(frame(++n % 40 === 0)), 250);
  ws.on('message', data => {
    try { handle(ws, JSON.parse(data)); } catch (err) { console.error(err); }
  });
  ws.on('close', () => clearInterval(timer));
});

const PORT = +(process.env.PORT || 8085);
server.listen(PORT, () => console.log(`mock gaggimate on http://localhost:${PORT}`));

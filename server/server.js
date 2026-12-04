// Sixdot server: serves the app and connects it to Meta Muse.
//
// The browser never sees the API key. The app calls three routes here:
//   GET  /api/muse/status      which Muse features are switched on
//   POST /api/muse/chat        { messages:[{role,content}], image?: "data:image/jpeg;base64,..." } -> { text }
//   POST /api/muse/transcribe  { audio: "<base64 WAV, 16 kHz mono>", format: "wav" } -> { text }
//
// Run:  MUSE_API_KEY=... node server/server.js      then open http://localhost:8787
// No dependencies; needs Node 18 or newer.

'use strict';
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const PORT = Number(process.env.PORT) || 8787;
const HOST = process.env.HOST || '127.0.0.1';
const KEY = process.env.MUSE_API_KEY || '';
const BASE = (process.env.MUSE_BASE_URL || 'https://api.meta.ai/v1').replace(/\/+$/, '');
const VIA_OPENROUTER = /openrouter\.ai/.test(BASE);
const MODEL = process.env.MUSE_MODEL || (VIA_OPENROUTER ? 'meta/muse-spark-1.3' : 'muse-spark-1.3');
const STT_MODEL = process.env.MUSE_TRANSCRIBE_MODEL || (VIA_OPENROUTER ? 'meta/muse-voice-transcribe-1.0' : 'muse-voice-transcribe-1.0');
// OpenRouter documents a one-shot /audio/transcriptions route for Muse Voice Transcribe.
// Meta's own API documents a realtime WebSocket instead, so one-shot transcription is opt-in there.
const STT_ON = process.env.MUSE_TRANSCRIBE ? process.env.MUSE_TRANSCRIBE === 'on' : VIA_OPENROUTER;

const ROOT = path.resolve(__dirname, '..');
const MAX_BODY = 12 * 1024 * 1024;
const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css',
  '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml',
  '.md': 'text/markdown; charset=utf-8',
};

const httpErr = (status, message) => Object.assign(new Error(message), { status });

// Small per-address limit so a shared demo link can't run up the API bill.
const hits = new Map();
function allowed(ip) {
  const now = Date.now();
  const list = (hits.get(ip) || []).filter((t) => now - t < 60_000);
  list.push(now);
  hits.set(ip, list);
  return list.length <= 30;
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const parts = [];
    req.on('data', (c) => {
      size += c.length;
      if (size > MAX_BODY) { reject(httpErr(413, 'Request too large')); req.destroy(); return; }
      parts.push(c);
    });
    req.on('end', () => {
      try { resolve(JSON.parse(Buffer.concat(parts).toString('utf8') || '{}')); }
      catch { reject(httpErr(400, 'Body must be JSON')); }
    });
    req.on('error', reject);
  });
}

async function upstream(route, payload) {
  const headers = { 'Content-Type': 'application/json', Authorization: `Bearer ${KEY}` };
  if (VIA_OPENROUTER) { headers['HTTP-Referer'] = 'https://github.com/nazrinb/ytu-hackathon'; headers['X-Title'] = 'Sixdot'; }
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 120_000);
  try {
    const r = await fetch(BASE + route, { method: 'POST', headers, body: JSON.stringify(payload), signal: ctl.signal });
    const raw = await r.text();
    let j = null;
    try { j = JSON.parse(raw); } catch { /* not JSON */ }
    if (!r.ok) {
      const detail = (j && j.error && (j.error.message || j.error)) || raw.slice(0, 300);
      throw httpErr(r.status === 429 ? 429 : 502, `Muse answered ${r.status}: ${detail}`);
    }
    return j || {};
  } catch (e) {
    if (e.name === 'AbortError') throw httpErr(504, 'Muse took too long to answer');
    throw e;
  } finally {
    clearTimeout(timer);
  }
}

async function chat(body) {
  const msgs = (Array.isArray(body.messages) ? body.messages : [])
    .filter((m) => m && (m.role === 'user' || m.role === 'assistant') && typeof m.content === 'string')
    .slice(-24)
    .map((m) => ({ role: m.role, content: m.content.slice(0, 20_000) }));
  if (!msgs.length || msgs[msgs.length - 1].role !== 'user') throw httpErr(400, 'messages must end with a user message');
  if (typeof body.image === 'string' && /^data:image\/(png|jpe?g|webp|gif);base64,/.test(body.image)) {
    const last = msgs[msgs.length - 1];
    last.content = [{ type: 'text', text: last.content }, { type: 'image_url', image_url: { url: body.image } }];
  }
  const r = await upstream('/chat/completions', { model: MODEL, messages: msgs });
  const c = r.choices && r.choices[0] && r.choices[0].message && r.choices[0].message.content;
  const text = Array.isArray(c) ? c.map((p) => p.text || '').join('') : String(c || '');
  return { text: text.trim(), model: MODEL };
}

async function transcribe(body) {
  if (!STT_ON) throw httpErr(501, 'Transcription is switched off on this server');
  const audio = String(body.audio || '');
  if (!audio) throw httpErr(400, 'audio is missing');
  const r = await upstream('/audio/transcriptions', { model: STT_MODEL, input_audio: { data: audio, format: 'wav' } });
  const text = r.text || r.transcript || (Array.isArray(r.results) ? r.results.map((x) => x.text || '').join(' ') : '');
  return { text: String(text).trim() };
}

function sendJson(res, status, obj) {
  res.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(obj));
}

function serveFile(res, urlPath) {
  const rel = urlPath === '/' ? 'index.html' : decodeURIComponent(urlPath).replace(/^\/+/, '');
  // Only the app and its docs are public; server code and tests are not served.
  if (!(rel === 'index.html' || rel.startsWith('docs/'))) { res.writeHead(404).end('Not found'); return; }
  const file = path.resolve(ROOT, rel);
  if (!file.startsWith(ROOT + path.sep)) { res.writeHead(403).end(); return; }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404).end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream', 'X-Content-Type-Options': 'nosniff' });
    res.end(data);
  });
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  try {
    if (url.pathname === '/api/muse/status' && req.method === 'GET') {
      return sendJson(res, 200, { chat: Boolean(KEY), transcribe: Boolean(KEY) && STT_ON, model: MODEL });
    }
    if (url.pathname === '/api/muse/chat' || url.pathname === '/api/muse/transcribe') {
      if (req.method !== 'POST') return sendJson(res, 405, { error: 'Use POST' });
      if (!KEY) return sendJson(res, 503, { error: 'MUSE_API_KEY is not set on the server' });
      if (!allowed(req.socket.remoteAddress || '')) return sendJson(res, 429, { error: 'Too many requests, wait a minute' });
      const body = await readJson(req);
      const out = url.pathname.endsWith('/chat') ? await chat(body) : await transcribe(body);
      return sendJson(res, 200, out);
    }
    if (req.method === 'GET') return serveFile(res, url.pathname);
    res.writeHead(405).end();
  } catch (e) {
    const status = e.status || 500;
    if (status >= 500) console.error(e.message);
    sendJson(res, status, { error: e.message || 'Server error' });
  }
});

server.listen(PORT, HOST, () => {
  console.log(`Sixdot running at http://${HOST === '0.0.0.0' ? 'localhost' : HOST}:${PORT}`);
  console.log(KEY ? `Meta Muse: ${MODEL} via ${BASE}${STT_ON ? `, voice: ${STT_MODEL}` : ''}` : 'Meta Muse is off: set MUSE_API_KEY to switch it on');
});

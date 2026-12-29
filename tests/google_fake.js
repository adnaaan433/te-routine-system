// Runs the original Code.gs with an in-memory Google Sheet. Reads one JSON request per line, answers one per line.
const fs = require('fs'), vm = require('vm'), crypto = require('crypto');
let user = '', props = {}, books = {}, n = 0;
const sheet = () => ({ rows: [], getLastRow() { let i = this.rows.length; while (i && !(this.rows[i - 1] || [])[0]) i--; return i; },
  getRange(r, c, h, w) { const s = this; return { getValues: () => Array.from({ length: h }, (_, i) => (s.rows[r - 1 + i] || ['', '']).slice()), setValues(v) { v.forEach((x, i) => { while (s.rows.length < r + i) s.rows.push(['', '']); s.rows[r - 1 + i] = x.slice(); }); }, clearContent() { for (let i = 0; i < h; i++) s.rows[r - 1 + i] = ['', '']; } }; } });
const book = (name, tabs) => ({ id: 'b' + ++n, name, tabs: tabs || {}, getId() { return this.id; }, getName() { return this.name; }, getSheetByName(t) { return this.tabs[t] || null; }, insertSheet(t) { return this.tabs[t] = sheet(); }, copy(nm) { return book(nm); } });
const g = { console: { log() {} }, SpreadsheetApp: { openById: i => books[i], create: nm => { const b = book(nm); return books[b.id] = b; }, flush() {} },
  PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k] || null, setProperty: (k, v) => { props[k] = v; } }) },
  Session: { getActiveUser: () => ({ getEmail: () => user }), getEffectiveUser: () => ({ getEmail: () => user }) },
  LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock() {} }) }, Utilities: { getUuid: () => crypto.randomUUID(), formatDate: () => 'NOW' }, HtmlService: {} };
vm.createContext(g); vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), g);
require('readline').createInterface({ input: process.stdin }).on('line', l => { const q = JSON.parse(l); user = q.user; let out;
  try { out = { ok: true, r: vm.runInContext(q.fn, g)(...vm.runInContext('(' + JSON.stringify(q.args) + ')', g)) }; } catch (e) { out = { ok: false, e: e.message }; }
  process.stdout.write(JSON.stringify(out === undefined ? null : out) + '\n'); });

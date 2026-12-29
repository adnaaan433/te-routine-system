/* Academic rules R01–R07 for the TE routine. Pure JavaScript: the same file runs in the review page
   and, unchanged, on the Google Apps Script server. No DOM, no network. Bangla texts are made here. */
var Rules = (function () {
const DAYS = ['Saturday','Sunday','Monday','Tuesday','Wednesday'], BD = { Saturday: 'শনিবার', Sunday: 'রবিবার', Monday: 'সোমবার', Tuesday: 'মঙ্গলবার', Wednesday: 'বুধবার', Thursday: 'বৃহস্পতিবার', Friday: 'শুক্রবার' };
const MEET = { day: 'Monday', start: 500, end: 680 }; // R02: 08:20–11:20
const T = s => String(s == null ? '' : s).replace(/\s+/g, ' ').trim(), up = s => T(s).toUpperCase();
const bn = s => String(s).replace(/\d/g, d => '০১২৩৪৫৬৭৮৯'[d]);
const hm = m => { const h = Math.floor(m / 60); return (h > 12 ? h - 12 : h) + ':' + String(m % 60).padStart(2, '0'); };
const part = m => m < 720 ? 'সকাল' : m < 900 ? 'দুপুর' : 'বিকাল';
const span = e => `${part(e.start)} ${bn(hm(e.start))}–${bn(hm(e.end))}`;

/* ---------- reading text ---------- */
function parseTime(s) {
  const m = String(s || '').match(/(\d{1,2})[.:](\d{2})\s*(am|pm)?\s*[-–]\s*(\d{1,2})[.:](\d{2})\s*(am|pm)?/i); if (!m) return null;
  const f = (h, x, a) => { h = +h; if (a) h = h % 12 + (/pm/i.test(a) ? 12 : 0); else if (h < 8) h += 12; return h * 60 + +x; };
  const r = { start: f(m[1], m[2], m[3]), end: f(m[4], m[5], m[6]) }; return r.end > r.start && +m[2] < 60 && +m[5] < 60 ? r : null;
}
function parseLabel(s) {
  const m = String(s || '').match(/\b([A-Z])\s*(\d)(?:\s*-\s*(\d)|(\d))?(?!\d)/i); if (!m) return null;
  const stream = /wet/i.test(s) ? 'Wet' : /app/i.test(s) ? 'Apparel' : /ipe/i.test(s) ? 'IPE' : /yarn/i.test(s) ? 'Yarn' : /fabric/i.test(s) ? 'Fabric' : '';
  return { letter: m[1].toUpperCase(), sec: +m[2], sub: +(m[3] || m[4] || 0), dash: !!m[3], stream };
}
const lab = l => l ? l.letter + l.sec + (l.sub ? (l.dash ? '-' : '') + l.sub : '') + (l.stream ? ' ' + l.stream : '') : '?';
const lkey = l => l ? l.letter + l.sec + (l.sub || '') + l.stream : '?';
function parseCourse(text) {
  const s = String(text || ''), code = s.match(/(\d{4})\s*-\s*(\d{3})(?!\d)/), lt = s.match(/\(?\s*L\s*(\d)\s*[-_. ]*\s*T\s*(\d)\s*\)?/i);
  let rest = s; if (code) rest = rest.replace(code[0], ' '); if (lt) rest = rest.replace(lt[0], ' ');
  const time = parseTime(rest); if (time) rest = rest.replace(/\(?[^()]*\d[.:]\d\d[^()]*\)?/, x => { const k = x.match(/^\s*[A-Z]\s*\d[-\d]*(\s*-?\s*(wet|apparel|ipe|yarn|fabric))?/i); return k && !/^\s*\(/.test(x) ? k[0] : ' '; });
  const label = parseLabel(rest), extra = T(rest.replace(/\b[A-Z]\s*\d(?:\s*-\s*\d|\d)?(?!\d)/i, ' ').replace(/wet|apparel|ipe|yarn|fabric/ig, ' ').replace(/[-–()]/g, ' '));
  return { code: code ? code[1] + '-' + code[2] : '', lt: lt ? 'L' + lt[1] + 'T' + lt[2] : '', label, time, extra };
}
const courseText = e => `${e.code} (${e.lt.replace(/(L\d)(T\d)/, '$1-$2')}) ${lab(e.label)}` + (e.time ? ` (${hm(e.time.start)}-${hm(e.time.end)})` : '');
function parseTeachers(s) {
  return String(s || '').replace(/\)\s+(?=[A-Za-z])/g, '), ').split(',').map(T).filter(Boolean).map(x => { const m = x.match(/^(.*?)\s*\(\s*(\d+)\s*\)?$/); return m ? { t: up(m[1]), n: +m[2] } : { t: up(x), n: null }; });
}
const teacherCount = s => { const p = parseTeachers(s); return p.length && (p.length > 1 || p[0].n) ? p.reduce((a, x) => a + (x.n == null ? 1 : x.n), 0) : null; };
function spread(s, n) { const p = parseTeachers(s), o = []; if (p.length === 1) return Array(n).fill(p[0].t); p.forEach(x => { for (let i = 0; i < (x.n == null ? 1 : x.n); i++) o.push(x.t); }); while (o.length < n) o.push(''); return o.slice(0, n); }
const people = t => up(t).split(/[\/,&+]/).map(T).filter(Boolean); // shared teaching: every person counts

/* ---------- what the offer requires ---------- */
function units(offer) {
  const out = []; if (!offer) return out;
  for (const r of offer.rows) {
    if (!r.per || !r.n) continue; const g = offer.groups.find(g => g.lt === r.lt); if (!g) continue;
    const ts = spread(r.teachers, r.n), whole = r.kind === 'theory' || r.stream || r.n <= g.nSec, k = Math.max(2, Math.ceil(r.n / g.nSec));
    for (let i = 0; i < r.n; i++) out.push({ row: r, code: r.code, lt: r.lt, kind: r.kind, room: r.room, per: r.per, mins: r.mins || (r.kind === 'lab' ? 120 : 90), guess: ts[i], pool: parseTeachers(r.teachers).map(x => x.t), title: r.title,
      label: { letter: g.letter, sec: whole ? i + 1 : Math.floor(i / k) + 1, sub: whole ? 0 : i % k + 1, stream: r.stream } });
  }
  return out;
}
const rowOf = (offer, e) => offer && (offer.rows.find(r => r.per && r.code === e.code && r.lt === e.lt && (r.stream || '') === ((e.label && e.label.stream) || '')) || offer.rows.find(r => r.per && r.code === e.code && r.lt === e.lt));
/* fill what the text leaves out: type, major written without its name, room alias */
function prepare(list, ctx) {
  const al = ctx.alias || {}, one = {}; /* a major with a single theory section holds all its lab groups */
  if (ctx.offer) for (const r of ctx.offer.rows) if (r.stream && r.kind === 'theory' && r.per) one[r.lt + r.stream] = Math.max(one[r.lt + r.stream] || 0, r.n);
  const same = (ctx.offer && ctx.offer.same) || {}; /* two spellings of one teacher */
  return list.map((e, i) => { const t = up(e.teacher), tt = Object.keys(same).length ? t.replace(/[A-Z][A-Z0-9]*/g, x => same[x] || x) : t; if (tt !== t) e = Object.assign({}, e, { teacher: tt }); const r = rowOf(ctx.offer, e), label = e.label && r && r.stream && !e.label.stream ? Object.assign({}, e.label, { stream: r.stream }) : e.label; return Object.assign({}, e, { i, label, whole: !!(label && label.stream && one[e.lt + label.stream] === 1), kind: r ? r.kind : e.grid || (e.end - e.start === 120 ? 'lab' : 'theory'), place: al[up(e.room)] || up(e.room) }); });
}

/* ---------- R06 / R07: can the same student be in both? ---------- */
function relation(a, b, map) {
  const x = a.label, y = b.label; if (!x || !y || a.lt !== b.lt || x.letter !== y.letter) return null;
  if (!!x.stream !== !!y.stream) { const M = x.stream ? x : y, C = x.stream ? y : x; return { sev: 'error', rule: 'R07', what: `${a.lt.replace('T', '-T')}-এর কমন আর মেজর ক্লাস একসঙ্গে`, why: `${lab(C)} থেকেও শিক্ষার্থী ${M.stream} মেজরে থাকতে পারে। তাই একই ব্যাচের কমন ও মেজর ক্লাস একসঙ্গে চলতে পারে না, D নম্বর আলাদা হলেও না।` }; }
  if (x.stream !== y.stream) return null; // different majors: different students
  if (x.stream && a.kind !== b.kind) {
    const L = a.kind === 'lab' ? x : y, H = a.kind === 'lab' ? y : x, m = a.whole ? H.sec : map && map[x.stream] && map[x.stream][L.sec];
    if (m) return m === 'all' || m === H.sec ? { sev: 'error', rule: 'R06', what: `${x.stream} মেজরের একই শিক্ষার্থীদের দুই ক্লাস`, why: `${lab(L)} ল্যাবের শিক্ষার্থীরা ${lab(H)} থিওরিতেও আছে।` } : null;
    if (L.sec === H.sec) return { sev: 'error', rule: 'R06', what: `${lab(L)}-এর দুই ক্লাস একসঙ্গে`, why: `থিওরি ও ল্যাব দুটোতেই ${lab(L)} লেখা। ল্যাব গ্রুপটি অন্য থিওরি সেকশনের হলে “দায়িত্ব ও নিয়ম” পাতায় মিলিয়ে দিন।` };
    return { sev: 'warn', rule: 'R06', what: `${lab(L)} ল্যাব ও ${lab(H)} থিওরিতে একই শিক্ষার্থী আছে কি না`, why: `${x.stream} ল্যাবের ${x.letter}${L.sec} গ্রুপ কোন থিওরি সেকশনের, তা ঠিক করা নেই।` };
  }
  if (x.sec !== y.sec || x.sub && y.sub && x.sub !== y.sub) return null;
  const big = x.sub ? y : x, sm = x.sub ? x : y;
  return { sev: 'error', rule: x.sub === y.sub ? 'R03' : 'R06', what: `${lab(big)}-এর শিক্ষার্থীদের দুই ক্লাস একসঙ্গে`, why: x.sub === y.sub ? `দুটোই ${lab(big)}-এর ক্লাস।` : `${lab(sm)} গ্রুপটি ${lab(big)} সেকশনেরই অংশ।` };
}
const hits = (a, b) => a.day === b.day && a.start < b.end && b.start < a.end;
function pair(a, b, ctx) { // every reason two overlapping classes cannot stand together
  if (!hits(a, b)) return []; const out = [];
  const later = (ctx.offer && ctx.offer.later) || {}; /* 'many': a department name standing for several teachers not yet named */
  for (const t of people(a.teacher)) if (later[t] !== 'many' && people(b.teacher).includes(t)) out.push({ sev: 'error', rule: 'R03', kind: 'teacher', what: `${t} একই সময়ে দুই জায়গায়`, why: `${t}-কে একই সময়ে ${a.room} ও ${b.room}-এ থাকতে হচ্ছে।` });
  if (a.place && a.place === b.place) out.push(/\//.test(a.place) ? { sev: 'warn', rule: 'R03', kind: 'room', what: 'একই লেখা রুমে দুই ক্লাস', why: `“${a.room}” লেখায় কয়েকটি ল্যাব একসঙ্গে আছে। দুটি ক্লাস আলাদা ল্যাবে হচ্ছে কি না নিশ্চিত করুন।` } : { sev: 'error', rule: 'R03', kind: 'room', what: `${a.room} একই সময়ে দুইবার নেওয়া`, why: `একই রুমে দুটি ক্লাস চলতে পারে না।` });
  const r = relation(a, b, ctx.map); if (r) out.push(Object.assign({ kind: 'group' }, r)); return out;
}
/* R02 */
function meeting(e, ctx) {
  if (!hits(e, MEET)) return null; const st = people(e.teacher).map(t => (ctx.status || {})[t]);
  if (st.length && st.every(s => s === 'visit')) return null; const dept = st.includes('dept');
  return { sev: dept ? 'error' : 'warn', rule: 'R02', kind: 'meeting', what: `${e.teacher || 'শিক্ষক'}-এর ক্লাস সোমবারের মিটিংয়ের সময়ে`, why: dept ? `${e.teacher} বিভাগের শিক্ষক। সোমবার সকাল ৮:২০–১১:২০ মিটিংয়ের জন্য রাখা।` : `সোমবার সকাল ৮:২০–১১:২০ মিটিংয়ের জন্য রাখা। ${e.teacher || 'শিক্ষক'} অন্য বিভাগের শিক্ষক কি না কোঅর্ডিনেটর নিশ্চিত করবেন। নিজের বিভাগের হলে ক্লাসটি সরাতে হবে।` };
}

/* R08: days off and time requests, entered by the committee */
function leave(e, ctx) {
  const out = []; for (const t of people(e.teacher)) { const o = (ctx.off || {})[t]; if (!o) continue;
    if ((o.days || []).includes(e.day)) out.push({ sev: 'error', rule: 'R08', kind: 'off', what: `${t}-এর ${BD[e.day]} ছুটি`, why: o.note ? `কারণ: ${o.note}।` : '' });
    else for (const x of o.times || []) if (hits(e, x)) { out.push({ sev: 'warn', rule: 'R08', kind: 'time', what: `${t} ${BD[x.day]} ${span(x)} সময়ে ক্লাস চান না`, why: o.note ? `কারণ: ${o.note}।` : '' }); break; } }
  return out;
}
function cleanOff(o) { // whatever a browser sends, only valid days and times are kept
  o = o || {}; const days = DAYS.filter(d => (o.days || []).includes(d)), ok = n => n === Math.floor(n) && n >= 0 && n < 1440;
  return { days, times: (o.times || []).slice(0, 20).filter(x => x && DAYS.includes(x.day) && ok(x.start) && ok(x.end) && x.end > x.start).map(x => ({ day: x.day, start: x.start, end: x.end })), note: T(o.note).slice(0, 200) };
}
/* teachers to be named later: one line per group, and putting the name in */
function unnamed(offer) { const l = (offer && offer.later) || {}; return units(offer).filter(u => l[u.guess]).map(u => ({ code: u.code, lt: u.lt, key: lkey(u.label), sec: lab(u.label), title: u.title, now: u.guess })); }
function assign(offer, picks, list) { // changes offer rows; returns the positions in list that got a name
  const hit = [], l = offer.later || {}, G = {}; for (const u of units(offer)) (G[u.row.id] = G[u.row.id] || { r: u.row, u: [] }).u.push(u);
  for (const { r, u } of Object.values(G)) { let ch = false; const names = u.map(x => { const p = picks.find(p => p.code === x.code && p.lt === x.lt && p.key === lkey(x.label)), n = p && up(p.name); if (!n || !/^[A-Z][A-Z0-9 .]*$/.test(n) || !l[x.guess] || n === x.guess) return x.guess; ch = true;
      list.forEach((e, i) => { if (e.code === x.code && e.lt === x.lt && lkey(e.label) === lkey(x.label) && up(e.teacher) === x.guess) { hit.push(i); e.teacher = n; } }); return n; });
    if (ch) { const run = []; names.forEach(n => { const z = run[run.length - 1]; if (z && z[0] === n) z[1]++; else run.push([n, 1]); }); r.teachers = run.map(z => `${z[0]} (${z[1]})`).join(', '); } }
  return hit;
}

/* ---------- who is responsible ---------- */
const ownerKey = e => e.label ? e.label.stream ? e.lt + ' ' + e.label.stream : e.label.letter + e.label.sec : '';
function ownerKeys(offer) { const o = []; for (const g of (offer && offer.groups) || []) { if (!offer.rows.some(r => r.lt === g.lt && r.per)) continue; for (let i = 1; i <= g.nSec; i++) o.push({ key: g.letter + i, lt: g.lt }); for (const s of [...new Set(offer.rows.filter(r => r.lt === g.lt && r.stream).map(r => r.stream))]) o.push({ key: g.lt + ' ' + s, lt: g.lt }); } return o; }

/* ---------- full check ----------
   list: [{code,lt,label,teacher,day,start,end,room,cell?,raw?,extra?,time?,slotSpan?,grid?}]
   ctx : {offer,status,alias,map,notes,missing}   ->  cases, one per thing to fix */
const sig = e => [e.code || e.raw, e.lt, lkey(e.label), up(e.teacher), e.day, e.start, e.end].join('~');
function check(list, ctx) {
  const E = prepare(list, ctx), F = [], seen = {}, offer = ctx.offer;
  const add = (kind, rs, es, o) => { // rs: reasons
    o = o || {}; const sev = rs.some(r => r.sev === 'error') ? 'error' : 'warn'; let key = kind + '|' + rs.map(r => r.rule + (r.kind || '')).sort().join('+') + '|' + (o.key || es.map(sig).sort().join('||')); if (seen[key]) key += '#' + ++seen[key]; else seen[key] = 1;
    F.push({ key, kind, sev, rules: [...new Set(rs.map(r => r.rule))], hits: rs.length, title: rs.map(r => r.what).join('; '), why: rs.map(r => r.why).filter(Boolean).join(' '), act: o.act || '', es: es.map(e => e.i), lines: (o.show || es).map(line), cells: es.map(e => e.cell).filter(Boolean).concat(o.cells || []), day: o.day || (es[0] && es[0].day) || '', over: o.over || null, own: [...new Set((o.own || es.map(ownerKey)).filter(Boolean))], needs: o.needs || '' });
  };
  const MOVE = 'যেকোনো একটি ক্লাস এমন সময়ে সরান, যখন শিক্ষক, শিক্ষার্থী ও রুম তিনটিই খালি।';
  for (const e of E) {
    const miss = [!e.code && 'কোর্স কোড', !e.lt && 'লেভেল-টার্ম', !e.label && 'সেকশন', !e.teacher && 'শিক্ষক'].filter(Boolean);
    if (miss.length) add('read', [{ sev: 'error', rule: 'R05', what: `“${T(e.raw) || e.code}” থেকে ${miss.join(', ')} পড়া যাচ্ছে না`, why: '' }], [e], { act: 'ঘরটি ঠিক করে লিখুন, যেমন 0723-314 (L3-T2) F22।' });
    if (e.extra) add('read', [{ sev: 'warn', rule: 'R05', what: `কোর্সের ঘরে বাড়তি লেখা “${e.extra}”`, why: '' }], [e], { act: 'বাড়তি লেখাটি মুছে দিন।' });
    if (e.time && e.slotSpan && (e.time.start !== e.slotSpan.start || e.time.end !== e.slotSpan.end)) add('time', [{ sev: 'warn', rule: 'R01', what: `${lab(e.label)}-এর ক্লাসের সময় কলামের সময়ের সঙ্গে মেলে না`, why: `কলামে ${span(e.slotSpan)}, ঘরে লেখা ${span(e.time)}। যাচাইয়ে ঘরে লেখা সময় ধরা হয়েছে, কিন্তু Excel-এর অন্য শিটগুলো কলামের সময় দেখাবে।` }], [e], { act: 'সময়টি ঠিক আছে কি না নিশ্চিত করুন।' });
    const m = meeting(e, ctx); if (m) add('meeting', [m], [e], { act: m.sev === 'error' ? 'ক্লাসটি সকাল ১১:২০-এর পরে বা অন্য দিনে সরান।' : 'শিক্ষক কোন বিভাগের তা নিশ্চিত করুন।', over: { start: Math.max(e.start, MEET.start), end: Math.min(e.end, MEET.end) } });
    for (const o of leave(e, ctx)) add('off', [o], [e], { act: o.sev === 'error' ? 'ক্লাসটি অন্য দিনে সরান।' : 'সম্ভব হলে অন্য সময়ে সরান, না হলে শিক্ষকের সঙ্গে কথা বলুন।' });
  }
  for (const n of ctx.notes || []) add('sheet', [{ sev: 'warn', rule: 'R05', what: n.text, why: n.why || '' }], [], { key: n.text + '|' + n.day, cells: [n.cell], day: n.day, own: n.own ? [n.own] : [], act: n.act || '' });
  for (let i = 0; i < E.length; i++) for (let j = i + 1; j < E.length; j++) { const rs = pair(E[i], E[j], ctx); if (rs.length) add('clash', rs, [E[i], E[j]], { over: { start: Math.max(E[i].start, E[j].start), end: Math.min(E[i].end, E[j].end) }, act: rs.some(r => r.sev === 'error') ? MOVE : 'কোঅর্ডিনেটরের সঙ্গে কথা বলে নিশ্চিত করুন।' }); }
  /* one teacher for both weekly meetings, repeats on one day */
  const by = {}; for (const e of E) if (e.code && e.label) (by[e.code + e.lt + lkey(e.label)] = by[e.code + e.lt + lkey(e.label)] || []).push(e);
  const used = new Set();
  if (offer) {
    const U = units(offer), um = new Map(U.map(u => [u.code + u.lt + lkey(u.label), u])), stray = [], missing = [], long = {};
    for (const [k, l] of Object.entries(by)) { const u = um.get(k); if (!u) { stray.push(...l); continue; }
      for (const e of l) { const d = e.end - e.start; if (d !== u.mins) (long[u.row.id] = long[u.row.id] || { u, l: [] }).l.push(e);
        const p = people(e.teacher); if (p.length && u.pool.length && p.some(t => !u.pool.includes(t))) add('teacher', [{ sev: 'error', rule: 'R05', kind: 'staff', what: `${lab(e.label)}-এর ${e.code}-এ ${e.teacher}, অফারে নেই`, why: `অফারে এই কোর্সের শিক্ষক: ${u.row.teachers}।` }], [e], { act: 'শিক্ষকের নাম মিলিয়ে ঠিক করুন।' });
        else if (p.length === 1 && u.guess && p[0] !== u.guess) add('teacher', [{ sev: 'warn', rule: 'R05', kind: 'order', what: `${lab(e.label)}-এর ${e.code}: রুটিনে ${e.teacher}, অফারের ক্রমে ${u.guess}`, why: `অফারে লেখা “${u.row.teachers}”। কোন সেকশন কার, তা অফারে আলাদা করে লেখা নেই।` }], [e], { act: 'কোন শিক্ষক কোন সেকশন নেবেন নিশ্চিত করুন।' }); }
      if (new Set(l.map(e => up(e.teacher)).filter(Boolean)).size > 1) add('teacher', [{ sev: 'warn', rule: 'R05', kind: 'split', what: `${lab(l[0].label)}-এর ${l[0].code} দুই ক্লাসে দুই শিক্ষক`, why: '' }], l, { act: 'দুজন মিলে নেন কি না নিশ্চিত করুন।' });
    }
    for (const { u, l } of Object.values(long)) add('length', [{ sev: l.every(e => e.grid === 'theory') && u.kind === 'lab' ? 'warn' : 'error', rule: 'R01', kind: 'mins', what: `${u.code}-এর ক্লাস ${bn(l[0].end - l[0].start)} মিনিট, হওয়ার কথা ${bn(u.mins)} মিনিট`, why: u.kind === 'lab' && l.every(e => e.grid === 'theory') ? `${u.title} থিওরি স্লটে রাখা হয়েছে।` : u.title }], l, { key: u.row.id + '|' + l.map(e => lkey(e.label) + e.day + e.start + e.end).sort(), act: 'সময় ঠিক করুন। এটাই নিয়ম হলে কোর্স অফারে “মিনিট” বদলে দিন।' });
    for (const u of U) { const l = by[u.code + u.lt + lkey(u.label)] || []; if (l.length < u.per) missing.push({ u, need: u.per - l.length, l }); if (l.length > u.per) { l.forEach(e => used.add(e.i)); stray.push(Object.assign({}, l[l.length - 1], { over: l, per: u.per })); } }
    const taken = new Set();
    for (const { u, need, l } of missing) {
      const okT = e => people(e.teacher).some(t => u.pool.includes(t)), free = stray.filter(e => !taken.has(e.i)), h = free.find(e => e.code === u.code && e.lt === u.lt && okT(e)) || free.find(e => !e.over && e.lt === u.lt && lkey(e.label) === lkey(u.label) && okT(e));
      const hs = h ? free.filter(e => e.code === h.code && lkey(e.label) === lkey(h.label)).slice(0, need) : []; hs.forEach(e => { taken.add(e.i); used.add(e.i); });
      const title = `${lab(u.label)}-এর ${u.code} সপ্তাহে ${bn(u.per)} বার হওয়ার কথা, আছে ${bn(l.length)} বার`, kind = u.kind === 'lab' ? 'ল্যাব' : 'থিওরি ক্লাস';
      add('missing', [{ sev: 'error', rule: 'R04', what: title, why: `${u.title}, ${u.row.teachers || 'শিক্ষক লেখা নেই'}।` + (hs.length ? ` ${hs.map(e => `${e.cell ? 'ঘর ' + e.cell : BD[e.day]}-এ`).join(', ')} লেখা ${hs[0].code} ${lab(hs[0].label)}। সম্ভবত টাইপের ভুল।` : l.length ? ` এখন আছে ${l.map(e => BD[e.day] + ' ' + span(e)).join(' ও ')}।` : '') }], hs.map(e => E[e.i]), { key: u.code + u.lt + lkey(u.label) + '|' + l.length + '/' + u.per, own: [ownerKey(u)], act: hs.length ? `এগুলো ${u.code} ${lab(u.label)} হলে লেখাটি ঠিক করুন, না হলে আরও ${bn(need)}টি ${bn(u.mins)} মিনিটের ${kind} যোগ করুন।` : `আরও ${bn(need)}টি ${bn(u.mins)} মিনিটের ${kind} যোগ করুন।`, day: hs[0] ? hs[0].day : '', needs: 'offer' });
    }
    const codes = new Set(offer.rows.map(r => r.lt + r.code));
    for (const e of stray) { if (taken.has(e.i)) continue; const x = E[e.i];
      if (e.over) add('extra', [{ sev: 'error', rule: 'R04', what: `${lab(e.label)}-এর ${e.code} সপ্তাহে ${bn(e.per)} বার হওয়ার কথা, আছে ${bn(e.over.length)} বার`, why: '' }], e.over.map(o => E[o.i]), { act: 'বাড়তি ক্লাসটি বাদ দিন, অথবা অন্য গ্রুপের হলে লেখাটি ঠিক করুন।', needs: 'offer' });
      else if (e.code && e.lt && !codes.has(e.lt + e.code)) add('extra', [{ sev: 'error', rule: 'R05', what: `${e.code} কোর্সটি ${e.lt.replace('T', '-T')}-এর অফারে নেই`, why: '' }], [x], { act: 'কোর্স কোড মিলিয়ে দেখুন।', needs: 'offer' });
      else if (e.code && e.label) add('extra', [{ sev: 'warn', rule: 'R05', kind: 'grp', what: `${lab(e.label)} গ্রুপটি ${e.code}-এর অফারে নেই`, why: `অফারে এই কোর্সের গ্রুপ ${bn((rowOf(offer, e) || {}).n || 0)}টি।` }], [x], { act: 'অফারের গ্রুপ সংখ্যা ঠিক করুন, অথবা ক্লাসটি বাদ দিন।', needs: 'offer' }); }
    for (const e of E) { const r = rowOf(offer, e); if (r && r.kind === 'lab' && r.room !== 'Classroom' && e.room !== r.room && !used.has(e.i)) add('room', [{ sev: 'warn', rule: 'R03', kind: 'suit', what: `${lab(e.label)}-এর ${e.code} ${e.room}-এ`, why: `এই কোর্সের ল্যাব সাধারণত ${r.room}।` }], [e], { act: 'ল্যাবটি উপযুক্ত কি না নিশ্চিত করুন।' }); }
  }
  for (const l of Object.values(by)) for (const d of DAYS) { const s = l.filter(e => e.day === d).sort((a, b) => a.start - b.start); if (s.length > 1 && !s.some(e => used.has(e.i))) add('repeat', [{ sev: 'warn', rule: 'R04', what: `${lab(s[0].label)}-এর ${s[0].code} ${BD[d]} ${bn(s.length)} বার`, why: 'দুটি আলাদা ক্লাস, নাকি একই ক্লাস দুবার লেখা, নিশ্চিত করা দরকার।' }], s, { act: 'ইচ্ছা করে রাখা হলে কোঅর্ডিনেটর মেনে নেবেন।' }); }
  const o = { error: 0, warn: 1 }; return F.sort((a, b) => o[a.sev] - o[b.sev] || DAYS.indexOf(a.day) - DAYS.indexOf(b.day));
}
const line = e => `${lab(e.label)}-এর ${e.code || T(e.raw)}, ${e.teacher || 'শিক্ষক নেই'}, ${BD[e.day]} ${span(e)}, ${e.room}${e.cell ? ` (ঘর ${e.cell})` : ''}`;

/* ---------- mistakes inside the offer ---------- */
function checkOffer(offer) {
  const F = [], by = {}, add = (sev, title, why) => F.push({ key: 'offer|' + title, kind: 'offer', sev, rules: ['R05'], hits: 1, title, why: why || '', act: '', es: [], lines: [], cells: [], day: '', own: [], needs: 'offer' });
  if (!offer) return F; for (const r of offer.rows) (by[r.code] = by[r.code] || []).push(r);
  for (const [c, l] of Object.entries(by)) { const t = [...new Set(l.map(r => r.title))], cr = [...new Set(l.map(r => r.credit))]; if (t.length > 1) add('warn', `${c} দুটি আলাদা কোর্সে ব্যবহার হয়েছে`, t.join(' / ')); else if (cr.length > 1) add('warn', `${c}-এর ক্রেডিট দুই জায়গায় আলাদা: ${l.map(r => `${r.lt} = ${r.credit}`).join(', ')}`, t[0]); }
  for (const r of offer.rows) { const nm = `${r.code} ${r.lt.replace('T', '-T')}${r.stream ? ' ' + r.stream : ''}`; if (!r.per) { add('warn', `${nm} রুটিনে বসবে না ধরা হয়েছে`, `${r.title}। বসাতে হলে “সপ্তাহে” ঘরে সংখ্যা দিন।`); continue; }
    const n = teacherCount(r.teachers); if (!parseTeachers(r.teachers).length) add('error', `${nm}-এর শিক্ষক লেখা নেই`, r.title); else if (n != null && n !== r.n) add('error', `${nm}: শিক্ষকের ভাগে ${bn(n)}টি গ্রুপ, কোর্সে ${bn(r.n)}টি`, `${r.title}, ${r.teachers}`); }
  for (const [t, w] of offer.asks || []) add('warn', t, w);
  for (const [t, k] of Object.entries(offer.later || {})) { const n = unnamed(offer).filter(u => u.now === t).length; if (n) add(k === 'many' ? 'error' : 'warn', `${t}-এর ${bn(n)}টি গ্রুপে শিক্ষকের নাম বসানো বাকি`, k === 'many' ? 'নাম না বসালে এই শিক্ষকদের সংঘর্ষ ধরা যায় না। তাই চূড়ান্ত করার আগে নাম দিতেই হবে।' : 'আপাতত একজন শিক্ষক ধরে সংঘর্ষ দেখা হচ্ছে।');  if (n && k === 'many') F[F.length - 1].kind = 'unnamed'; }
  for (const lt of new Set(offer.rows.filter(r => r.stream).map(r => r.lt))) { if (offer.sure && offer.sure[lt]) continue; /* confirmed by the coordinator */ const s = {}; offer.rows.filter(r => r.lt === lt && r.stream && r.per).forEach(r => (s[r.stream] = s[r.stream] || []).push(`${r.code.slice(-3)} ${r.teachers} ×${r.n}`)); add('warn', `${lt.replace('T', '-T')} মেজরের ভাগ অনুমান করে নেওয়া`, Object.entries(s).map(([k, v]) => k + ': ' + v.join(', ')).join('। ') + '। অফারে “/” দিয়ে লেখা, তাই নিশ্চিত করুন।'); const com = offer.rows.filter(r => r.lt === lt && !r.stream && r.per).map(r => r.code); add('warn', `${lt.replace('T', '-T')}-এ কমন কোর্স ধরা হয়েছে ${com.join(', ')}`, 'এগুলোর সঙ্গে কোনো মেজর ক্লাস একসঙ্গে চলতে পারবে না।'); }
  for (const g of offer.groups) { const l = offer.rows.filter(r => r.lt === g.lt && r.kind === 'lab' && !r.stream && r.per); if (new Set(l.map(r => r.n)).size > 1) add('warn', `${g.lt.replace('T', '-T')}-এর ল্যাবগুলোর গ্রুপ সংখ্যা আলাদা`, l.map(r => `${r.code}: ${bn(r.n)}`).join(', ')); }
  return F;
}

/* ---------- one proposed class against all others (used before every save) ---------- */
function place(e, others, ctx) {
  const all = prepare([e, ...others], ctx), me = all[0], errors = [], warns = [], put = r => (r.sev === 'error' ? errors : warns).push(r.text);
  if (!me.code || !me.lt || !me.label || !me.teacher || !me.room || !DAYS.includes(me.day)) return { errors: ['কোর্স, সেকশন, শিক্ষক, দিন ও রুম সবগুলো দিন।'], warns };
  const r = rowOf(ctx.offer, me), mins = r ? r.mins || (r.kind === 'lab' ? 120 : 90) : me.kind === 'lab' ? 120 : 90;
  if (me.end - me.start !== mins) put({ sev: 'error', text: `${me.code} ${bn(mins)} মিনিটের ক্লাস, এই স্লট ${bn(me.end - me.start)} মিনিটের।` });
  if (ctx.offer) { if (!r) put({ sev: 'error', text: `${me.code} কোর্সটি ${me.lt}-এর অফারে নেই।` }); else { const u = units(ctx.offer).find(u => u.row === r && lkey(u.label) === lkey(me.label)); if (!u) put({ sev: 'error', text: `${lab(me.label)} এই কোর্সের কোনো গ্রুপ নয়।` }); else { const n = all.slice(1).filter(o => o.code === me.code && o.lt === me.lt && lkey(o.label) === lkey(me.label)); if (n.length >= u.per) put({ sev: 'error', text: `${lab(me.label)}-এর ${me.code} সপ্তাহে ${bn(u.per)} বারই হওয়ার কথা, ${bn(n.length)}টি ইতোমধ্যে আছে।` }); if (n.some(o => o.day === me.day)) put({ sev: 'warn', text: `${lab(me.label)}-এর ${me.code} ${BD[me.day]} আরেকবার আছে।` }); if (people(me.teacher).some(t => !u.pool.includes(t))) put({ sev: 'error', text: `${me.teacher} এই কোর্সের অফারে নেই (${r.teachers || 'কেউ লেখা নেই'})।` }); } if (r.kind === 'lab' && r.room !== 'Classroom' && r.room !== me.room) put({ sev: 'warn', text: `এই কোর্সের ল্যাব সাধারণত ${r.room}।` }); } }
  const m = meeting(me, ctx); if (m) put({ sev: m.sev, text: m.why, meet: 1 });
  for (const o of leave(me, ctx)) put({ sev: o.sev, text: o.what + '। ' + o.why });
  for (const o of all.slice(1)) for (const x of pair(me, o, ctx)) put({ sev: x.sev, text: `${x.what}: ${line(o)}। ${x.why}` });
  return { errors, warns, meetingUnknown: !!m && m.sev === 'warn' };
}

/* ---------- progress, compare two lists, member message ---------- */
function coverage(list, ctx) { const c = {}; if (!ctx.offer) return null; const E = prepare(list, ctx); for (const u of units(ctx.offer)) { const k = ownerKey(u), x = c[k] = c[k] || { need: 0, placed: 0, missing: 0, extra: 0 }, n = E.filter(e => e.code === u.code && e.lt === u.lt && lkey(e.label) === lkey(u.label)).length; x.need += u.per; x.placed += Math.min(n, u.per); x.missing += Math.max(0, u.per - n); x.extra += Math.max(0, n - u.per); } return c; }
function diff(a, b) { // class-level change list between two versions
  const id = e => [e.code || e.raw, e.lt, lkey(e.label)].join('|'), at = e => [e.day, e.start, e.end, e.room, up(e.teacher)].join('|'), A = {}, out = []; a.forEach(e => (A[id(e)] = A[id(e)] || []).push(e)); const rest = [];
  for (const e of b) { const l = A[id(e)] || [], i = l.findIndex(x => at(x) === at(e)); if (i >= 0) l.splice(i, 1); else rest.push(e); }
  for (const e of rest) { const l = A[id(e)] || []; if (l.length) out.push({ type: 'moved', from: l.shift(), to: e }); else out.push({ type: 'added', to: e }); }
  Object.values(A).forEach(l => l.forEach(e => out.push({ type: 'removed', from: e }))); return out;
}
/* statuses against the previous version. canSee(f)=false → not resolved, only unverified */
function track(prev, now, accepted, canSee) {
  const K = new Set(now.map(f => f.key)), P = new Set(prev.map(f => f.key)), r = { fresh: [], pending: [], accepted: [], resolved: [], unverified: [] };
  for (const f of now) (accepted[f.key] ? r.accepted : prev.length && !P.has(f.key) ? r.fresh : r.pending).push(f);
  for (const f of prev) if (!K.has(f.key) && !accepted[f.key]) (canSee(f) ? r.resolved : r.unverified).push(f); return r;
}
// Work still to do, not a mistake: a class nobody has placed yet, or a teacher whose name is not known yet. Both still block the final routine.
const todo = f => f.kind === 'missing' && !f.es.length || f.kind === 'unnamed', gap = f => { const m = /^missing\|R04\|(.{8}).*\|(\d+)\/(\d+)$/.exec(f.key); return m ? { code: m[1], n: m[3] - m[2] } : { code: '', n: 0 }; };
function message(name, cases, own, me, names) {
  const mine = cases.filter(f => f.own.some(k => own[k] === me)); if (!mine.length) return ''; const bySec = {};
  mine.forEach(f => { const k = f.own.find(k => own[k] === me); (bySec[k] = bySec[k] || []).push(f); }); let n = 0;
  const rest = mine.filter(todo), errs = mine.filter(f => f.sev === 'error' && !todo(f)).length, chk = mine.length - errs - rest.length, left = rest.reduce((a, f) => a + gap(f).n, 0);
  let t = `আসসালামু আলাইকুম ${name || '[নাম]'} স্যার/ম্যাম। রুটিনে আপনার দায়িত্বে থাকা সেকশনে ${[errs && `${bn(errs)}টি বিষয় ঠিক করা দরকার`, chk && `${bn(chk)}টি বিষয় নিশ্চিত করা দরকার`, left && `${bn(left)}টি ক্লাস বসানো বাকি`].filter(Boolean).join(' আর ')}।\n`;
  for (const k of Object.keys(bySec).sort()) { t += `\n*${k}*\n`; const g = bySec[k].filter(todo); if (g.length) t += `বসানো বাকি: ${g.map(f => `${gap(f).code} ${f.title.split('-এর ')[0]} (${bn(gap(f).n)})`).join(', ')}\n`; for (const f of bySec[k].filter(f => !todo(f))) { n++; t += `${bn(n)}. ${f.sev === 'warn' ? '[নিশ্চিত করুন] ' : ''}${f.title}।\n` + (f.over && f.kind === 'clash' ? `একসঙ্গে পড়েছে ${BD[f.day]} ${span(f.over)}, ${bn(f.over.end - f.over.start)} মিনিট।\n` : '') + f.lines.map(l => '• ' + l + '\n').join('') + (f.why ? f.why + '\n' : '') + (f.act ? f.act + '\n' : '');
    const o = f.own.filter(x => own[x] !== me); if (o.length) t += o.map(x => `${x}-এর দায়িত্বে ${own[x] ? names[own[x]] || '[নাম]' : 'এখনো কেউ নেই, কোঅর্ডিনেটরকে জানান'}`).join(', ') + '। ' + (o.some(x => own[x]) ? 'তাঁর সঙ্গে কথা বলে নিন।' : '') + '\n'; } }
  return t + '\nপরিবর্তনের পর আবার চেক করুন। ধন্যবাদ।';
}
return { DAYS, BD, MEET, T, up, bn, hm, span, parseTime, parseLabel, parseCourse, parseTeachers, teacherCount, courseText, lab, lkey, units, rowOf, prepare, relation, pair, check, checkOffer, place, leave, cleanOff, unnamed, assign, coverage, diff, track, todo, message, ownerKey, ownerKeys, line, people };
})();
if (typeof module !== 'undefined') module.exports = Rules;

// חיפוש סמנטי, היברידי ולפי מילות מפתח במאגר מסמכי 7 באוקטובר. הכול רץ בדפדפן.
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const PAGE = 12, POOL = 120, RRF = 60, K1 = 1.2, B = 0.75;

let META, DOCS, LEXMETA, VEC, LINKS, extractor = null, modelState = "idle";
const chunkCache = new Map(), lexCache = new Map();
let results = [], shown = 0, lastTerms = [], pendingRerun = false;

/* ---------- נרמול מונחים: זהה ל-build_index.py ---------- */
const WORD = /[A-Za-z0-9א-ת]+(?:["'״׳][א-ת]+)?/g;
const PREFIX = new Set("והבלמשכ");
const STOP = new Set("של את על עם אל כי לא גם או אם הוא היא הם הן זה זו זאת אשר כל בין לפי כמו יותר רק עד אך מן the of and to in a is for on that by with as are be this was".split(" "));
function variants(w) {
  w = w.replace(/["'״׳]/g, "");
  if (w.length < 2 || STOP.has(w)) return null;
  const v = new Set([w]);
  const m = w.match(/^([א-ת]{1,4})יי([א-ת])$/);
  if (m) v.add(m[1] + m[2]);
  for (const x of [...v]) {
    if (x.length > 3 && PREFIX.has(x[0])) {
      v.add(x.slice(1));
      if (x.length > 4 && PREFIX.has(x[1])) v.add(x.slice(2));
    }
  }
  return [...v];
}
const queryWords = (q) => [...new Set(q.toLowerCase().match(WORD) || [])].map(variants).filter(Boolean);

const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function crc32(s) { let c = 0xffffffff; for (const b of new TextEncoder().encode(s)) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }

const getJSON = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); });
const lexShard = (k) => lexCache.get(k) || (lexCache.set(k, getJSON(`data/lex/${String(k).padStart(3, "0")}.json`).catch(() => ({}))), lexCache.get(k));
const chunkShard = (k) => chunkCache.get(k) || (chunkCache.set(k, getJSON(`data/chunks/${String(k).padStart(3, "0")}.json`)), chunkCache.get(k));
async function chunk(id) { const s = await chunkShard(Math.floor(id / META.shard)); return s[id % META.shard]; }

/* ---------- טעינה ---------- */
async function init() {
  [META, DOCS, LEXMETA, LINKS] = await Promise.all([getJSON("data/meta.json"), getJSON("data/docs.json"), getJSON("data/lex/meta.json"), getJSON("data/links.json").catch(() => ({}))]);
  const pages = DOCS.docs.reduce((a, d) => a + d.p, 0);
  $("#stats").textContent = `${DOCS.docs.length} מסמכים · ${pages.toLocaleString("he")} עמודים · ${META.chunks.toLocaleString("he")} קטעים`;
  DOCS.folders.forEach((f, i) => $("#grp").insertAdjacentHTML("beforeend", `<option value="${i}">${esc(f)}</option>`));
  fillDocs();
  $("#grp").addEventListener("change", () => { fillDocs(); rerun(); });
  $("#doc").addEventListener("change", rerun);
  document.querySelectorAll('input[name="m"]').forEach((r) => r.addEventListener("change", rerun));
  const hp = new URLSearchParams(location.hash.slice(1)), q = hp.get("q"), m = hp.get("m");
  if (m) { const r = document.querySelector(`input[name="m"][value="${CSS.escape(m)}"]`); if (r) r.checked = true; }
  loadModel(); // ברקע, כדי שהחיפוש הסמנטי יהיה מוכן
  if (q) { $("#q").value = q; run(); }
}
function fillDocs() {
  const g = $("#grp").value;
  const opts = DOCS.docs.map((d, i) => [d, i]).filter(([d]) => g === "" || d.g === +g).sort((a, b) => (a[0].h || a[0].t).localeCompare(b[0].h || b[0].t, "he"));
  $("#doc").innerHTML = '<option value="">כל המסמכים</option>' + opts.map(([d, i]) => `<option value="${i}">${esc(d.h || d.t)}</option>`).join("");
}
async function loadModel() {
  if (modelState !== "idle") return;
  modelState = "loading";
  $("#model").textContent = "טוען את המודל הסמנטי…";
  try {
    const vec = fetch("data/vec.bin").then((r) => { if (!r.ok) throw new Error("vec.bin"); return r.arrayBuffer(); });
    const ready = new Promise((resolve, reject) => {
      worker = new Worker("worker.js", { type: "module" });
      worker.onerror = (e) => reject(new Error(e.message || "worker"));
      worker.onmessage = ({ data }) => {
        if (data.type === "progress") $("#model").textContent = `טוען את המודל הסמנטי… ${Math.round(data.value)}%`;
        else if (data.type === "ready") resolve();
        else if (data.type === "vector") { waiting.get(data.id)?.[0](data.vector); waiting.delete(data.id); }
        else if (data.type === "error") {
          if (waiting.has(data.id)) { waiting.get(data.id)[1](new Error(data.message)); waiting.delete(data.id); }
          else reject(new Error(data.message));
        }
      };
      worker.postMessage({ type: "load", model: META.browserModel });
    });
    [VEC] = await Promise.all([vec.then((b) => new Int8Array(b)), ready]);
    modelState = "ready";
    $("#model").textContent = "המודל הסמנטי מוכן";
    if (pendingRerun) { pendingRerun = false; rerun(); }
  } catch (e) {
    modelState = "failed";
    $("#model").textContent = "המודל הסמנטי לא נטען; פועל חיפוש מילות מפתח בלבד";
    console.error(e);
  }
}

let worker = null, nextId = 0;
const waiting = new Map();
function embed(text) {
  const id = ++nextId;
  return new Promise((res, rej) => { waiting.set(id, [res, rej]); worker.postMessage({ type: "embed", id, text }); });
}

/* ---------- דירוג ---------- */
function allowed() {
  const d = $("#doc").value, g = $("#grp").value;
  if (d !== "") { const [a, b] = DOCS.docs[+d].c; return (id) => id >= a && id < b; }
  if (g !== "") { const ok = new Uint8Array(META.chunks); DOCS.docs.forEach((x) => { if (x.g === +g) ok.fill(1, x.c[0], x.c[1]); }); return (id) => ok[id] === 1; }
  return () => true;
}
async function bm25(words, ok) {
  const scores = new Map(), N = LEXMETA.n;
  for (const vs of words) {
    const best = new Map(); // לכל מילה בשאלה: הניקוד הגבוה מבין הווריאנטים שלה
    for (const t of vs) {
      const post = (await lexShard(crc32(t) % LEXMETA.shards))[t];
      if (!post) continue;
      const idf = Math.log(1 + (N - post.length + 0.5) / (post.length + 0.5));
      for (const [id, tf] of post) {
        if (!ok(id)) continue;
        const s = idf * (tf * (K1 + 1)) / (tf + K1 * (1 - B + B * LEXMETA.len[id] / LEXMETA.avg));
        if (s > (best.get(id) || 0)) best.set(id, s);
      }
    }
    for (const [id, s] of best) scores.set(id, (scores.get(id) || 0) + s);
  }
  return [...scores].sort((a, b) => b[1] - a[1]).slice(0, POOL).map(([id]) => id);
}
async function dense(q, ok) {
  const v = await embed(q), D = META.dims, n = META.chunks, top = [];
  let floor = -Infinity;
  for (let i = 0; i < n; i++) {
    if (!ok(i)) continue;
    let s = 0;
    for (let j = 0, o = i * D; j < D; j++) s += v[j] * VEC[o + j];
    if (top.length < POOL || s > floor) {
      top.push([i, s]);
      if (top.length > POOL * 2) { top.sort((a, b) => b[1] - a[1]); top.length = POOL; floor = top[POOL - 1][1]; }
    }
  }
  return top.sort((a, b) => b[1] - a[1]).slice(0, POOL).map(([i]) => i);
}

/* ---------- הרצה ---------- */
const rerun = () => { if ($("#q").value.trim()) run(); };
let runSeq = 0;
async function run() {
  const q = $("#q").value.trim();
  if (!q) return;
  const my = ++runSeq; // רק החיפוש האחרון מוצג
  let mode = document.querySelector('input[name="m"]:checked').value;
  history.replaceState(null, "", "#q=" + encodeURIComponent(q) + (mode === "hybrid" ? "" : "&m=" + mode));
  const words = queryWords(q), ok = allowed();
  lastTerms = words.flat();
  $("#status").textContent = "מחפש…";
  $("#res").innerHTML = ""; $("#more").hidden = true;
  let note = "";
  if (mode !== "keyword" && modelState !== "ready") {
    if (modelState === "idle") loadModel();
    if (modelState === "loading") { pendingRerun = true; note = " · בינתיים תוצאות מילות מפתח; התוצאות יתעדכנו כשהמודל הסמנטי ייטען"; }
    else note = " · המודל הסמנטי לא זמין, הוצגו תוצאות מילות מפתח";
    mode = "keyword";
  }
  const t0 = performance.now();
  const [lex, sem] = await Promise.all([mode === "semantic" ? [] : bm25(words, ok), mode === "keyword" ? [] : dense(q, ok)]);
  const rr = new Map(), why = new Map();
  [[lex, "מילים"], [sem, "משמעות"]].forEach(([list, tag]) => list.forEach((id, r) => {
    rr.set(id, (rr.get(id) || 0) + 1 / (RRF + r + 1));
    why.set(id, [...(why.get(id) || []), tag]);
  }));
  const ranked = [...rr].sort((a, b) => b[1] - a[1]).map(([id]) => id);
  // קטע אחד לכל עמוד
  const found = [], seen = new Set();
  for (const id of ranked) {
    const c = await chunk(id), key = c[0] + ":" + c[1];
    if (seen.has(key)) continue;
    seen.add(key); found.push({ id, c, why: why.get(id) });
    if (found.length >= 60) break;
  }
  if (my !== runSeq) return;
  results = found; shown = 0;
  $("#res").innerHTML = "";
  $("#status").textContent = results.length
    ? `${results.length} עמודים רלוונטיים · ${Math.round(performance.now() - t0)} מ״ש${note}`
    : "לא נמצאו תוצאות. נסה ניסוח אחר או חיפוש סמנטי." + note;
  more();
}
function highlight(text) {
  if (!lastTerms.length) return esc(text);
  const set = new Set(lastTerms);
  return text.split(/(\s+)/).map((tok) => {
    const ws = (tok.toLowerCase().match(WORD) || []).flatMap((w) => variants(w) || []);
    return ws.some((w) => set.has(w)) ? `<mark>${esc(tok)}</mark>` : esc(tok);
  }).join("");
}
function more() {
  const slice = results.slice(shown, shown + PAGE);
  $("#res").insertAdjacentHTML("beforeend", slice.map(({ c: [d, p, t], why }) => {
    const doc = DOCS.docs[d], link = LINKS[doc.t];
    const title = link ? `<a href="https://drive.google.com/file/d/${esc(link)}/view" target="_blank" rel="noopener" title="פתיחת קובץ ה-PDF (${esc(doc.t)}, עמוד ${p})">${esc(doc.h || doc.t)} ↗</a>` : esc(doc.h || doc.t);
    return `<li><div class="src"><b>${title}</b><span class="pg">עמוד ${p}</span><span class="grp">${esc(DOCS.folders[doc.g])}</span><span class="why">התאמה: ${why.join(" + ")}</span></div>
      <p class="${doc.l === "en" ? "en" : ""}">${highlight(t)}</p></li>`;
  }).join(""));
  shown += slice.length;
  $("#more").hidden = shown >= results.length;
}

$("#f").addEventListener("submit", (e) => { e.preventDefault(); run(); });
$("#more").addEventListener("click", more);
init().catch((e) => { $("#stats").textContent = "טעינת המאגר נכשלה."; console.error(e); });

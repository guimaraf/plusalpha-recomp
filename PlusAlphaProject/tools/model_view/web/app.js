import { Viewer, skin, boneMatrix, HANDS } from "/view3d.js";

const $ = id => document.getElementById(id);
const FX = 4;                                     // secao das magias; as roupas sao 3, 9 e 10
const BONES = { 1: "cintura", 2: "tronco", 3: "cabeça", 5: "braço", 6: "antebraço", 7: "mão", 9: "braço", 10: "antebraço", 11: "mão",
  12: "quadril", 13: "coxa", 14: "perna", 15: "pé", 16: "coxa", 17: "perna", 18: "pé" };
const ANIMS = { 0x100: "postura de luta", 0x101: "agachado" };
const work = new Map();                           // edicoes por lutador, mantidas ate fechar a janela
let viewer, cur, sec = 3, target = "costume", selection = new Set(), anchor = null;
let timeline, clip = null, tick = 0, playing = true, statusTimer, loading = 0;
const GROUPS = ["Movimentos", "Golpes normais", "Golpes únicos", "Especiais", "Supers", "Arremessos", "Defesa e dano", "Fim de round"];

// ------------------------------------------------------------ cores
const rgb5 = v => [v & 31, v >> 5 & 31, v >> 10 & 31];
const to8 = c => Math.round(c * 255 / 31);
const hex = v => "#" + rgb5(v).map(c => to8(c).toString(16).padStart(2, "0")).join("");
const id16 = v => "0x" + v.toString(16).toUpperCase();
const pack = (rgb, old) => {                      // mantem o bit STP e nunca cria o 0x0000, que e transparente
  const v = rgb[0] | rgb[1] << 5 | rgb[2] << 10 | old & 0x8000;
  return v || 0x0421;
};
function shiftHsv(v, dh, ds, dv) {
  const c = rgb5(v).map(x => x / 31), mx = Math.max(...c), d = mx - Math.min(...c);
  let h = !d ? 0 : mx === c[0] ? (c[1] - c[2]) / d % 6 : mx === c[1] ? (c[2] - c[0]) / d + 2 : (c[0] - c[1]) / d + 4;
  h = ((h + dh / 60) % 6 + 6) % 6;
  let s = mx ? d / mx : 0;
  s = ds < 0 ? s * (1 + ds / 100) : d ? s + (1 - s) * ds / 100 : 0;       // cinza continua cinza
  const l = dv < 0 ? mx * (1 + dv / 100) : mx + (1 - mx) * dv / 100;
  const f = n => { const k = (n + h) % 6; return Math.round(31 * l * (1 - s * Math.max(0, Math.min(k, 4 - k, 1)))); };
  return pack([f(5), f(3), f(1)], v);
}

// ------------------------------------------------------------ estado das paletas
const section = () => target === "fx" ? FX : sec;
const pals = () => cur.w.pals[section()];
const snapshot = () => Object.fromEntries(Object.entries(cur.w.pals).map(([k, v]) => [k, v.slice()]));
function remember(before) {
  cur.w.undo.push(before);
  if (cur.w.undo.length > 200) cur.w.undo.shift();
  cur.w.redo = []; cur.w.dirty = true;
}
function diff() {
  const out = {};
  for (const s in cur.w.pals) cur.w.pals[s].forEach((v, i) => { if (v !== cur.orig[s][i]) (out[s] ||= {})[i] = v; });
  return out;
}
function setEdits(edits) {
  for (const s in cur.w.pals) {
    cur.w.pals[s].set(cur.orig[s]);
    for (const i in edits[s] || {}) cur.w.pals[s][i] = edits[s][i];
  }
}

// cores que aparecem no modelo, pela area de textura de cada poligono
function raster(char, s, visit) {                // visit(pal, x, y) para cada texel coberto por um poligono
  const tri = (a, b, c, pal) => {
    const area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    const e = (p, q, x, y) => ((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) / area;
    for (let y = Math.min(a[1], b[1], c[1]); y <= Math.max(a[1], b[1], c[1]); y++)
      for (let x = Math.min(a[0], b[0], c[0]); x <= Math.max(a[0], b[0], c[0]); x++) {
        if (area && (e(a, b, x, y) < -.02 || e(b, c, x, y) < -.02 || e(c, a, x, y) < -.02)) continue;
        visit(pal, x, y);
      }
  };
  for (const part of char.parts) for (const [, uv, pal] of part) if (pal !== null) {
    tri(uv[0], uv[1], uv[2], pal);
    if (uv[3]) tri(uv[1], uv[3], uv[2], pal);
  }
  if (char.cloth) {
    const [u0, v0, u1, v1] = char.cloth.uv;
    tri([u0, v0], [u1, v0], [u0, v1], char.cloth.pal); tri([u1, v0], [u1, v1], [u0, v1], char.cloth.pal);
  }
}
function usage(char, s) {
  if (char.used[s]) return char.used[s];
  const tex = char.textures[s], used = new Set();
  raster(char, s, (pal, x, y) => used.add(pal * 16 + tex.bytes[y * tex.width + x]));
  return char.used[s] = used;
}
const NOPAL = 255;
function texMap(s) {                              // texel -> paleta do poligono que o cobre (NOPAL se nenhum); so para roupas
  if (s === FX) return null;
  if (cur.maps[s]) return cur.maps[s];
  const tex = cur.textures[s], map = new Uint8Array(tex.width * tex.height).fill(NOPAL);
  raster(cur, s, (pal, x, y) => { const i = y * tex.width + x; if (x >= 0 && y >= 0 && x < tex.width && y < tex.height && map[i] === NOPAL) map[i] = pal; });
  return cur.maps[s] = map;
}
function bodyNames(char) {                        // paleta -> partes do corpo que a usam
  const names = {};
  char.bones.forEach((b, i) => {
    const hand = HANDS.find(h => h[0] === i);
    for (const p of hand ? [1, 2, 3].map(k => hand[1] + k) : [b.part]) for (const prim of char.parts[p] || [])
      if (prim[2] !== null) (names[prim[2]] ||= new Set()).add(BONES[i] || "cabelo e acessórios");
  });
  if (char.cloth) (names[char.cloth.pal] ||= new Set()).add(char.cloth.name);
  return names;
}

// ------------------------------------------------------------ paineis
function rgba(values, marked) {
  const out = new Uint8Array(1024);
  values.forEach((v, i) => { if (i < 256) out.set([...rgb5(v).map(to8), v === 0 ? 0 : marked?.has(i) ? 128 : 255], i * 4); });
  return out;
}
function refresh() {                              // cores ou selecao mudaram
  const marks = $("blink").checked && target === "costume" ? selection : null;
  viewer.setPalette(0, rgba(cur.w.pals[sec], marks));
  viewer.setPalette(1, rgba(cur.orig[sec]));
  const values = pals(), orig = cur.orig[section()];
  for (const b of $("palettes").querySelectorAll(".sw")) {
    const i = +b.dataset.i, v = values[i];
    b.style.backgroundColor = v ? hex(v) : "";
    b.classList.toggle("clear", !v); b.classList.toggle("edited", v !== orig[i]);
    b.setAttribute("aria-pressed", selection.has(i));
  }
  $("undo").disabled = !cur.w.undo.length; $("redo").disabled = !cur.w.redo.length;
  $("revert-all").disabled = !Object.keys(diff()).length;
  $("revert").disabled = ![...selection].some(i => values[i] !== orig[i]);
  drawEditor(); drawTexture();
}
function buildPalettes() {
  const box = $("palettes"), s = section(), used = target === "fx" ? null : usage(cur, s), names = cur.bodies;
  box.replaceChildren();
  for (let p = 0; p < Math.min(16, cur.orig[s].length / 16); p++) {
    if (used ? !names[p] : !cur.orig[s].slice(p * 16, p * 16 + 16).some(Boolean)) continue;
    const div = document.createElement("div"), name = document.createElement("button"), row = document.createElement("div");
    div.className = "pal"; row.className = "swatches";
    name.textContent = used ? `${p}: ${[...names[p]].join(", ")}` : `Paleta ${p}`;
    name.onclick = () => select([...Array(16).keys()].map(i => p * 16 + i).filter(i => pals()[i]));
    for (let i = p * 16; i < p * 16 + 16; i++) {
      const b = document.createElement("button"), clear = cur.orig[s][i] === 0, idle = used && !clear && !used.has(i);
      b.className = "sw"; b.dataset.i = i; b.disabled = clear; b.classList.toggle("unused", Boolean(idle));
      b.title = clear ? "Transparente" : `Paleta ${p}, cor ${i % 16}${idle ? " (não aparece no modelo)" : ""}`;
      b.setAttribute("aria-label", b.title);
      b.onclick = e => select([i], e.ctrlKey || e.metaKey, e.shiftKey);
      row.append(b);
    }
    div.append(name, row); box.append(div);
  }
  if (!box.children.length) box.textContent = "Este lutador não usa textura: as cores vêm do código do jogo.";
}
function select(list, toggle, range) {
  commit();
  if (range && anchor !== null) {
    const [a, b] = [anchor, list[0]].sort((x, y) => x - y);
    for (let i = a; i <= b; i++) if (pals()[i]) selection.add(i);
  } else if (toggle) {
    for (const i of list) selection.has(i) ? selection.delete(i) : selection.add(i);
    anchor = list[0];
  } else { selection = new Set(list); anchor = list[0] ?? null; }
  refresh();
}
function drawEditor() {
  const list = [...selection], one = list.length === 1, fx = target === "fx";
  $("editor").hidden = !list.length;
  if (!list.length) return;
  const v = pals()[list[0]], c = rgb5(v);
  $("rgb").hidden = $("picker").hidden = !one;
  $("same").parentElement.hidden = $("blink").parentElement.hidden = fx;
  $("sel-name").textContent = one ? `Paleta ${list[0] >> 4}, cor ${list[0] & 15}` : `${list.length} cores`;
  $("sel-value").textContent = one ? `${hex(v)}  0x${v.toString(16).toUpperCase().padStart(4, "0")}` : "";
  if (one) {
    $("picker").value = hex(v);
    ["r", "g", "b"].forEach((k, i) => { $(k).value = c[i]; $(k).nextElementSibling.textContent = c[i]; });
  }
}
const shownPalette = () => selection.size ? [...selection][0] >> 4 : 0;
// pixels RGBA da textura com as paletas `values`: cada texel usa a paleta do poligono que o cobre (forcePal troca por uma so);
// `over` e a importacao (alfa 255 = cor propria, 128 = transparente, 0 = paleta)
function composeTexture(s, values, { over, forcePal } = {}) {
  const tex = cur.textures[s], map = forcePal === undefined ? texMap(s) : null, n = tex.bytes.length, out = new Uint8ClampedArray(n * 4);
  for (let i = 0; i < n; i++) {
    const p = map ? (map[i] === NOPAL ? 0 : map[i]) : forcePal, v = values[p * 16 + tex.bytes[i]] || 0, o = over ? over[i * 4 + 3] : 0;
    if (o) { if (o > 192) out.set([over[i * 4], over[i * 4 + 1], over[i * 4 + 2], 255], i * 4); }
    else if (v) out.set([...rgb5(v).map(to8), 255], i * 4);
  }
  return out;
}
function drawTexture() {
  const cv = $("texture"), s = section(), tex = cur.textures[s], g = cv.getContext("2d");
  cv.width = tex.width; cv.height = tex.height;
  const px = composeTexture(s, pals(), { forcePal: s === FX ? shownPalette() : undefined, over: s === FX ? null : cur.w.imp[s]?.over });
  g.putImageData(new ImageData(px, tex.width, tex.height), 0, 0);
}

// ------------------------------------------------------------ textura importada (so visual)
const impOf = () => target === "costume" ? cur.w.imp[sec] : undefined;
function syncImport() {                           // envia a importacao da roupa atual ao 3D e atualiza botoes e aviso
  const imp = cur.w.imp[sec], tex = cur.textures[sec];
  viewer.setOver(imp ? imp.over : null, tex.width, tex.height);
  $("import-tex").disabled = target !== "costume";
  $("clear-tex").disabled = !impOf();
  const info = $("tex-info");
  info.hidden = !impOf(); info.classList.toggle("warn", Boolean(imp?.over16));
  info.textContent = imp ? imp.info : "";
}
async function readImage(file, tex) {
  let bmp;
  try { bmp = await createImageBitmap(file, { premultiplyAlpha: "none", colorSpaceConversion: "none" }); }
  catch { try { bmp = await createImageBitmap(file); } catch { throw new Error("Não consegui ler esta imagem. Use um PNG."); } }
  if (bmp.width !== tex.width || bmp.height !== tex.height)
    throw new Error(`A imagem tem ${bmp.width}×${bmp.height}, mas a textura desta roupa tem ${tex.width}×${tex.height}. Edite a textura exportada sem mudar o tamanho.`);
  const cv = document.createElement("canvas"), g = cv.getContext("2d", { willReadFrequently: true });
  cv.width = tex.width; cv.height = tex.height; g.drawImage(bmp, 0, 0);
  bmp.close?.();
  return g.getImageData(0, 0, tex.width, tex.height).data;
}
async function importTexture(file) {
  if (!cur) return;
  if (target !== "costume") throw new Error("A importação vale só para as roupas. Volte para a aba Roupa.");
  const c = cur, s = sec, tex = c.textures[s], img = await readImage(file, tex);
  if (cur !== c) return;
  const n = tex.bytes.length, nPal = Math.min(16, c.orig[s].length / 16), bases = [];
  const same = (cand, i) => {                     // RGB de 8 bits igual, ou os dois transparentes
    const ia = img[i * 4 + 3] >= 128, ca = cand[i * 4 + 3] > 0;
    return ia ? ca && cand[i * 4] === img[i * 4] && cand[i * 4 + 1] === img[i * 4 + 1] && cand[i * 4 + 2] === img[i * 4 + 2] : !ca;
  };
  const add = (name, cand) => { let hits = 0; for (let i = 0; i < n; i++) if (same(cand, i)) hits++; bases.push({ name, cand, hits }); };
  add("composta", composeTexture(s, c.orig[s])); add("composta editada", composeTexture(s, c.w.pals[s]));
  for (let p = 0; p < nPal; p++) { add(`paleta ${p}`, composeTexture(s, c.orig[s], { forcePal: p })); add(`paleta ${p} editada`, composeTexture(s, c.w.pals[s], { forcePal: p })); }
  const best = bases.reduce((a, b) => b.hits > a.hits ? b : a), whole = best.hits < n * .5, map = texMap(s);
  const over = new Uint8Array(n * 4), colors = {};
  let changed = 0;
  for (let i = 0; i < n; i++) {
    if (!whole && same(best.cand, i)) continue;
    changed++;
    if (img[i * 4 + 3] < 128) { over[i * 4 + 3] = 128; continue; }
    const c5 = [0, 1, 2].map(k => Math.round(img[i * 4 + k] * 31 / 255));
    over.set([...c5.map(to8), 255], i * 4);
    const p = map[i] === NOPAL ? 0 : map[i];
    (colors[p] ||= new Set()).add(c5[0] | c5[1] << 5 | c5[2] << 10);
  }
  const list = Object.keys(colors).map(Number).sort((a, b) => a - b), over16 = list.some(p => colors[p].size > 16);
  const info = (whole ? "Imagem usada inteira. " : "") + (list.length ? "Cores da importação por paleta: "
    + list.map(p => `${p}: ${colors[p].size}${colors[p].size > 16 ? " (acima de 16)" : ""}`).join(", ") + ". No jogo cada paleta tem 16 cores." : "A importação não troca nenhuma cor.");
  c.w.imp[s] = { over, info, over16, name: file.name };
  if (sec === s) { syncImport(); refresh(); }
  say(whole ? "A imagem não veio do Model View; ela é usada inteira."
    : `Textura importada (base: ${best.name}): ${changed} texels diferentes. Só aparece no modelo, nada vai para o jogo.`);
}
function clearImport() {
  if (!impOf()) return;
  delete cur.w.imp[sec]; syncImport(); refresh(); say("Textura importada removida.");
}

// ------------------------------------------------------------ edicao
let drag = null;                                  // um arrasto inteiro vira um so passo de desfazer
function edit(fn) {
  if (!drag) {
    const v = pals(), list = new Set([...selection].filter(i => v[i]));
    if ($("same").checked && target === "costume") {
      const same = new Set([...list].map(i => v[i]));
      v.forEach((x, i) => { if (x && same.has(x)) list.add(i); });
    }
    drag = { before: snapshot(), list, base: v.slice(), values: v, s: section() };
  }
  for (const i of drag.list) drag.values[i] = fn(drag.base[i]);
  refresh();
}
function commit() {
  if (!drag) return;
  const { before, values, s } = drag;
  drag = null;
  if (before[s].some((x, i) => x !== values[i])) remember(before);
  for (const k of ["dh", "ds", "dv"]) { $(k).value = 0; $(k).nextElementSibling.textContent = "0"; }
  refresh();
}
function step(from, to) {
  commit();
  if (!cur.w[from].length) return;
  cur.w[to].push(snapshot()); cur.w.pals = cur.w[from].pop(); cur.w.dirty = true;
  refresh();
}

// ------------------------------------------------------------ animacao
const wrap = a => ((a + 2048) % 4096 + 4096) % 4096 - 2048;
export function buildTimeline(a) {                // uma entrada por tick do jogo (0x801157A4 e 0x8011618C)
  const out = [], hands = [1, 1];
  out.starts = [];
  let pos, root, rot;
  a.frames.forEach((f, n) => {
    f.h.forEach((h, i) => { if (h) hands[i] = h; });
    out.starts.push(out.length);
    if (!n) {
      pos = f.pos; root = f.root; rot = f.rot;
      out.push({ pos, root, rot, hands: hands.slice(), frame: 0 });
      return;
    }
    const ticks = Math.max(1, f.t), scale = a.interp ? 1 << a.shift : 1, p0 = pos, r0 = root, a0 = rot;
    for (let k = 1; k <= ticks; k++) {
      const t = k / ticks;
      pos = p0.map((v, i) => v + f.pos[i] * scale * t); root = r0.map((v, i) => v + f.root[i] * t);
      rot = a0.map((v, i) => v + wrap(f.rot[i] - v) * t);
      out.push({ pos, root, rot, hands: hands.slice(), frame: n });
    }
  });
  return out;
}
const byId = id => cur.anims.find(a => a.id === id);
const animOf = id => { const a = byId(id); return a.same === null ? a : byId(a.same); };
function timelineOf(id) {                         // ids desviados pelo jogo tocam a animacao de destino
  if (!cur.timelines.has(id)) {
    const to = cur.redirMap?.get(id), real = to !== undefined && byId(to) ? to : id;
    cur.timelines.set(id, byId(real) ? buildTimeline(animOf(real)) : null);
  }
  return cur.timelines.get(id);
}
const length = () => clip ? clip.anim.length : timeline.length;
function setAnim(id) {
  clip = null; tick = 0; timeline = timelineOf(id);
  $("anim").value = id; $("action").value = ""; $("scrub").max = timeline.length - 1;
}
function setAction(i) {
  clip = cur.clips[i]; tick = 0;
  $("action").value = i; $("anim").value = ""; $("scrub").max = clip.anim.length - 1;
}
// Quadro gravado n: a animacao e os ticks desde que ela comecou (0x801D4EA0 + 0x1D6 e 0x1DA)
function clipPose(c, n) {
  for (let k = n; k >= 0; k--) {
    const tl = timelineOf(c.anim[k]);
    if (tl) return tl[Math.max(0, Math.min(tl.length - 1, c.fr[k]))];
  }
  return timelineOf(cur.clips[0].anim[0])[0];
}
// Posicao no mundo relativa ao primeiro quadro, no referencial do lutador (rotacao 0x4A, 4096 por volta)
function clipPlace(c, n, travel) {
  const back = boneMatrix(0, -c.ry[0], 0, [0, 0, 0]), d = [c.x[n] - c.x[0], c.y[n] - c.y[0], c.z[n] - c.z[0]];
  const local = [0, 1, 2].map(r => back[r] * d[0] + back[4 + r] * d[1] + back[8 + r] * d[2]);
  return boneMatrix(0, c.ry[n] - c.ry[0], 0, travel ? local : [0, 0, 0]);
}
function setPlaying(on) { playing = on; $("play").textContent = on ? "Pausar" : "Tocar"; }
function jog(d) { setPlaying(false); tick = (Math.floor(tick) + d + length()) % length(); }

let lastTime = 0;
function frame(now) {
  requestAnimationFrame(frame);
  const dt = Math.min(.1, (now - lastTime) / 1000);
  lastTime = now;
  if (!cur || !(timeline || clip)) return;
  const total = length();
  if (playing) {
    tick += dt * 60 * $("speed").value;
    if (tick >= total) {
      if ($("loop").checked) tick %= total; else { tick = total - 1; setPlaying(false); }
    }
  }
  const n = Math.floor(tick), travel = $("travel").checked, t = clip ? clipPose(clip, n) : timeline[n];
  $("scrub").value = n; $("frame").textContent = `${n + 1} / ${total}`;
  const pose = { pos: t.pos, root: travel || clip ? t.root : [0, 0, 0], rot: t.rot };
  const place = clip ? clipPlace(clip, n, travel) : null;
  const aim = place && $("follow").checked ? [place[12], place[13] * .6, place[14]] : [0, 0, 0];
  viewer.follow = viewer.follow.map((v, i) => v + (aim[i] - v) * Math.min(1, dt * 8));
  const blink = $("blink").checked && target === "costume" ? .5 + .5 * Math.sin(now / 130) : 0;
  viewer.draw({ matrices: skin(cur.bones, pose, place), hands: t.hands, mode: $("mode").value, lit: $("light").checked, blink, compare: $("compare").checked });
}

// Nome de cada animacao: a primeira acao gravada em que ela aparece (as seguintes viram "parte 2"...)
// Comandos sem nome oficial ("Golpe 236 + soco") so nomeiam o que nenhum golpe com nome mostrou.
function animNames(clips, rest) {
  const out = new Map();
  for (const label of GROUPS) for (const named of [true, false]) for (const c of clips) {
    if (c.grupo !== label || c.nome.startsWith("Golpe ") === named) continue;
    const fresh = [];
    for (const a of c.anim) if (!out.has(a) && !fresh.includes(a) && (!rest.has(a) || c.chave === "parado")) fresh.push(a);
    fresh.forEach((a, k) => out.set(a, c.nome + (k ? ` · parte ${k + 1}` : "")));
  }
  return out;
}

// ------------------------------------------------------------ servidor
function say(text, error = false) {
  clearTimeout(statusTimer);
  $("status").textContent = text; $("status").classList.toggle("error", error);
  if (text) statusTimer = setTimeout(() => say(""), error ? 12000 : 7000);
}
async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("O Model View foi encerrado. Abra o programa de novo."); }
  const data = await r.json();
  if (!r.ok) throw new Error(data.error);
  return data;
}
const attempt = fn => async (...args) => { try { await fn(...args); } catch (e) { say(e.message, true); } };

const load = attempt(async key => {
  const ticket = ++loading, c = await api(`/api/char/${key}`);
  if (ticket !== loading) return;                 // outro lutador foi escolhido enquanto este carregava
  if (cur) commit();
  c.used = {}; c.orig = {}; c.maps = {};
  c.redirMap = new Map((c.redirects || []).map(([a, b]) => [a, b]));
  for (const s in c.textures) {
    const t = c.textures[s];
    t.bytes = Uint8Array.from(atob(t.texels), x => x.charCodeAt(0));
    c.orig[s] = Uint16Array.from(t.palettes);
  }
  c.bodies = bodyNames(c);
  const fresh = !work.has(key);
  if (fresh) work.set(key, { pals: Object.fromEntries(Object.entries(c.orig).map(([k, v]) => [k, v.slice()])), undo: [], redo: [], dirty: false, imp: {} });
  c.w = work.get(key); cur = c;
  if (fresh) setEdits(c.edits);
  $("title").textContent = c.name; document.title = `${c.name} - ${app.name}`;
  for (const b of $("fighters").children) b.setAttribute("aria-current", b.dataset.key === key);
  c.timelines = new Map();
  const rec = c.clips;
  c.clips = rec ? rec.clips : null;
  const names = animNames(c.clips || [], new Set(rec ? rec.rest : []));
  const option = a => {
    const end = a.end === "loop" ? ", repete" : a.end === "jump" ? `, segue em ${id16(a.target)}` : "";
    return new Option(id16(a.id) + (names.has(a.id) ? ` ${names.get(a.id)}` : ANIMS[a.id] ? ` ${ANIMS[a.id]}` : "") + (a.same === null ? ` (${a.frames.length} poses${end})` : ` (igual a ${id16(a.same)})`), a.id);
  };
  $("anim").replaceChildren(...[["Do lutador", a => a.id >= 0x300], ["Comuns a todos", a => a.id < 0x300]].map(([label, pick]) => {
    const g = document.createElement("optgroup");
    g.label = label; g.append(...c.anims.filter(pick).map(option));
    return g;
  }));
  const groups = GROUPS.map(label => {
    const g = document.createElement("optgroup");
    g.label = label;
    (c.clips || []).forEach((k, i) => { if (k.grupo === label) g.append(new Option(k.nome, i)); });
    return g;
  }).filter(g => g.children.length);
  $("action").replaceChildren(new Option(c.clips ? "Escolha uma ação" : "Ações ainda não gravadas para este lutador", ""), ...groups);
  $("action").disabled = !c.clips;
  $("mode").value = key === "16" ? "wire" : "solid";
  $("apply-evil").hidden = key !== "19e" || app.portable;
  viewer.setModel(c);
  const still = (c.clips || []).findIndex(k => k.chave === "parado");
  if (still >= 0) setAction(still); else setAnim(0x100);
  setPlaying(true); drawPresets(c.presets); setSection(sec);
});
function setSection(s) {
  commit();
  sec = s; selection = new Set(); anchor = null;
  for (const b of $("costumes").children) b.setAttribute("aria-pressed", +b.dataset.sec === s);
  for (const b of $("target").children) b.setAttribute("aria-pressed", b.dataset.target === target);
  viewer.setPage(cur.textures[sec]); syncImport(); buildPalettes(); refresh();
}
function drawPresets(names) {
  const key = cur.key;
  $("presets").replaceChildren(...names.map(name => {
    const li = document.createElement("li"), open = document.createElement("button"), del = document.createElement("button");
    open.textContent = name; open.title = "Carregar";
    open.onclick = attempt(async () => {
      const { edits } = await api("/api/preset/load", { key, name });
      if (cur.key !== key) return;
      commit();
      const before = snapshot();
      setEdits(edits); remember(before); cur.w.dirty = false;
      $("preset-name").value = name; refresh(); say(`Predefinição "${name}" carregada.`);
    });
    del.textContent = "Excluir"; del.setAttribute("aria-label", `Excluir ${name}`);
    del.onclick = attempt(async () => {           // pede um segundo clique
      if (del.dataset.sure) return drawPresets((await api("/api/preset/delete", { key, name })).presets);
      del.dataset.sure = 1; del.textContent = "Confirmar";
      setTimeout(() => { delete del.dataset.sure; del.textContent = "Excluir"; }, 3000);
    });
    li.append(open, del);
    return li;
  }));
}
function shoot() {                                // desenha um quadro no tamanho pedido, com ou sem fundo, e salva
  const prev = viewer.args;
  if (!prev) return;
  const gl = viewer.gl, cv = $("view"), k = +$("shot-size").value, dpr = window.devicePixelRatio || 1;
  const max = Math.min(gl.getParameter(gl.MAX_RENDERBUFFER_SIZE), ...gl.getParameter(gl.MAX_VIEWPORT_DIMS));
  const w0 = cv.clientWidth * dpr * k, h0 = cv.clientHeight * dpr * k, f = Math.min(1, max / Math.max(w0, h0));
  const size = [Math.max(1, Math.floor(w0 * f)), Math.max(1, Math.floor(h0 * f))];
  const roupa = { 3: 1, 9: 2, 10: 3 }[sec], frame = Math.floor(tick) + 1, name = `${cur.name} roupa ${roupa} quadro ${frame}.png`;
  viewer.draw({ ...prev, blink: 0 }, { transparent: $("nobg").checked, size });
  download(cv, name);                               // toBlob copia o bitmap agora, antes de voltar ao tamanho da janela
  viewer.draw(prev);
  if (f < 1) say(`Tamanho limitado a ${size[0]}×${size[1]} pelo computador.`);
}
function download(canvas, name) {
  canvas.toBlob(b => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(b); a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  });
}

// ------------------------------------------------------------ eventos
function wire() {
  for (const b of $("costumes").children) b.onclick = () => { commit(); target = "costume"; setSection(+b.dataset.sec); };
  for (const b of $("target").children) b.onclick = () => { commit(); target = b.dataset.target; setSection(sec); };
  $("anim").onchange = e => setAnim(+e.target.value);
  $("action").onchange = e => { if (e.target.value !== "") setAction(+e.target.value); };
  $("play").onclick = () => { if (!playing && tick >= length() - 1) tick = 0; setPlaying(!playing); };
  $("prev").onclick = () => jog(-1); $("next").onclick = () => jog(1);
  $("scrub").oninput = e => { setPlaying(false); tick = +e.target.value; };
  $("reset-view").onclick = () => viewer.resetCamera();
  $("compare").onchange = e => { $("compare-labels").hidden = !e.target.checked; };
  $("blink").onchange = refresh;
  $("undo").onclick = () => step("undo", "redo"); $("redo").onclick = () => step("redo", "undo");
  ["r", "g", "b"].forEach((k, n) => {
    $(k).oninput = e => { const x = +e.target.value; edit(v => { const c = rgb5(v); c[n] = x; return pack(c, v); }); };
    $(k).onchange = commit;
  });
  for (const k of ["dh", "ds", "dv"]) {
    $(k).oninput = () => { $(k).nextElementSibling.textContent = $(k).value; edit(v => shiftHsv(v, +$("dh").value, +$("ds").value, +$("dv").value)); };
    $(k).onchange = commit;
  }
  $("picker").oninput = e => {
    const c = [1, 3, 5].map(i => Math.round(parseInt(e.target.value.slice(i, i + 2), 16) * 31 / 255));
    edit(v => pack(c, v));
  };
  $("picker").onchange = commit;
  $("revert").onclick = () => {
    commit();
    const before = snapshot();
    for (const i of selection) pals()[i] = cur.orig[section()][i];
    remember(before); refresh();
  };
  $("revert-all").onclick = () => {
    commit();
    const before = snapshot();
    setEdits({}); remember(before); refresh(); say("Cores originais restauradas. Use Desfazer para voltar.");
  };
  $("shot").onclick = shoot;
  $("import-tex").onclick = () => $("tex-file").click();
  $("tex-file").onchange = attempt(async e => { const f = e.target.files[0]; e.target.value = ""; if (f) await importTexture(f); });
  $("clear-tex").onclick = clearImport;
  for (const el of [$("stage"), $("texture")]) {
    el.ondragover = e => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); document.body.classList.add("dropping"); } };
    el.ondragleave = () => document.body.classList.remove("dropping");
    el.ondrop = attempt(async e => {
      e.preventDefault(); document.body.classList.remove("dropping");
      const f = e.dataTransfer.files[0];
      if (f) await importTexture(f);
    });
  }
  $("save-tex").onclick = () => download($("texture"), `${cur.name} textura.png`);
  $("texture").onclick = e => {
    const t = cur.textures[section()], r = e.target.getBoundingClientRect();
    const x = Math.floor((e.clientX - r.left) * t.width / r.width), y = Math.floor((e.clientY - r.top) * t.height / r.height);
    const map = texMap(section()), at = y * t.width + x, i = (map ? (map[at] === NOPAL ? 0 : map[at]) : shownPalette()) * 16 + t.bytes[at];
    if (pals()[i]) select([i], e.ctrlKey);
  };
  $("save-form").onsubmit = attempt(async e => {
    e.preventDefault(); commit();
    const c = cur, name = $("preset-name").value, r = await api("/api/preset/save", { key: c.key, name, edits: diff() });
    c.w.dirty = false;
    if (cur === c) drawPresets(r.presets);
    say(`Predefinição "${name}" salva.`);
  });
  $("export").onclick = attempt(async () => { commit(); say(`PAC salvo em ${(await api("/api/export-pac", { key: cur.key, edits: diff() })).path}`); });
  $("apply-evil").onclick = attempt(async () => {
    commit();
    const c = cur, edits = diff(), fx = Boolean(edits[FX]);
    delete edits[FX];
    const { count } = await api("/api/apply-evil", { key: c.key, edits });
    if (!fx) c.w.dirty = false;
    say((count ? `${count} cores gravadas para o mod. Elas entram no jogo na próxima compilação.` : "O mod voltou às cores da receita. Vale na próxima compilação.")
      + (fx ? " As cores da magia não entram por aqui; salve-as em uma predefinição." : ""));
  });

  const cv = $("view");
  let down = null;
  cv.oncontextmenu = e => e.preventDefault();
  cv.onpointerdown = e => { cv.setPointerCapture(e.pointerId); down = { x: e.clientX, y: e.clientY, moved: false, pan: e.button !== 0 || e.shiftKey }; };
  cv.onpointermove = e => {
    if (!down) return;
    const dx = e.clientX - down.x, dy = e.clientY - down.y;
    if (!down.moved && Math.hypot(dx, dy) < 4) return;
    down.moved = true; down.x = e.clientX; down.y = e.clientY;
    if (down.pan) { const k = viewer.dist / cv.clientHeight / 1.6; viewer.pan[0] += dx * k; viewer.pan[1] -= dy * k; }
    else { viewer.yaw += dx * .01; viewer.pitch = Math.max(-1.5, Math.min(1.5, viewer.pitch + dy * .01)); }
  };
  cv.onpointercancel = () => { down = null; };
  cv.onpointerup = e => {
    if (down && !down.moved && !down.pan) {
      const r = cv.getBoundingClientRect(), hit = viewer.pick(e.clientX - r.left, e.clientY - r.top);
      if (hit) {
        if (target === "fx") { commit(); target = "costume"; setSection(sec); }
        select([hit.pal * 16 + hit.idx], e.ctrlKey);
      }
    }
    down = null;
  };
  cv.addEventListener("wheel", e => {
    e.preventDefault(); viewer.dist = Math.max(200, Math.min(6000, viewer.dist * Math.exp(e.deltaY * .001)));
  }, { passive: false });

  addEventListener("keydown", e => {
    if (!cur || e.target.matches("#preset-name, select")) return;
    const k = e.key.toLowerCase(), range = e.target.matches("input[type=range]");
    if (e.ctrlKey && k === "z") { e.preventDefault(); e.shiftKey ? step("redo", "undo") : step("undo", "redo"); }
    else if (e.ctrlKey && k === "y") { e.preventDefault(); step("redo", "undo"); }
    else if (k === " " && !e.target.matches("button, input")) { e.preventDefault(); $("play").click(); }
    else if (!range && k === "arrowleft") jog(-1);
    else if (!range && k === "arrowright") jog(1);
  });
  addEventListener("beforeunload", e => { if ([...work.values()].some(w => w.dirty)) e.preventDefault(); });
  setInterval(() => fetch("/api/ping").catch(() => {}), 20000);
}

const app = { name: "Model View", portable: false };
attempt(async () => {
  Object.assign(app, await api("/api/info"));
  if (app.portable) {
    const head = document.createElement("div");
    head.className = "brand"; head.textContent = app.name;
    const discs = document.createElement("button");
    discs.className = "discs"; discs.textContent = "Discos..."; discs.title = "Importar de novo ou acrescentar o disco do EX2";
    discs.onclick = () => { location.href = "/setup"; };
    $("fighters").prepend(head); app.discs = discs;
  }
  viewer = new Viewer($("view"));
  wire();
  for (const c of await api("/api/chars")) {
    const b = document.createElement("button");
    b.textContent = c.name; b.dataset.key = c.key; b.onclick = () => load(c.key);
    $("fighters").append(b);
  }
  if (app.discs) $("fighters").append(app.discs);
  const start = location.hash.slice(1);
  await load([...$("fighters").children].some(b => b.dataset.key === start) ? start : "19e");
  requestAnimationFrame(frame);
})();

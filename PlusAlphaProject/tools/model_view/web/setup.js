import { t, errText, initLang, onLang, mountLangSwitch, saveLang } from "/i18n.js";

const $ = id => document.getElementById(id);
const ok = { alpha: false, ex2: true };          // o do EX2 e opcional (vazio vale)
const msgs = {};                                  // texto de cada campo como funcao: troca de idioma redesenha
let st = null, timer = 0, last = null, runText = null;

class ApiError extends Error {
  constructor(data) { super(errText(data)); this.data = data; }
}
async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new ApiError({ code: "set_closed", error: t("set.closed") }); }
  const data = await r.json();
  if (!r.ok) throw new ApiError(data);
  return data;
}
const failure = e => () => e instanceof ApiError ? errText(e.data) : e.message;
function msg(kind, fn, cls) { msgs[kind] = { fn, cls: cls || "" }; paintMsg(kind); }
function paintMsg(kind) {
  const m = $(kind + "-msg"), v = msgs[kind];
  m.textContent = v && v.fn ? v.fn() : ""; m.className = "msg " + (v ? v.cls : "");
}
function refresh() { $("import").disabled = !(ok.alpha && ok.ex2); }

async function check(kind) {
  const path = $(kind).value.trim();
  if (!path) {
    ok[kind] = kind === "ex2";
    msg(kind, kind === "ex2" ? () => t("set.no.ex2") : null, "");
    return refresh();
  }
  msg(kind, () => t("set.checking"), "");
  ok[kind] = false; refresh();
  try {
    await api("/api/setup/check", { kind, path });
    ok[kind] = true; msg(kind, () => t("set.recognized"), "ok");
  } catch (e) { msg(kind, failure(e), "bad"); }
  refresh();
}
async function browse(kind) {
  const b = $(kind + "-browse");
  b.disabled = true; b.textContent = t("set.waiting");
  try {
    const { path } = await api("/api/setup/browse", { kind });
    if (path) { $(kind).value = path; await check(kind); }
  } catch (e) { msg(kind, failure(e), "bad"); }
  b.disabled = false; b.textContent = t("set.browse");
}
function show(run) { $("s-discs").hidden = run; $("s-run").hidden = !run; }

function paint(s) {                               // desenha o estado da importacao no idioma atual
  const p = s.progress, pct = p.total ? Math.round(100 * p.done / p.total) : 0;
  $("bar").style.width = (p.state === "done" ? 100 : pct) + "%";
  for (const id of ["start", "retry", "discs-again"]) $(id).hidden = true;
  $("errs").replaceChildren(...Object.entries(p.errors).map(([k, v]) => Object.assign(document.createElement("li"),
    { textContent: `${k === "Importação" ? t("set.import.error") : k}: ${v}` })));
  $("done-note").textContent = "";
  if (p.state === "running") {
    runText = p.current ? () => t("set.importing", { name: p.current, n: p.done + 1, total: p.total }) : () => t("set.preparing");
  } else if (p.state === "done") {
    runText = () => t("set.done", { n: s.count });
    $("start").hidden = false;
    if (!s.has_ex2) $("done-note").textContent = t("set.done.no.ex2");
  } else if (p.state === "error") {
    runText = () => t("set.failed");
    $("retry").hidden = false; $("discs-again").hidden = false;
  }
  if (runText) $("run-text").textContent = runText();
}
async function poll() {
  clearTimeout(timer);
  let s;
  try { s = await api("/api/setup/state"); } catch (e) { runText = failure(e); $("run-text").textContent = runText(); return; }
  last = s; paint(s);
  if (s.progress.state === "running") timer = setTimeout(poll, 400);
}

async function begin() {
  runText = () => t("set.preparing"); $("run-text").textContent = runText(); $("bar").style.width = "0";
  await saveLang();                               // o idioma fica gravado antes da importacao
  try {
    await api("/api/setup/import", { alpha: $("alpha").value, ex2: $("ex2").value });
  } catch (e) { show(false); msg("alpha", failure(e), "bad"); return; }
  show(true); poll();
}

function repaint() {                              // troca de idioma: o que e montado por codigo
  for (const k of ["alpha", "ex2"]) { paintMsg(k); const b = $(k + "-browse"); if (!b.disabled) b.textContent = t("set.browse"); }
  $("intro").textContent = t(st && st.ready ? "set.intro.again" : "set.intro");
  if (last) paint(last);
}

(async () => {
  await initLang();
  mountLangSwitch($("lang"));
  onLang(repaint);
  try { st = await api("/api/setup/state"); } catch (e) { $("intro").textContent = e.message; return; }
  $("app-name").textContent = st.name;
  $("alpha").value = st.alpha; $("ex2").value = st.ex2;
  $("stale").hidden = !st.stale;
  if (st.ready) $("back").hidden = false;
  repaint();
  if (st.progress.state === "running") { show(true); poll(); }
  for (const k of ["alpha", "ex2"]) {
    $(k).addEventListener("change", () => check(k));
    $(k).addEventListener("input", () => { ok[k] = k === "ex2" && !$(k).value.trim(); msg(k, null, ""); refresh(); });
    $(k + "-browse").onclick = () => browse(k);
  }
  if (st.alpha) { await check("alpha"); }
  if (st.ex2) await check("ex2");
  $("import").onclick = begin;
  $("retry").onclick = begin;
  $("discs-again").onclick = () => show(false);
  $("back").onclick = $("start").onclick = () => { location.href = "/"; };
  setInterval(() => fetch("/api/ping").catch(() => {}), 20000);
})();

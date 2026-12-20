// Tela do disco do pacote (ModelView Ex2 Plus): um disco so.
import { t, errText, initLang, onLang, mountLangSwitch, saveLang } from "/i18n2.js";

const $ = id => document.getElementById(id);
let valid = false, note = null;                   // note: {fn, cls}; o texto e funcao para a troca de idioma redesenhar
let st = null, timer = 0, last = null, runText = null;

class ApiError extends Error {
  constructor(data) { super(errText(data)); this.data = data; }
}
async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error(t("set.closed")); }
  const data = await r.json();
  if (!r.ok) throw new ApiError(data);
  return data;
}
const failure = e => () => e instanceof ApiError ? errText(e.data) : e.message;
function msg(fn, cls) { note = fn && { fn, cls: cls || "" }; paintMsg(); }
function paintMsg() { $("ex2-msg").textContent = note ? note.fn() : ""; $("ex2-msg").className = "msg " + (note ? note.cls : ""); }
function setValid(v) { valid = v; $("import").disabled = !valid; }

async function check() {
  const path = $("ex2").value.trim();
  setValid(false);
  if (!path) return msg(null);
  msg(() => t("set.checking"));
  try {
    await api("/api/setup/check", { path });
    if ($("ex2").value.trim() !== path) return;   // o campo mudou durante a conferencia
    setValid(true); msg(() => t("set.recognized"), "ok");
  } catch (e) { msg(failure(e), "bad"); }
}
async function browse() {
  const b = $("ex2-browse");
  b.disabled = true; b.textContent = t("set.waiting");
  try {
    const { path } = await api("/api/setup/browse", {});
    if (path) { $("ex2").value = path; await check(); }
  } catch (e) { msg(failure(e), "bad"); }
  b.disabled = false; b.textContent = t("set.browse");
}
function show(run) { $("s-discs").hidden = run; $("s-run").hidden = !run; }

function paint(s) {                               // desenha o estado da importacao no idioma atual
  const p = s.progress, pct = p.total ? Math.round(100 * p.done / p.total) : 0;
  $("bar").style.width = (p.state === "done" ? 100 : pct) + "%";
  for (const id of ["start", "retry", "discs-again"]) $(id).hidden = true;
  $("errs").replaceChildren(...Object.entries(p.errors).map(([k, v]) => Object.assign(document.createElement("li"),
    { textContent: `${k === "Importação" ? t("set.import.error") : k}: ${v}` })));
  if (p.state === "running") {
    runText = p.current ? () => t("set.importing", { name: p.current, n: p.done + 1, total: p.total }) : () => t("set.preparing");
  } else if (p.state === "done") {
    runText = () => t("set.done", { n: s.count });
    $("start").hidden = false;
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
    await api("/api/setup/import", { path: $("ex2").value });
  } catch (e) { show(false); msg(failure(e), "bad"); return; }
  show(true); poll();
}
function repaint() {                              // troca de idioma: o que e montado por codigo
  paintMsg();
  const b = $("ex2-browse");
  b.textContent = t(b.disabled ? "set.waiting" : "set.browse");
  $("intro").textContent = t(st && st.ready ? "set.intro.again" : "set.intro");
  if (last) paint(last);
}

(async () => {
  await initLang();
  mountLangSwitch($("lang"));
  onLang(repaint);
  try { st = await api("/api/setup/state"); } catch (e) { $("intro").textContent = e.message; return; }
  $("app-name").textContent = st.name;
  $("ex2").value = st.ex2;
  $("stale").hidden = !st.stale;
  $("back").hidden = !st.ready;
  repaint();
  if (st.progress.state === "running") { show(true); poll(); }
  $("ex2").addEventListener("change", check);
  $("ex2").addEventListener("input", () => { setValid(false); msg(null); });
  $("ex2-browse").onclick = browse;
  $("import").onclick = $("retry").onclick = begin;
  $("discs-again").onclick = () => show(false);
  $("back").onclick = $("start").onclick = () => { location.href = "/"; };
  setInterval(() => fetch("/api/ping").catch(() => {}), 20000);
  if (st.ex2) await check();
})();

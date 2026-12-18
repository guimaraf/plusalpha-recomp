"use strict";
const $ = id => document.getElementById(id);
const ok = { alpha: false, ex2: true };          // o do EX2 e opcional (vazio vale)
let st = null, timer = 0;

async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("O programa foi encerrado. Abra-o de novo."); }
  const data = await r.json();
  if (!r.ok) throw new Error(data.error);
  return data;
}
function msg(kind, text, cls) { const m = $(kind + "-msg"); m.textContent = text; m.className = "msg " + (cls || ""); }
function refresh() { $("import").disabled = !(ok.alpha && ok.ex2); }

async function check(kind) {
  const path = $(kind).value.trim();
  if (!path) {
    ok[kind] = kind === "ex2";
    msg(kind, kind === "ex2" ? "Sem este disco, o Sagat não aparece." : "", "");
    return refresh();
  }
  msg(kind, "Conferindo...", "");
  ok[kind] = false; refresh();
  try {
    await api("/api/setup/check", { kind, path });
    ok[kind] = true; msg(kind, "Disco reconhecido.", "ok");
  } catch (e) { msg(kind, e.message, "bad"); }
  refresh();
}
async function browse(kind) {
  const b = $(kind + "-browse");
  b.disabled = true; b.textContent = "Aguardando...";
  try {
    const { path } = await api("/api/setup/browse", { kind });
    if (path) { $(kind).value = path; await check(kind); }
  } catch (e) { msg(kind, e.message, "bad"); }
  b.disabled = false; b.textContent = "Procurar...";
}
function show(run) { $("s-discs").hidden = run; $("s-run").hidden = !run; }

async function poll() {
  clearTimeout(timer);
  let s;
  try { s = await api("/api/setup/state"); } catch (e) { $("run-text").textContent = e.message; return; }
  const p = s.progress, pct = p.total ? Math.round(100 * p.done / p.total) : 0;
  $("bar").style.width = (p.state === "done" ? 100 : pct) + "%";
  for (const id of ["start", "retry", "discs-again"]) $(id).hidden = true;
  $("errs").replaceChildren(...Object.entries(p.errors).map(([k, v]) => Object.assign(document.createElement("li"), { textContent: `${k}: ${v}` })));
  $("done-note").textContent = "";
  if (p.state === "running") {
    $("run-text").textContent = p.current ? `Importando ${p.current}... ${p.done + 1}/${p.total}` : "Preparando...";
    timer = setTimeout(poll, 400);
  } else if (p.state === "done") {
    $("run-text").textContent = `Pronto: ${s.count} lutadores importados.`;
    $("start").hidden = false;
    if (!s.sagat) $("done-note").textContent = "Sem o disco do EX2, o Sagat não aparece. Use \"Discos...\" na tela principal para acrescentá-lo depois.";
  } else if (p.state === "error") {
    $("run-text").textContent = "A importação falhou em parte dos lutadores.";
    $("retry").hidden = false; $("discs-again").hidden = false;
  }
}

async function begin() {
  $("run-text").textContent = "Preparando..."; $("bar").style.width = "0";
  try {
    await api("/api/setup/import", { alpha: $("alpha").value, ex2: $("ex2").value });
  } catch (e) { msg("alpha", e.message, "bad"); return; }
  show(true); poll();
}

(async () => {
  try { st = await api("/api/setup/state"); } catch (e) { $("intro").textContent = e.message; return; }
  $("app-name").textContent = st.name;
  $("alpha").value = st.alpha; $("ex2").value = st.ex2;
  $("stale").hidden = !st.stale;
  if (st.ready) {
    $("intro").textContent = "Importar de novo, ou acrescentar o disco do EX2 para ter o Sagat. A biblioteca atual continua valendo até a nova importação terminar.";
    $("back").hidden = false;
  }
  if (st.progress.state === "running") { show(true); poll(); }
  for (const k of ["alpha", "ex2"]) {
    $(k).addEventListener("change", () => check(k));
    $(k).addEventListener("input", () => { ok[k] = k === "ex2" && !$(k).value.trim(); msg(k, "", ""); refresh(); });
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

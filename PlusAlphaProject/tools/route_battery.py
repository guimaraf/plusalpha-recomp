#!/usr/bin/env python3
"""Roda as rotas de auto_routes/ em sequencia, com o coletor somente leitura ligado em cada uma.

Cada rota usa auto_session.py run (monitor 1, janela oculta) e, em paralelo, bloco_b_collector.py
--attach --no-arm, que registra PCs interpretados e entradas nativas por arquivo. No fim grava
bateria.json com o resultado de cada rota. Rotas que precisam do card liberado recebem uma COPIA de
saves/card1AllUnlock.mcd; saves/ nunca e escrito.

  python route_battery.py --build-dir build-auto-f30b --out <pasta nova> [--routes a,b]
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import auto_session as AS  # noqa: E402
import bloco_b_collector as BC  # noqa: E402

NEEDS_CARD = {"f31d_memcard_a", "f31d_options_misc", "f31d_options_plus",
              "secret_sweep_versus", "secret_sweep_watch"}


def route_names(text=None):
    have = sorted(p.stem for p in AS.ROUTES_DIR.glob("*.json"))
    if not text:
        return have
    names = [x.strip() for x in text.split(",") if x.strip()]
    missing = [n for n in names if n not in have]
    if missing:
        raise ValueError(f"rotas inexistentes: {missing}")
    return names


def snapshot_misses(folder):
    """miss_total de cada leitura do coletor (nem toda rota tem passo dispatch_misses)."""
    f = Path(folder) / "snapshots.jsonl"
    rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.is_file() else []
    return [r["miss_total"] for r in rows if r.get("miss_total") is not None]


def digest(run, resumo, snaps=()):
    """Resultado curto de uma rota a partir do run.json e do resumo.json do coletor."""
    fora = resumo.get("pcs_fora_bios_quarentena", {})
    misses = [m.get("miss_total") for m in run.get("miss_log", []) if m.get("miss_total") is not None] + list(snaps)
    return {"falha_rota": run.get("failed"), "exit_code": run.get("shutdown", {}).get("exit_code"),
            "miss_total": max(misses) if misses else None,
            "pcs_interpretados": [f"{r['arquivo']}|{r['pc']}" for r in fora.get("lista", [])],
            "entradas_nativas": resumo.get("nativo", {}).get("entradas_observadas_total"),
            "ambiguas": resumo.get("nativo", {}).get("ambiguas", {}).get("entradas"),
            "polls_com_falha": resumo.get("polls_com_falha")}


def approved(r):
    return r["rc"] == 0 and not r["falha_rota"] and r["miss_total"] == 0 and not r["pcs_interpretados"] \
        and r["entradas_nativas"] is not None


def run_one(name, build, out, port):
    ev = out / name
    (ev / "memcard").mkdir(parents=True)
    if name in NEEDS_CARD:
        shutil.copyfile(BC.CARD_SRC, ev / "memcard" / "card1.mcd")
    t0 = time.time()
    col_log = open(ev / "coletor.log", "w", encoding="utf-8")
    col = subprocess.Popen([sys.executable, str(TOOLS_DIR / "bloco_b_collector.py"), "--attach", "--wait-port",
                            "180", "--no-arm", "--no-console", "--max-fails", "4", "--build-dir", str(build),
                            "--port", str(port), "--out-base", str(ev / "coletor"), "--mark", name],
                           stdout=col_log, stderr=subprocess.STDOUT)
    try:
        with open(ev / "rota.log", "w", encoding="utf-8") as log:
            rc = subprocess.run([sys.executable, str(TOOLS_DIR / "auto_session.py"), "run", "--build-dir", str(build),
                                 "--route", name, "--evidence-dir", str(ev), "--port", str(port)],
                                stdout=log, stderr=subprocess.STDOUT).returncode
    except BaseException:
        col.kill()                       # bateria interrompida: nao deixa o coletor orfao
        raise
    try:
        col.wait(timeout=90)
    except subprocess.TimeoutExpired:
        col.kill()                       # so o coletor iniciado por esta bateria
        col.wait(timeout=10)
    col_log.close()
    res = sorted((ev / "coletor").glob("*/resumo.json"))
    run = json.loads((ev / "run.json").read_text(encoding="utf-8")) if (ev / "run.json").is_file() else {}
    r = digest(run, json.loads(res[-1].read_text(encoding="utf-8")) if res else {},
               snapshot_misses(res[-1].parent) if res else ())
    r.update(rota=name, rc=rc, segundos=round(time.time() - t0, 1), resumo=str(res[-1]) if res else None)
    r["aprovada"] = approved(r)
    return r


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--routes", help="nomes separados por virgula (padrao: todas)")
    ap.add_argument("--port", type=int, default=AS.DEFAULT_PORT)
    args = ap.parse_args(argv)
    build = AS.resolve_build_dir(args.build_dir)
    names = route_names(args.routes)
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        ap.error(f"pasta de evidencia existente preservada: {out}")
    out.mkdir(parents=True, exist_ok=True)
    before = BC.preflight_saves()
    rows = []
    for n in names:
        rows.append(run_one(n, build, out, args.port))
        r = rows[-1]
        print(f"{n}: {'APROVADA' if r['aprovada'] else 'REPROVADA'} misses={r['miss_total']} "
              f"interpretados={len(r['pcs_interpretados'])} nativas={r['entradas_nativas']} "
              f"({r['segundos']} s)", flush=True)
        intact = BC.preflight_saves() == before
        (out / "bateria.json").write_text(json.dumps({"build_dir": str(build), "saves_inalterados": intact,
                                                      "rotas": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
        if not intact:
            print("ERRO: saves/ mudou; bateria interrompida", file=sys.stderr)
            return 2
    return 0 if all(r["aprovada"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())

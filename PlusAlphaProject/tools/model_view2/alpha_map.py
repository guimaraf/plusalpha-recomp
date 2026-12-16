#!/usr/bin/env python3
"""Compara as animacoes dos lutadores do EX2 Plus com as do EX Plus Alpha e herda os nomes gravados no alpha.

Etapa 1 da importacao de lutadores do EX2 (docs/IMPORTAR_LUTADOR_EX2.md). Le os dois discos do jogador e as
gravacoes do Model View (local/model_view/clips/PLxx.json, feitas por tools/model_view/record_moves.py).

Para cada par de lutadores (mesmo personagem nos dois jogos), cada animacao do banco do EX2 (ids 0x300+) recebe a
mais proxima do alpha, pela diferenca media dos angulos dos ossos quadro a quadro (4096 = uma volta):
  igual      mesma quantidade de quadros e diferenca < 1 (na pratica, 0)
  parecida   diferenca < 60 (cerca de 5 graus por osso)
  exclusiva  o resto: animacao nova do EX2, sem nome herdado
As acoes gravadas no alpha cujas animacoes do lutador sao todas "iguais" passam para o EX2 com os ids trocados.

  python tools/model_view2/alpha_map.py                 # todos os pares
  python tools/model_view2/alpha_map.py --pairs 0C:0C   # so o Ryu

Saida (ignorada pelo Git): local/model_view2/alpha_map/PLxx.json (por lutador do EX2) e resumo.json.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
PROJECT = TOOLS.parent
sys.path[:0] = [str(HERE), str(TOOLS)]

import ex2_formats as X  # noqa: E402
import extract_psx_exe as disc_reader  # noqa: E402
import formats as F  # noqa: E402

DISC_A = PROJECT / "disc-a" / "Street Fighter EX Plus Alpha (USA).bin"
DISC_X = PROJECT / "disc-ex2" / "Street Fighter EX2 Plus (USA).bin"
CLIPS_A = PROJECT / "local" / "model_view" / "clips"
OUT = PROJECT / "local" / "model_view2" / "alpha_map"

# Mesmo personagem nos dois jogos: id do EX2 -> id do alpha. Bison do EX2 = M. Bison do alpha (0x14);
# Garuda do EX2 = Garuda do alpha (0x15). Os ids alternativos do EX2 (0x12, 0x13, 0x14, 0x1A..0x1C) usam o banco
# de outro lutador e entram pelo id principal.
PAIRS = {
    0x00: 0x00,  # Kairi
    0x01: 0x01,  # Hokuto
    0x03: 0x03,  # D. Dark
    0x04: 0x04,  # Pullum
    0x06: 0x06,  # Skullomania
    0x08: 0x08,  # C. Jack
    0x09: 0x09,  # Guile
    0x0A: 0x18,  # Dhalsim
    0x0B: 0x15,  # Garuda
    0x0C: 0x0C,  # Ryu
    0x0D: 0x0D,  # Ken
    0x0E: 0x0E,  # Chun-Li
    0x0F: 0x0F,  # Zangief
    0x15: 0x14,  # M. Bison
    0x17: 0x02,  # Darun
}
SAME, SIMILAR = 1.0, 60.0


class Disc:
    def __init__(self, path):
        self.path = path

    def read(self, name):
        with open(self.path, "rb") as h:
            lba, size = disc_reader.find_file(h, name)
            return b"".join(disc_reader.read_user_sector(h, lba + i) for i in range((size + 2047) // 2048))[:size]


def rotations(anim):
    return [f["rot"] for f in anim["frames"]]


def distance(fa, fb):
    """Diferenca media de angulo por osso e por eixo, com as duas animacoes reamostradas no tamanho da maior."""
    if not fa or not fb:
        return float("inf")
    n = max(len(fa), len(fb))
    total = 0.0
    for i in range(n):
        ra, rb = fa[i * len(fa) // n], fb[i * len(fb) // n]
        total += sum(min((x - y) % 4096, (y - x) % 4096) for x, y in zip(ra, rb)) / len(ra)
    return total / n


def classify(ex2_anims, alpha_anims):
    """Devolve, por id do EX2, a melhor animacao do alpha e a classe. Entradas repetidas (`same`) seguem a original."""
    pool = [a for a in alpha_anims if a["same"] is None]
    out = {}
    for a in ex2_anims:
        if a["same"] is not None:
            continue
        fa = rotations(a)
        best = min(pool, key=lambda b: distance(fa, rotations(b)))
        d = distance(fa, rotations(best))
        same_len = len(a["frames"]) == len(best["frames"])
        cls = "igual" if d < SAME and same_len else "parecida" if d < SIMILAR else "exclusiva"
        out[a["id"]] = {"alpha": best["id"], "classe": cls, "dist": round(d, 1), "quadros": len(a["frames"]),
                        "quadros_alpha": len(best["frames"])}
    for a in ex2_anims:
        if a["same"] is not None and a["same"] in out:
            out[a["id"]] = {**out[a["same"]], "repete": a["same"]}
    return out


def carry_clips(table, clips):
    """Acoes do alpha que so usam animacoes iguais (ou comuns) passam para o EX2 com os ids do EX2."""
    back = {}
    for xid, m in sorted(table.items()):
        if m["classe"] == "igual":
            back.setdefault(m["alpha"], xid)
    kept, dropped = [], []
    for c in clips:
        own = {a for a in c["anim"] if a >= 0x300}
        if own <= set(back):
            kept.append({**c, "anim": [back.get(a, a) if a >= 0x300 else a for a in c["anim"]], "origem": "alpha"})
        else:
            dropped.append(c["nome"])
    return kept, dropped


def common_check(da, dx):
    """As animacoes comuns (ids < 0x300) do alpha (STG2/S00D.PAC) e do EX2 (PL2/BAS.PAC) sao iguais?"""
    ca = {a["id"]: a for a in F.decode_common(da.read("STG2/S00D.PAC")) if a["same"] is None}
    cx = {a["id"]: a for a in X.decode_common(dx.read("PL2/BAS.PAC")) if a["same"] is None}
    equal = [i for i in ca if i in cx and rotations(ca[i]) == rotations(cx[i])]
    return {"alpha": len(ca), "ex2": len(cx), "iguais_mesmo_id": len(equal),
            "so_ex2": sorted(f"{i:#05x}" for i in cx if i not in ca)}


def run(pairs, da, dx, out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    summary = {"comuns": common_check(da, dx), "lutadores": {}}
    for xid, aid in pairs.items():
        ex2 = X.decode_anims(dx.read(X.pac_path(xid)))
        alpha = F.decode_anims(da.read(f"PL/P{aid:02X}.PAC"))
        table = classify(ex2, alpha)
        clip_file = CLIPS_A / f"PL{aid:02X}.json"
        clips = json.loads(clip_file.read_text(encoding="utf-8")) if clip_file.exists() else {"clips": [], "postura": []}
        kept, dropped = carry_clips(table, clips["clips"])
        counts = {k: sum(1 for m in table.values() if m["classe"] == k and "repete" not in m)
                  for k in ("igual", "parecida", "exclusiva")}
        data = {"lutador_ex2": xid, "lutador_alpha": aid, "contagem": counts,
                "animacoes": {f"{k:#05x}": v for k, v in sorted(table.items())},
                "postura": [next((x for x, m in table.items() if m["alpha"] == p and m["classe"] == "igual"), None)
                            for p in clips.get("postura", [])],
                "clips": kept, "sem_heranca": dropped}
        (out / f"PL{xid:02X}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        summary["lutadores"][f"{xid:02X}"] = {"alpha": f"{aid:02X}", **counts, "acoes_herdadas": len(kept),
                                              "acoes_alpha": len(clips["clips"])}
        print(f"EX2 {xid:02X} <- alpha {aid:02X}: {counts}  acoes {len(kept)}/{len(clips['clips'])}", flush=True)
    (out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("comuns:", summary["comuns"])
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs", help="lista EX2:alpha em hexa, ex. 0C:0C,00:00 (padrao: todos)")
    args = ap.parse_args()
    pairs = PAIRS
    if args.pairs:
        pairs = {int(x, 16): int(a, 16) for x, a in (p.split(":") for p in args.pairs.split(","))}
    run(pairs, Disc(DISC_A), Disc(DISC_X))


if __name__ == "__main__":
    main()

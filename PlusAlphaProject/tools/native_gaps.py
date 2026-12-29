#!/usr/bin/env python3
"""Procura, sem abrir o jogo, codigo dos overlays de lutador que cairia no interpretador (somente leitura).

O runtime so roda nativo quando o endereco para onde o jogo salta e uma ENTRADA compilada com os bytes certos. Um desvio para o meio de
outra rotina compilada nao e entrada: o codigo existe, mas aquele salto cai no interpretador. Para cada overlay de lutador do disco e cada
imagem dos mods (`<build>/aot-generated`), esta ferramenta confere todo `jal`, `j` e desvio do codigo compilado:

  sem entrada  o alvo esta compilado, mas so no meio de outra rotina. E uma falha: declare o endereco em EXTRA_ENTRIES
               (xc_variant_images.py), ou troque o desvio na receita, e rode aot/gen_profile.py e a build de novo;
  sem codigo   o alvo nao esta compilado. So e aceito nas rotinas de DEAD, que os golpes novos substituem e ninguem mais chama.

Nao ve saltos por registrador (tabelas de rotinas); para esses vale a medida no jogo (`dirty_ram_stats`).

  python tools/native_gaps.py [--build-dir build-auto-...]      sai com 1 se houver falha
"""
import argparse
import json
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR)]
import coverage_metric as CM  # noqa: E402

BASES = (0x80043000, 0x8008CA00)
SIDE_DELTA = BASES[1] - BASES[0]
# rotinas antigas (lado 1) que ainda estao na imagem e chamam codigo ja coberto pelo novo: nenhum golpe as alcanca
DEAD = {"HAYATE": ((0x8004A6EC, 0x8004AD00),),       # magias da Hokuto
        "KAIRI": ((0x80047A88, 0x80048190),)}        # efeitos dos golpes do Kairi do alpha


def targets(data, base, covered):
    """[(endereco, alvo, instrucao)] dos saltos diretos do codigo compilado para dentro da propria imagem."""
    words, out = struct.unpack_from(f"<{len(data) // 4}I", data), []
    for a in sorted(covered):
        if not base <= a < base + 4 * len(words):
            continue
        w = words[(a - base) // 4]
        op, im = w >> 26, w & 0xFFFF
        if op in (2, 3):
            t, kind = (a & 0xF0000000) | (w & 0x3FFFFFF) << 2, ("j", "jal")[op - 2]
        elif op in (1, 4, 5, 6, 7):
            t, kind = a + 4 + 4 * (im - 0x10000 if im & 0x8000 else im), "desvio"
        else:
            continue
        if base <= t < base + 4 * len(words):
            out.append((a, t, kind))
    return out


def gaps(functions, data, base):
    """{"sem entrada": [(endereco, alvo, instrucao)], "sem codigo": [...]}; functions = {entrada: palavras da rotina}."""
    covered = set().union(*functions.values()) if functions else set()
    owners, out = {}, {"sem entrada": [], "sem codigo": []}
    for entry, words in functions.items():
        for a in words:
            owners.setdefault(a, []).append(entry)
    for a, t, kind in targets(data, base, covered):
        if t in functions or (kind != "jal" and all(t in functions[e] for e in owners[a])):
            continue
        out["sem entrada" if t in covered else "sem codigo"].append((a, t, kind))
    return out


def functions_of(variants, data, base):
    """{entrada: palavras} das rotinas compiladas cujos bytes sao os da imagem."""
    out = {}
    for v in CM.match_variants(variants, data, base & 0x1FFFFFFF)[0]:
        out.setdefault(v["entry"] | 0x80000000, set()).update(
            a | 0x80000000 for lo, n in v["ranges"] for a in range(lo, lo + n, 4))
    return out


def is_dead(name, side, address):
    return any(lo <= address - SIDE_DELTA * side < hi for lo, hi in DEAD.get(name, ()))


def images(build):
    """(nome, lado, bytes) dos overlays de lutador do disco e das imagens dos mods."""
    import bloco_b_collector as BC
    iso = BC.build_iso()
    for i in range(0x1A):
        for side, pattern in enumerate(("OVL/PL{:02X}_1.OVL", "OVL2/PL{:02X}_2.OVL")):
            yield pattern.format(i), side, iso.read_file(pattern.format(i))
    for f in sorted((build / "aot-generated").glob("*.json")):
        name, side = f.stem.rsplit("_", 1)
        yield name, int(side) - 1, (build / "aot-generated" / json.loads(f.read_text(encoding="utf-8"))["file"]).read_bytes()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build-dir", type=Path, default=TOOLS_DIR.parent / "build-auto-blanka")
    build = ap.parse_args(argv).build_dir
    variants = CM.parse_overlays_static((build / "static-overlays" / "overlays_static.c").read_text(encoding="utf-8", errors="replace"))
    failed = count = 0
    if not any((build / "aot-generated").glob("*.json")):
        print(f"FALHA: sem as imagens dos mods em {build / 'aot-generated'}")
        return 1
    for name, side, data in images(build):
        count += 1
        functions = functions_of(variants, data, BASES[side])
        if not functions:
            failed += 1
            print(f"FALHA {name} lado {side + 1}: nenhuma rotina compilada com estes bytes (build de outra versao?)")
        for kind, rows in gaps(functions, data, BASES[side]).items():
            for a, t, ins in rows:
                if kind == "sem codigo" and is_dead(name, side, a):
                    continue
                failed += 1
                print(f"FALHA {name} lado {side + 1}: {ins} em 0x{a:08X} -> 0x{t:08X}, {kind}")
    print(f"{count} imagens conferidas: " + (f"{failed} falha(s); esse codigo cairia no interpretador" if failed else "todo salto direto e nativo"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Comandos de golpe de cada personagem, lidos das tabelas do overlay PLxx do disco (somente leitura).

A rotina de decisao do overlay (palavra 1 do cabecalho) testa cada comando com `jal 0x8015830C`,
com o endereco da tabela em $a2. Cada tabela e uma lista de halfwords [tipo][n][passos...][botoes]:
  0 motion       direcoes + um botao da mascara          (4000 6000 2000 0980 = 2 3 6 + soco)
  1 motion3      direcoes + os tres botoes juntos
  2 sequencia    toques em ordem, botoes ou direcoes     (LP LP 6 LK HP)
  3, 10 carga    segura a 1a direcao por N quadros (palavra depois da mascara), depois as outras
  4 giro         volta completa no direcional
  5 repetir      aperta o botao varias vezes
  7 toque_duplo  direcao, neutro, direcao
  8 toque        direcao, neutro, outra direcao + botao
  9 segurar      segura os botoes e solta depois de um dos tempos da lista
So o significado dos tipos 0 e 2 foi conferido com a Command List do jogo; o dos outros e inferido do
formato. Tabela fora desses formatos sai como nao decodificada.

  python overlay_moves.py PL0C
"""
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))

BASE = 0x80043000
JAL_MOTION = 0x0C000000 | (0x8015830C >> 2 & 0x3FFFFFF)
BITS = {0x0800: "LP", 0x0100: "MP", 0x0080: "HP", 0x0400: "LK", 0x0200: "MK", 0x0040: "HK"}
BUTTONS = sum(BITS)
UP, FWD, DOWN, BACK = 0x1000, 0x2000, 0x4000, 0x8000
NUMPAD = {0: 5, UP: 8, DOWN: 2, FWD: 6, BACK: 4, DOWN | FWD: 3, DOWN | BACK: 1, UP | FWD: 9, UP | BACK: 7}


def mask_buttons(mask):
    return [n for b, n in BITS.items() if mask & b]


def _dirs(hs):
    return [NUMPAD[x] for x in hs] if hs and all(x in NUMPAD for x in hs) else None


def _mask(m):
    return mask_buttons(m) if m and not m & ~BUTTONS else None


def decode(h):
    """Halfwords da tabela -> {'tipo', 'passos', 'botoes'[, 'quadros']} ou None se nao reconhecer."""
    if len(h) < 3:
        return None
    kind, n = h[0], h[1]
    if kind == 5 and n == 0 and _mask(h[2]):
        return {"tipo": "repetir", "passos": [], "botoes": _mask(h[2])}
    if kind == 1 and n == 0 and _mask(h[2]):
        return {"tipo": "motion3", "passos": [], "botoes": _mask(h[2])}
    if not 1 <= n <= 12 or len(h) < 3 + n:
        return None
    body, after = h[2:2 + n], h[2 + n]
    if kind == 2:
        steps = []
        for s in h[2:2 + n + 1]:
            if s and s in NUMPAD:
                steps.append((NUMPAD[s], []))
            elif _mask(s):
                steps.append((5, _mask(s)))
            else:
                return None
        return {"tipo": "sequencia", "passos": steps, "botoes": []}
    if kind == 4 and n % 4 == 0 and _mask(after):       # n direcoes cardeais: 4 = uma volta, 8 = duas
        return {"tipo": "giro", "passos": [6, 3, 2, 1, 4, 7, 8, 9] * (n // 4), "botoes": _mask(after)}
    if kind == 9 and _mask(h[2]):
        return {"tipo": "segurar", "passos": [], "botoes": _mask(h[2]),
                "quadros": [x for x in h[3:3 + n] if 0 < x < 0x1000]}
    if kind == 7 and n == 2 and _dirs(h[2:5]):
        return {"tipo": "toque_duplo", "passos": _dirs(h[2:5]), "botoes": []}
    dirs, mask = _dirs(body), _mask(after)
    if not dirs or not mask:
        return None
    if kind in (0, 1):
        return {"tipo": "motion3" if kind else "motion", "passos": dirs, "botoes": mask}
    if kind in (3, 10) and len(h) > 3 + n:
        return {"tipo": "carga", "passos": dirs, "botoes": mask, "quadros": [h[3 + n]]}
    if kind == 8:
        return {"tipo": "toque", "passos": dirs, "botoes": mask}
    return None


def motion_tables(data, base=BASE):
    """Enderecos das tabelas passadas em $a2 a 0x8015830C, na ordem do codigo."""
    n = len(data) // 4
    w = struct.unpack(f"<{n}I", data[:4 * n])
    s16 = lambda x: x - 0x10000 if x & 0x8000 else x  # noqa: E731
    out = []
    for i, ins in enumerate(w):
        if ins != JAL_MOTION:
            continue
        low = None
        for j in range(i + 1, max(i - 12, 0), -1):      # inclui o delay slot
            op, rs, rt = w[j] >> 26, w[j] >> 21 & 31, w[j] >> 16 & 31
            if low is None and op == 9 and rt == 6 and rs == 6:
                low = s16(w[j] & 0xFFFF)
            elif low is not None and op == 15 and rt == 6:
                a = ((w[j] & 0xFFFF) << 16) + low
                if base <= a < base + len(data) - 8 and a not in out:
                    out.append(a)
                break
    return out


def moves(data, base=BASE):
    """[{tabela, bruto, comando}] do personagem; comando None = formato nao decodificado."""
    out = []
    for a in motion_tables(data, base):
        o = a - base
        k = min(16, (len(data) - o) // 2)
        h = list(struct.unpack_from(f"<{k}H", data, o))
        out.append({"tabela": a, "bruto": h[:8], "comando": decode(h)})
    return out


def describe(cmd):
    if cmd is None:
        return "nao decodificado"
    b, k = "/".join(cmd["botoes"]), cmd["tipo"]
    d = " ".join(str(x) for x in cmd["passos"]) if k != "sequencia" else ""
    return {"motion": f"{d} + {b}", "motion3": f"{d} + {b.replace('/', '+')}".removeprefix(" + "), "toque": f"{d} + {b}",
            "sequencia": " ".join("+".join(x) if x else str(y) for y, x in cmd["passos"]) if k == "sequencia" else "",
            "carga": f"{d} + {b}, segurando a primeira {cmd.get('quadros', [0])[0]} quadros",
            "giro": f"{45 * len(cmd['passos'])} + {b}", "repetir": f"{b} repetido", "toque_duplo": d,
            "segurar": f"segurar {b} e soltar depois de {cmd.get('quadros')} quadros"}[k]


def main(argv=None):
    import bloco_b_collector as BC
    iso = BC.build_iso()
    for ch in (argv if argv is not None else sys.argv[1:]):
        print(ch)
        for m in moves(iso.read_file(f"OVL/{ch}_1.OVL")):
            print(f"  0x{m['tabela']:08X} {describe(m['comando']):36s} {' '.join(f'{x:04X}' for x in m['bruto'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

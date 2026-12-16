"""Lista de golpes do EX2 Plus e o plano de acoes que o gravador (record_moves2.py) executa.

Os nomes e o desenho do comando vem do `OVL3/ARCADE.OVL` do disco do EX2 (carga em 0x80100000): a tabela de
ponteiros por lutador fica em 0x1F28 (um por id de lutador, 0x00..0x1E) e cada lista tem entradas de 20 bytes:
tipo (0 golpe unico, 1 especial, 2 super, 3 super de nivel 3), 15 codigos de icone terminados em 0xFF e o ponteiro
do nome. Os icones sao os mesmos do alpha (model_view/moves.py), mais alguns do EX2.

O plano reaproveita do alpha (moves.py) os movimentos, golpes normais, arremessos e defesa; a parte do lutador
sai da lista de golpes acima.
"""
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path[:0] = [str(TOOLS / "model_view"), str(TOOLS)]

import moves as MV  # noqa: E402  (model_view/moves.py, o plano do alpha)

OVL_FILE = "OVL3/ARCADE.OVL"
OVL_BASE = 0x80100000
TABLE = 0x1F28
LISTS = 31                                   # ids 0x00..0x1E
KINDS = {0: "unico", 1: "especial", 2: "super", 3: "super3"}
GROUPS = {"unico": "Golpes únicos", "especial": "Especiais", "super": "Supers", "super3": "Supers"}

# icones do comando -> movimento (teclado numerico, olhando para a direita). Os do alpha mais os do EX2.
GLYPH_MOTION = dict(MV.GLYPH_MOTION)
GLYPH_MOTION.update({0x1A: "1", 0x1B: "3", 0x1C: "9"})          # diagonais de carga (Guile: 1 segurado, 9)
GLYPH_PLUS, GLYPH_HOLD, GLYPH_AIR, GLYPH_AGAIN, GLYPH_OR = 0x05, 0x27, 0x13, 0x1E, 0x12
GLYPH_OPEN, GLYPH_CLOSE_PAREN = 0x10, 0x11
GLYPH_NEAR = (0x20, 0x21)                    # "perto" e "encostado" dentro dos parenteses do comando
GLYPH_REPEAT = MV.GLYPH_REPEAT
GLYPH_BUTTON = MV.GLYPH_BUTTON


def decode_movelists(data, base=OVL_BASE, table=TABLE, count=LISTS):
    """{id do lutador: [{nome, tipo, icones, continuacao}]} a partir do OVL3/ARCADE.OVL inteiro."""
    end = base + len(data)

    def text(addr):
        off = addr - base
        return data[off:data.index(b"\0", off)].decode("latin1")

    ptrs = [struct.unpack_from("<I", data, table + 4 * i)[0] - base for i in range(count)]
    starts = sorted(set(ptrs))
    out = {}
    for i, p in enumerate(ptrs):
        nxt = min([q for q in starts if q > p] or [p + 20 * 64])
        moves, o = [], p
        while o + 20 <= min(nxt, len(data)):
            kind = data[o]
            ptr = struct.unpack_from("<I", data, o + 16)[0]
            if kind > 3 or not base < ptr < end:
                break
            glyphs = list(data[o + 1:o + 16])
            glyphs = glyphs[:glyphs.index(0xFF)] if 0xFF in glyphs else glyphs
            raw = text(ptr)
            follow = raw.startswith("@")                     # golpe que so sai depois de outro ("@Shin")
            name = " ".join(re.split(r"\s*\(after", raw.lstrip("@").split("\n")[0])[0].split())
            moves.append({"nome": name, "tipo": KINDS[kind], "icones": glyphs, "continuacao": follow})
            o += 20
        out[i] = moves
    return out


def strip_groups(glyphs):
    """Tira os parenteses do comando (0x10 ... 0x11) e diz se pediam o adversario perto."""
    out, near, depth = [], False, False
    for g in glyphs:
        if g == GLYPH_OPEN:
            depth = True
        elif g == GLYPH_CLOSE_PAREN:
            depth = False
        elif depth:
            near = near or g in GLYPH_NEAR
        else:
            out.append(g)
    return out, near


STRENGTH_PREFIX = {0x02: "L", 0x03: "M", 0x04: "H"}      # "+ M" e "+ H" antes de soco ou chute


def _signature(seq):
    """(no ar, movimento, botao) de uma sequencia de icones sem parenteses; None se nao for movimento + botao.

    Sem botao (botao == "") sao as corridas e recuos de toque duplo (66, 44)."""
    air = bool(seq) and seq[0] == GLYPH_AIR
    seq = seq[1:] if air else seq
    if len(seq) == 3 and (seq[0], seq[2]) == GLYPH_REPEAT and seq[1] in GLYPH_BUTTON:
        return air, "rep", GLYPH_BUTTON[seq[1]]
    motion = ""
    for i, g in enumerate(seq):
        if g == GLYPH_HOLD:
            motion += "~"
        elif g == GLYPH_AGAIN:                              # "de novo": repete o movimento escrito ate aqui
            motion += motion
        elif g in GLYPH_MOTION:
            motion += GLYPH_MOTION[g]
        elif g == GLYPH_PLUS and i + 1 < len(seq):
            nxt = seq[i + 1]
            if nxt in STRENGTH_PREFIX and i + 2 < len(seq) and seq[i + 2] in GLYPH_BUTTON:
                return air, motion, STRENGTH_PREFIX[nxt] + GLYPH_BUTTON[seq[i + 2]]
            if seq[i + 1:i + 4] in ([0, 0, 0], [1, 1, 1]):  # os tres botoes juntos
                return air, motion, GLYPH_BUTTON[nxt] * 3
            return (air, motion, GLYPH_BUTTON[nxt]) if nxt in GLYPH_BUTTON else None
        elif g in GLYPH_BUTTON and not motion and seq[i:i + 3] in ([0, 0, 0], [1, 1, 1]):
            return air, "", GLYPH_BUTTON[g] * 3
        else:
            return None
    if len(motion) == 2 and motion[0] == motion[1]:         # toque duplo: 66 e 44
        return air, motion, ""
    return None


def command_of(glyphs):
    """Comando de uma entrada da lista: {ar, movimento, botao, perto} ou None quando nao e executavel.

    Entradas com alternativa ("6 ou 4 + chute", icone 0x12) tentam primeiro o trecho que fecha com botao."""
    seq, near = strip_groups(glyphs)
    sig = _signature(seq)
    if sig is None and GLYPH_OR in seq:
        parts, cur = [], []
        for g in seq:
            if g == GLYPH_OR:
                parts.append(cur)
                cur = []
            else:
                cur.append(g)
        parts.append(cur)
        for part in reversed(parts):
            sig = _signature(part)
            if sig:
                break
    if sig is None:
        return None
    air, motion, button = sig
    return {"ar": air, "movimento": motion, "botao": button, "perto": near}


def button_text(button):
    """Botao da lista em texto: P -> soco, MK -> chute médio, PPP -> 3 socos."""
    kind = {"P": "soco", "K": "chute"}
    if button in ("PPP", "KKK"):
        return f"3 {kind[button[0]]}s"
    if len(button) == 2:
        return f"{kind[button[1]]} {MV.STRENGTH[button[0]]}"
    return kind.get(button, button)


def friendly(cmd):
    """Comando em texto, como na Command List: 236 + soco."""
    pt = button_text(cmd["botao"]) if cmd["botao"] else ""
    if cmd["movimento"] == "rep":
        text = f"{pt} repetido"
    elif "~" in cmd["movimento"]:
        first, rest = cmd["movimento"].split("~", 1)
        text = f"segure {first}, {rest} + {pt}"
    elif cmd["movimento"] and pt:
        text = f"{cmd['movimento']} + {pt}"
    else:
        text = cmd["movimento"] or pt
    return ("no ar, " if cmd["ar"] else "") + ("perto, " if cmd["perto"] else "") + text


# ------------------------------------------------------------------ plano de acoes

AIR = [(9, [], 4), (5, [], 8)]
STRENGTHS = {"P": ("LP", "MP", "HP"), "K": ("LK", "MK", "HK")}


def command_steps(cmd, group):
    """[(passos, espera ate o golpe acabar, botao)] de um comando, uma entrada por forca quando o botao e livre."""
    motion, button = cmd["movimento"], cmd["botao"]
    pre = (AIR if cmd["ar"] else []) + (MV.NEAR + [(6, [], 30)] if cmd["perto"] else [])
    if button == "":                                        # corrida ou recuo (toque duplo)
        d = int(motion[0])
        return [(pre + MV.motion_steps((d, 5, d), []), 60, None)]
    if motion == "rep":
        return [(pre + [(5, ["L" + button], 2), (5, [], 2)] * 12, 130, None)]
    if button in ("PPP", "KKK"):
        steps = _motion(motion, list(STRENGTHS[button[0]]))
        return [(pre + steps, 170 if group == "Supers" else 130, None)]
    if len(button) == 2:                                    # L, M ou H + soco/chute
        if "~" in motion or len(motion) > 1:
            return [(pre + _motion(motion, [button]), 130, None)]
        d = int(motion or 5)
        return [(pre + [(d, [], 3), (d, [button], 4), (5, [], 2)], 90, None)]
    # botao livre (qualquer soco ou chute): especiais saem nas tres forcas, o resto so na forte
    buttons = STRENGTHS[button] if group == "Especiais" else ("H" + button,)
    return [(pre + _motion(motion, [b]), 240 if len(motion) > 3 else 130, b) for b in buttons]


def _motion(motion, buttons):
    """Passos de um movimento (236, 4~6, 4~64~6, 360, 360360) terminado nos botoes `buttons`."""
    if "~" in motion:
        first, rest = motion.split("~", 1)
        f, ds = int(first), [int(c) for c in rest if c.isdigit()]
        if "~" in rest:                                     # "4~64~6": carrega, vai, volta e vai de novo
            return [(f, [], 62), (ds[0], [], 4), (f, [], 4), (ds[0], buttons, 4), (5, [], 2)]
        return ([(f, [], 62)] + [(d, [], 3) for d in ds[:-1]] + [(ds[-1], [], 1), (ds[-1], buttons, 4), (5, [], 2)])
    if motion.startswith("360"):
        turns = len(motion) // 3
        return [(6, [], 2)] + [(int(c), [], 2) for c in "63214789" * turns] + [(5, buttons, 4), (5, [], 2)]
    if motion == "":
        return [(5, buttons, 4), (5, [], 2)]
    ds = tuple(int(c) for c in motion)
    return MV.motion_steps(ds, buttons, 2 if len(ds) > 3 else 3)


def character_actions(moves):
    """Acoes de golpe de um lutador a partir da lista de golpes: (acoes, sem_comando [(nome, motivo)])."""
    acts, skipped = [], []
    for m in moves:
        if m["continuacao"]:
            skipped.append((m["nome"], "continuação: só sai depois de outro golpe"))
            continue
        cmd = command_of(m["icones"])
        if cmd is None:
            skipped.append((m["nome"], "comando não decodificado"))
            continue
        group = GROUPS[m["tipo"]]
        base = m["nome"]
        n3 = m["tipo"] == "super3"
        text = friendly(cmd) + (" (nível 3)" if n3 else "")
        for steps, wait, b in command_steps(cmd, group):
            label = base + (f" ({MV.STRENGTH[b[0]]})" if b and group == "Especiais" else "")
            near = cmd["perto"]
            acts.append(MV.action(f"cmd{len(acts)}", label, group, steps, wait, slot="barra", command=text,
                                  watch=("p1", "p2") if near and not cmd["ar"] else ("p1",)))
    return acts, skipped


def plan(moves):
    """Lista de acoes do lutador: a parte comum do alpha mais os golpes da lista. Devolve (acoes, sem_comando)."""
    acts, skipped = character_actions(moves)
    return MV.base_actions() + acts, skipped


if __name__ == "__main__":
    import json
    sys.path.insert(0, str(HERE))
    import alpha_map as AM
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    lists = decode_movelists(AM.Disc(AM.DISC_X).read(OVL_FILE))
    for cid in [int(x, 16) for x in sys.argv[1:]] or [0x0C, 0x16]:
        a, skipped = plan(lists[cid])
        print(f"{cid:02X}: {len(a)} ações; sem comando: {json.dumps(skipped, ensure_ascii=False)}")

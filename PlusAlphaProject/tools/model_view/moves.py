"""Golpes com nome de cada lutador e o plano de acoes que o gravador (record_moves.py) executa.

Os nomes vem da lista de golpes do proprio jogo (tabela 0x801B7CCC do executavel, a mesma da Command
List). Cada entrada tem 16 bytes: tipo (0 especial, 1 super, 2 golpe unico), o desenho do comando em
codigos de icone, e o ponteiro do nome. Os comandos que o codigo do lutador testa vem de
overlay_moves.py; os dois se juntam pela assinatura (movimento + soco ou chute).
"""
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import formats as F  # noqa: E402
import overlay_moves as OM  # noqa: E402

MOVELISTS = 0x801B7CCC
KINDS = {0: "especial", 1: "super", 2: "unico"}
# icone do comando -> movimento (numeros do teclado numerico, olhando para a direita)
GLYPH_MOTION = {0x06: "214", 0x07: "236", 0x08: "421", 0x09: "623", 0x0B: "23", 0x14: "63214", 0x15: "41236",
                0x16: "360", 0x0C: "4", 0x0D: "6", 0x0E: "8", 0x0F: "2"}
GLYPH_PLUS, GLYPH_HOLD, GLYPH_AIR = 0x05, 0x27, 0x13
GLYPH_REPEAT = (0x26, 0x2A)     # "aperte varias vezes" em volta do botao
GLYPH_BUTTON = {0x00: "P", 0x01: "K"}
GLYPH_NEAR = (0x10, 0x21, 0x11)     # sufixo dos golpes feitos encostado no adversario
GLYPH_CLOSE = (0x10, 0x20, 0x11)    # idem nos arremessos de comando (Spinning Pile Driver, Vaulting Kick)
STRENGTH = {"L": "fraco", "M": "médio", "H": "forte"}
BUTTON_PT = {"P": "soco", "K": "chute"}
SIX = ("LP", "MP", "HP", "LK", "MK", "HK")


def movelist(exe, char_id):
    """[{nome, tipo, icones}] na ordem da Command List."""
    p = F.exe_at(exe, MOVELISTS + 4 * char_id, "I")[0]
    out = []
    while True:
        a, b, _c, name = F.exe_at(exe, p, "4sIII")
        off = name - F.EXE_LOAD + F.EXE_HEADER
        text = exe[off:exe.index(b"\0", off)].decode("latin1")
        if not text:
            return out
        glyphs = list(a[1:]) + list(struct.pack("<I", b))
        if 0xFF in glyphs:
            glyphs = glyphs[:glyphs.index(0xFF)]
        out.append({"nome": text, "tipo": KINDS.get(a[0], "?"), "icones": glyphs})
        p += 16


def glyph_signature(glyphs):
    """(no ar, movimento, botao) do comando desenhado; None se nao for movimento + botao."""
    air = bool(glyphs) and glyphs[0] == GLYPH_AIR
    seq = glyphs[1:] if air else glyphs
    if len(seq) == 3 and (seq[0], seq[2]) == GLYPH_REPEAT and seq[1] in GLYPH_BUTTON:
        return air, "rep", GLYPH_BUTTON[seq[1]]
    motion = ""
    for i, g in enumerate(seq):
        if g == GLYPH_HOLD:
            motion += "~"
        elif g in GLYPH_MOTION:
            motion += GLYPH_MOTION[g]
        elif g == GLYPH_PLUS and i + 1 < len(seq):
            nxt = seq[i + 1]
            if nxt == 0x03 and i + 2 < len(seq):        # "+ M" seguido de soco ou chute
                return air, motion, "M" + GLYPH_BUTTON.get(seq[i + 2], "?")
            if seq[i + 1:i + 4] in ([0, 0, 0], [1, 1, 1]):   # os tres botoes juntos
                return air, motion, GLYPH_BUTTON[nxt] * 3
            return (air, motion, GLYPH_BUTTON[nxt]) if nxt in GLYPH_BUTTON else None
        elif g in GLYPH_BUTTON and not motion and seq[i:i + 3] in ([0, 0, 0], [1, 1, 1]):
            return air, "", GLYPH_BUTTON[g] * 3
        else:
            return None
    return None


def command_signature(cmd):
    """Assinatura de um comando do overlay_moves no mesmo formato de glyph_signature."""
    kind, steps, buttons = cmd["tipo"], cmd["passos"], cmd["botoes"]
    button = "P" if buttons and buttons[0].endswith("P") else "K" if buttons else None
    if kind == "motion":
        motion = "".join(map(str, steps))
        motion = {"2369": "236", "2147": "214"}.get(motion, motion)
        return False, motion, button
    if kind == "carga":
        return False, f"{steps[0]}~{''.join(map(str, steps[1:]))}", button
    if kind == "giro":
        return False, "360" * (len(steps) // 8 or 1), button
    if kind == "motion3":
        return False, "".join(map(str, steps)), button * 3
    if kind == "repetir":
        return False, "rep", button
    return None


def friendly(cmd):
    """Comando em texto, como na Command List: 236 + soco."""
    kind, steps, buttons = cmd["tipo"], cmd["passos"], cmd["botoes"]
    kinds = {b[1] for b in buttons}
    btn = ("soco" if kinds == {"P"} else "chute" if kinds == {"K"} else "/".join(buttons))
    if kind == "sequencia":
        return " ".join("".join(b) if b else str(d) for d, b in steps)
    if kind == "motion3":
        return f"{''.join(map(str, steps))} + 3 {'socos' if kinds == {'P'} else 'chutes'}".lstrip(" +")
    if kind == "carga":
        return f"segure {steps[0]}, {''.join(map(str, steps[1:]))} + {btn}"
    if kind == "giro":
        return f"giro + {btn}"
    if kind == "segurar":
        return f"segure {'+'.join(cmd['botoes'])} e solte"
    if kind == "repetir":
        return f"{btn} repetido"
    return f"{''.join(map(str, steps))} + {btn}"


# ------------------------------------------------------------------ plano de acoes

def motion_steps(ds, buttons, hold=3, press=4):
    return [(d, [], hold) for d in ds[:-1]] + [(ds[-1], [], 1), (ds[-1], buttons, press), (5, [], 2)]


NEAR = [(6, [], 46)]                                    # anda ate encostar no adversario


def action(key, name, group, steps, wait, slot="luta", watch=("p1",), p2=None, command=None):
    return {"chave": key, "nome": name, "grupo": group, "passos": steps, "espera": wait, "estado": slot,
            "olhar": list(watch), "p2": p2 or [], "comando": command}


def base_actions():
    """Acoes comuns a todos os lutadores: movimentos, golpes normais, arremessos, defesa e dano."""
    out = []
    a = out.append
    # movimentos
    a(action("parado", "Parado", "Movimentos", [(5, [], 4)], 120))
    a(action("andar_frente", "Andar para a frente", "Movimentos", [(6, [], 90)], 20))
    a(action("andar_tras", "Andar para trás", "Movimentos", [(4, [], 90)], 20))
    a(action("agachar", "Agachar e levantar", "Movimentos", [(2, [], 60), (5, [], 2)], 40))
    for d, nome in ((8, "Pulo vertical"), (9, "Pulo para a frente"), (7, "Pulo para trás")):
        a(action(f"pulo{d}", nome, "Movimentos", [(d, [], 4), (5, [], 2)], 80))
    a(action("dash_frente", "Corrida para a frente (6 6)", "Movimentos", motion_steps((6, 5, 6), []), 45))
    a(action("dash_tras", "Recuo (4 4)", "Movimentos", motion_steps((4, 5, 4), []), 45))
    # golpes normais
    for b in SIX:
        f, k = STRENGTH[b[0]], BUTTON_PT[b[1]]
        a(action(f"longe_{b}", f"{k.capitalize()} {f} em pé (longe)", "Golpes normais", [(5, [], 2), (5, [b], 4), (5, [], 2)], 50))
        a(action(f"perto_{b}", f"{k.capitalize()} {f} em pé (perto)", "Golpes normais",
                 NEAR + [(5, [], 2), (5, [b], 4), (5, [], 2)], 50, watch=("p1", "p2")))
        a(action(f"agachado_{b}", f"{k.capitalize()} {f} agachado", "Golpes normais", [(2, [], 3), (2, [b], 4), (5, [], 2)], 50))
        a(action(f"ar8_{b}", f"{k.capitalize()} {f} no pulo vertical", "Golpes normais",
                 [(8, [], 4), (5, [], 12), (5, [b], 4), (5, [], 2)], 70))
        a(action(f"ar9_{b}", f"{k.capitalize()} {f} no pulo para a frente", "Golpes normais",
                 [(9, [], 4), (5, [], 12), (5, [b], 4), (5, [], 2)], 70))
    # arremessos e reacoes do adversario
    for d in (6, 4):
        for b in ("MP", "HP", "MK", "HK"):
            lado = "para a frente" if d == 6 else "para trás"
            a(action(f"arremesso{d}_{b}", f"Arremesso {lado} ({b})", "Arremessos",
                     NEAR + [(6, [], 30), (d, [], 2), (d, [b], 4), (5, [], 2)], 320, watch=("p1", "p2")))
    a(action("defesa_pe", "Defesa em pé", "Defesa e dano", NEAR + [(5, ["MK"], 4), (5, [], 2)], 60,
             watch=("p2",), p2=[(4, [], 140)]))
    a(action("defesa_agachado", "Defesa agachado", "Defesa e dano", NEAR + [(2, ["MK"], 4), (5, [], 2)], 60,
             watch=("p2",), p2=[(1, [], 140)]))
    a(action("dano_agachado", "Dano agachado", "Defesa e dano", NEAR + [(2, ["HP"], 4), (5, [], 2)], 60,
             watch=("p2",), p2=[(2, [], 140)]))
    a(action("derrubado", "Derrubado e levantar", "Defesa e dano", NEAR + [(2, ["HK"], 4), (5, [], 2)], 170,
             watch=("p1", "p2")))
    return out


def plan(exe, ovl, char_id):
    """Lista de acoes do lutador. Cada acao parte de um estado salvo da luta ('luta' ou 'barra')."""
    out = base_actions()
    a = out.append
    # golpes do lutador: os comandos que o codigo testa, com o nome da Command List quando ha
    names = movelist(exe, char_id)
    by_sig = {}
    for m in names:
        sig = glyph_signature(m["icones"])
        if sig and sig not in by_sig:
            by_sig[sig] = m
    used = set()
    seen = set()
    for mv in OM.moves(ovl):
        cmd = mv["comando"]
        if not cmd:
            continue
        sig = command_signature(cmd)
        key = (cmd["tipo"], str(cmd["passos"]), tuple(cmd["botoes"]))
        if key in seen:
            continue
        seen.add(key)
        named = by_sig.get(sig) or by_sig.get((True,) + tuple(sig[1:]) if sig else None)
        if cmd["tipo"] == "toque_duplo" and not cmd["botoes"]:
            continue                                    # corrida e recuo: ja estao nos movimentos
        if named:
            used.add(named["nome"])
        super_ = (named and named["tipo"] == "super") or len(cmd["passos"]) > 4 or cmd["tipo"] == "sequencia"
        group = "Supers" if super_ else "Especiais"
        base = named["nome"] if named else f"Golpe {friendly(cmd)}"
        variants = ([[b] for b in cmd["botoes"]] if cmd["tipo"] in ("motion", "carga", "giro", "toque", "repetir")
                    else [None])
        if cmd["tipo"] == "segurar":
            cmd = dict(cmd, hold=cmd["quadros"][0] + 10)
        air = bool(named) and glyph_signature(named["icones"])[0]
        near = bool(named) and not air and _near(named["icones"])
        for btn in variants:
            label = base + (f" ({STRENGTH[btn[0][0]]})" if btn and len(variants) > 1 else "")
            steps, wait = _command_steps(cmd, btn)
            if air:
                steps = [(9, [], 4), (5, [], 8)] + steps
            if near:                                    # so sai encostado no adversario
                steps = NEAR + [(6, [], 30)] + steps
            a(action(f"cmd{len(out)}", label, group, steps, wait, slot="barra", command=friendly(cmd),
                     watch=("p1", "p2") if near else ("p1",)))
            if named and not air and (True, *sig[1:]) in by_sig:       # a mesma entrada, no ar
                twin = by_sig[(True, *sig[1:])]
                used.add(twin["nome"])
                a(action(f"cmd{len(out)}", twin["nome"] + label[len(base):], group, [(9, [], 4), (5, [], 8)] + steps,
                         wait, slot="barra", command="no ar, " + friendly(cmd)))
    # golpes unicos (comando + botao, sem movimento) e os da lista que ficaram sem comando
    for m in names:
        if m["nome"] in used:
            continue
        sig = glyph_signature(m["icones"])
        group = {"super": "Supers", "especial": "Especiais"}.get(m["tipo"], "Golpes únicos")
        if not sig:
            continue
        air, motion, button = sig
        pre = ([(9, [], 4), (5, [], 10)] if air else []) + (NEAR + [(6, [], 30)] if _near(m["icones"]) else [])
        if len(motion) <= 1 and button in ("MP", "MK", "P", "K"):
            btn = button if button.startswith("M") else "M" + button
            d = int(motion or 5)
            steps = [(d, [], 3), (d, [btn], 4), (5, [], 2)]
        elif "~" not in motion and motion.isdigit():
            buttons = [button[0] * 1] if len(button) == 1 else ["L" + button[0], "M" + button[0], "H" + button[0]]
            btn = ["H" + button] if len(button) == 1 else buttons
            if "360" in motion:                         # uma volta no direcional e o botao solto, como em "giro"
                steps = [(int(c), [], 2) for c in "6" + motion.replace("360", "63214789")] + [(5, btn, 4), (5, [], 2)]
            else:
                steps = motion_steps(tuple(int(c) for c in motion), btn, 2 if len(motion) > 3 else 3)
        else:
            continue
        a(action(f"uni{len(out)}", m["nome"], group, pre + steps, 170 if group == "Supers" else 90,
                 slot="barra", watch=("p1", "p2") if pre and not air else ("p1",)))
    return out


# Golpes dos lutadores do EX2 que o alpha tem (docs/IMPORTAR_LUTADOR_EX2.md, HAYATE.md, BLANKA.md), pela chave do Model
# View: nome na Command List do EX2 -> icones do comando no alpha (None = o mesmo da lista). O Tiger Cyclone e
# 236236 + chute no alpha (214214 + soco no EX2); o Ground Tiger Cannon foi retirado.
IMPORT_MOVES = {
    "0cs": {"Tiger Fake": None, "Tiger Shot": None, "Ground Tiger Shot": None, "Tiger Blow": None,
            "Tiger Crush": None, "Tiger Cannon": None, "Tiger Raid": None, "Tiger Cyclone": [7, 7, 5, 1],
            "Tiger Storm": None},
    "01h": {"Enrakushishou": None, "Kamaitachi": None, "Oborozuki": None, "Hisen-Zan": None, "Shiraha-Tenjin": None,
            "Resshin-Kamaitachi": None, "Raizan-Sho": None, "Tsumujikagero-Kyoku": None, "Orochi-Fujin": None},
    "08b": {"Rock Rush": None, "Amazon River Run": None, "Surprise Forward": None, "Surprise Back": None,
            "Rolling Attack": None, "Vertical Rolling Attack": None, "Back Step Rolling": None,
            "Ground Shave Rolling": None, "Beast Hurricane": None, "Jungle Beat": None, "Super Electricity": None},
    "00k": {"Ryobu": None, "Ryujin-Kyaku": None, "Forward Maku-Shihai": None, "Backward Maku-Shihai": None,
            "Shinki-Hatsudou": None, "Maryu-Rekkou": None, "Mouryo-Kasen": None, "Shinki-Hatsudou-Kai": None,
            "Sairou-Kyoushu": None, "Garyu-Messhu": None, "Kyouja-Renbu": None, "Shouki-Hatsudou": None},
}
# Botoes que arremessam, quando nao sao os quatro do alpha: no Blanka o MP com direcao e o Rock Rush.
IMPORT_THROWS = {"08b": ("HP", "HK")}


def import_moves(key, ex2_moves):
    """Lista de golpes do lutador no EX2 (ex2_moves.decode_movelists()[id]) so com o que o alpha tem."""
    by_name = {m["nome"]: m for m in ex2_moves}
    missing = [n for n in IMPORT_MOVES[key] if n not in by_name]
    if missing:
        raise ValueError(f"golpes de {key} ausentes da lista do EX2: {missing}")
    return [dict(by_name[n], icones=list(icons) if icons else by_name[n]["icones"])
            for n, icons in IMPORT_MOVES[key].items()]


def sagat_extras():
    """O Tiger Storm encostado: os chutes, a bola que sobe nas maos puxando o adversario e o arremesso dela."""
    return [action("sagat_storm", "Tiger Storm (acertando)", "Supers",
                   NEAR + motion_steps((2, 3, 6, 2, 3, 6), ["LP", "MP", "HP"], 2), 420, slot="barra", watch=("p1", "p2"),
                   command="236236 + 3 socos (nível 3)")]


def hayate_extras():
    """O que a lista nao diz: a sequencia do Oborozuki, os dois golpes que mudam quando pegam um ataque e o arremesso
    aereo, que pede o adversario no ar e perto."""
    both = ("p1", "p2")
    out = [action("hayate_oborozuki", "Oborozuki (com continuação)", "Especiais",
                  NEAR + motion_steps((2, 3, 6), ["HK"]) + [(6, [], 6), (6, ["HK"], 4)] * 8 + [(5, [], 2)], 90,
                  slot="barra", watch=both, command="236 + chute, 6 + chute")]
    hit = [(5, [], 58)] + [(5, ["MP"], 4), (5, [], 8)] * 5   # o adversario ataca logo depois do comando (46 de NEAR)
    out.append(action("hayate_tenjin", "Shiraha-Tenjin (pegando um golpe)", "Especiais",
                      NEAR + motion_steps((4, 2, 1), ["HP"]), 170, slot="barra", watch=both, p2=hit,
                      command="421 + soco"))
    out.append(action("hayate_orochi", "Orochi-Fujin (pegando um golpe)", "Supers",
                      NEAR + motion_steps((2, 1, 4, 2, 1, 4), ["LP", "MP", "HP"], 2), 420, slot="barra", watch=both, p2=hit,
                      command="214214 + 3 socos (nível 3)"))
    # o adversario pula uns 2 quadros depois: junto ou antes, ele e empurrado para fora do alcance e sai o soco comum
    out.append(action("hayate_kagura", "Kagura-Houzan", "Golpes únicos",
                      [(6, [], 40), (5, [], 8), (8, [], 5), (5, [], 17), (2, ["MP"], 4), (5, [], 2)], 170, slot="barra",
                      watch=both, p2=[(5, [], 50), (8, [], 6), (5, [], 2)], command="no ar, 2 + soco médio"))
    return out


def blanka_extras():
    """A Electricity (soco repetido), que a lista desenha com um icone proprio."""
    return [action("blanka_electricity", "Electricity", "Especiais", [(5, ["HP"], 3), (5, [], 3)] * 16, 90, slot="barra",
                   command="soco repetido")]


def kairi_extras():
    """O Mouryo-Kasen com as duas continuacoes, o Kyouja-Renbu encostado, que so abre a sequencia quando acerta, e o Ryujin-Kyaku mais
    tarde no pulo: no tempo da lista ele nao sai (cmd1, que a gravacao descarta)."""
    both = ("p1", "p2")
    return [action("kairi_mouryo", "Mouryo-Kasen (com continuação)", "Especiais",
                   NEAR + motion_steps((2, 1, 4), ["HK"]) + [(4, [], 5), (4, ["HK"], 4)] * 9 + [(5, [], 2)], 170, slot="barra",
                   watch=both, command="214 + chute, 4 + chute"),
            action("kairi_kyouja", "Kyouja-Renbu (acertando)", "Supers",
                   NEAR + [(5, ["LP"], 3), (5, [], 3), (5, ["LP"], 3), (5, [], 2), (6, [], 4), (6, ["LK"], 3), (5, ["HP"], 4)], 420,
                   slot="barra", watch=both, command="LP LP 6 LK HP (nível 3)"),
            action("kairi_ryujin", "Ryujin-Kyaku", "Golpes únicos", [(9, [], 5), (5, [], 20), (2, ["HK"], 4), (5, [], 2)], 110,
                   slot="barra", command="no ar, 2 + chute médio ou forte")]


IMPORT_EXTRAS = {"0cs": sagat_extras, "01h": hayate_extras, "08b": blanka_extras, "00k": kairi_extras}


def import_plan(key, ex2_moves):
    """Acoes de um lutador do EX2 no alpha: as comuns do alpha mais os golpes dele (nomes e comandos da Command List do
    EX2) e o Guard Break (P + K da mesma forca, sem entrada na lista). Nada do dono do slot."""
    sys.path.append(str(HERE.parent / "model_view2"))
    import ex2_moves as EM
    acts, _skipped = EM.plan(import_moves(key, ex2_moves))
    for a in acts:                                      # a espera do EX2 corta o Tiger Storm antes de a bola sair
        if a["grupo"] in ("Especiais", "Supers"):
            a["espera"] = max(a["espera"], 400 if a["grupo"] == "Supers" else 200)
    throws = IMPORT_THROWS.get(key)
    if throws:
        acts = [a for a in acts if a["grupo"] != "Arremessos" or a["chave"].rsplit("_", 1)[1] in throws]
    acts.append(action("guard_break", "Guard Break", "Golpes únicos", NEAR + [(6, [], 30), (5, ["MP", "MK"], 4), (5, [], 2)],
                       110, slot="barra", watch=("p1", "p2"), command="soco + chute (mesma força)"))
    return acts + IMPORT_EXTRAS.get(key, list)()


def _near(glyphs):
    return any(glyphs[i:i + 3] in (list(GLYPH_NEAR), list(GLYPH_CLOSE)) for i in range(len(glyphs)))


def _command_steps(cmd, btn):
    sys.path.insert(0, str(HERE.parent))
    import overlay_sweep as OS
    return OS.command_steps(cmd, btn)


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    import model_view as M
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    lib = M.Library()
    exe = lib.read("SLUS_005.48")
    for cid in [int(x, 16) for x in sys.argv[1:]] or range(26):
        acts = plan(exe, lib.read(f"OVL/PL{cid:02X}_1.OVL"), cid)
        print(f"{cid:02X} {M.NAMES[cid]}: {len(acts)} ações")
        names = {m["nome"] for m in movelist(exe, cid)}
        got = {x["nome"].rsplit(" (", 1)[0] for x in acts}
        print("   sem ação:", sorted(names - got))
        print("   sem nome:", sorted({x["nome"] for x in acts if x["nome"].startswith("Golpe ")}))

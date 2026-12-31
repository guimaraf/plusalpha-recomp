#!/usr/bin/env python3
"""Grava no jogo as animacoes de cada acao dos lutadores, para o Model View dar nome a elas.

Abre o jogo oculto no monitor 1, entra no Versus com o mesmo lutador dos dois lados e executa o plano
de moves.py: movimentos, golpes normais, arremessos, defesa e dano, especiais e supers, e o fim do
round e da luta (vitória e nocaute). A cada quadro le, do historico da porta de debug, a animacao, o quadro, a posicao e a
rotacao dos dois lutadores. Usa so entrada de controle e savestates da propria sessao; o memory card e
uma copia, como em overlay_sweep.py.

  python record_moves.py --build-dir <build> --chars 0C
  python record_moves.py --build-dir <build> --chars all      (os 26, a Evil Sakura e, com o
                                                                                  disco do EX2, os lutadores dele)
  python record_moves.py --build-dir <build> --chars "19E,0CS,01H,08B,00K"
                                                      (19E = Evil Sakura, 0CS = Sagat, 01H = Hayate, 08B = Blanka, 00K = Kairi X2;
                                                       entram pelo Select e o mod precisa estar ligado)

Saida: PlusAlphaProject/local/model_view/clips/PLxx.json, com a mesma chave (PL19E.json, PL0CS.json...; lidas pelo Model View); os clips
crus, sem descarte, ficam em relatorios/model_view/gravacao/<data>/PLxx_bruto.json. No PowerShell, a lista vai entre
aspas ("19E" vira notacao cientifica sem elas).
"""
import argparse
import json
import struct
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path[:0] = [str(HERE), str(TOOLS)]

import auto_session as AS  # noqa: E402
import formats as F  # noqa: E402
import bloco_b_collector as BC  # noqa: E402
import model_view as M  # noqa: E402
import moves as MV  # noqa: E402
import overlay_sweep as OS  # noqa: E402

FIGHTER = (0x801D4EA0, 0x801D4EA0 + 0x1528)    # estrutura do lutador, lado 1 e lado 2
BASE_LEN, ANIM_OFF, ANIM_LEN = 0x50, 0x1D0, 0x10
GAUGE_OFF, GAUGE_FULL = 0x1515, 0x96            # barra de super (150 = tres barras, o que um nivel 3 gasta)
OUT = M.DATA / "clips"
EVIDENCE = M.PROJECT.parent.parent / "relatorios" / "model_view" / "gravacao"


class Recorder:
    def __init__(self, sweep):
        self.sw = sweep

    def frame(self):
        return self.sw.s.frame()

    def watch_all(self):
        regions = [FIGHTER[0], FIGHTER[0] + ANIM_OFF, FIGHTER[1], FIGHTER[1] + ANIM_OFF]
        for i, a in enumerate(regions):
            self.sw.cmd("set_snapshot", slot=i, addr=f"0x{a:08X}")

    def _range(self, addr, length, f0, count):
        r = self.sw.cmd("read_frame_ram_range", addr=f"0x{addr:08X}", len=length, frame=f0, count=count)
        if not r.get("ok"):
            raise RuntimeError(f"read_frame_ram_range: {r}")
        data = bytes.fromhex(r["hex"])
        return [data[i * length:(i + 1) * length] for i in range(count)], set(r.get("missing", []))

    def read(self, side, f0, f1):
        """Quadros [f0, f1) do lado: listas por quadro."""
        count = max(1, f1 - f0)
        base, m1 = self._range(FIGHTER[side], BASE_LEN, f0, count)
        anim, m2 = self._range(FIGHTER[side] + ANIM_OFF, ANIM_LEN, f0, count)
        rows = {"anim": [], "fr": [], "tk": [], "x": [], "y": [], "z": [], "ry": []}
        for k in range(count):
            if k in m1 or k in m2:
                continue
            b, a = base[k], anim[k]
            rows["anim"].append(struct.unpack_from("<H", a, 6)[0])
            rows["fr"].append(struct.unpack_from("<h", a, 0xA)[0])
            rows["tk"].append(struct.unpack_from("<i", a, 0xC)[0])
            for key, off in (("x", 0x12), ("y", 0x16), ("z", 0x1A), ("ry", 0x4A)):
                rows[key].append(struct.unpack_from("<h", b, off)[0])
        return rows


def trim(rows, rest, keep_idle=False):
    """Tira o fim parado (postura de luta e a volta a ela); `keep_idle` mantem tudo (acao 'Parado')."""
    n = len(rows["anim"])
    if not keep_idle:
        end = n
        while end > 1 and rows["anim"][end - 1] in rest:
            end -= 1
        n = min(n, end + 12)
    return {k: v[:n] for k, v in rows.items()}


def trim_start(rows, rest):
    """Comeca alguns quadros antes da primeira animacao diferente da postura."""
    start = next((i for i, a in enumerate(rows["anim"]) if a not in rest), 0)
    start = max(0, start - 4)
    return {k: v[start:] for k, v in rows.items()}


def cut(rows, valid):
    """So o trecho com animacoes deste lutador (antes da luta a estrutura guarda restos de outra cena)."""
    idx = [i for i, a in enumerate(rows["anim"]) if a in valid]
    if not idx:
        return None
    first = idx[0]
    while first < len(rows["anim"]) and rows["anim"][first] not in valid:
        first += 1
    return {k: v[first:idx[-1] + 1] for k, v in rows.items()}


BASE_GROUPS = ("Movimentos", "Golpes normais", "Arremessos", "Defesa e dano")
# um arremesso tentado de longe solta o golpe de comando com o mesmo botao (o Smash Kick do Allen, 6 + MK):
# golpes com nome so se comparam com o que nao e arremesso
NAMED_BASE = ("Movimentos", "Golpes normais", "Defesa e dano")
SPECIAL_GROUPS = ("Especiais", "Supers", "Golpes únicos")


def drop_repeats(clips, rest):
    """Comandos sem nome cuja animacao ja apareceu num golpe normal ou movimento nao sao golpes de verdade
    (o codigo do lutador testa o comando mas ele nao faz nada); golpes com nome que so mostraram golpes
    normais nao sairam e tambem ficam de fora. Devolve (mantidos, descartados)."""
    def own(c):
        return {a for a in c["anim"] if a not in rest}
    base, plain = set(), set()
    for c in clips:
        if c["grupo"] in BASE_GROUPS:
            base |= own(c)
        if c["grupo"] in NAMED_BASE:
            plain |= own(c)
    named = set(base)
    for c in clips:
        if c["grupo"] in SPECIAL_GROUPS and not c["nome"].startswith("Golpe "):
            named |= own(c)
    keep, gone = [], []
    for c in clips:
        anon = c["nome"].startswith("Golpe ")
        if c["grupo"] in SPECIAL_GROUPS and c["lado"] == 0 and own(c) <= (named if anon else plain):
            gone.append(c["nome"])
        else:
            keep.append(c)
    return keep, gone


def side_label(action, side):
    if side == 0:
        return action["nome"]
    return f"Recebendo: {action['nome']}" if action["grupo"] in ("Golpes normais", "Arremessos", "Especiais",
                                                                  "Supers", "Golpes únicos") else action["nome"]


def evil_actions(exe):
    """Golpes que o mod da Evil Sakura acrescenta, com os nomes das listas do Evil Ryu e do Akuma: teletransporte,
    Hadouken no ar e Shakunetsu Hadouken."""
    def named(char_id, sig):
        return next(m["nome"] for m in MV.movelist(exe, char_id) if MV.glyph_signature(m["icones"]) == sig)
    out = []
    for ds, word in (((6, 2, 3), "frente"), ((4, 2, 1), "tras")):
        for b in (["LP", "MP", "HP"], ["LK", "MK", "HK"]):
            name = named(0x12, (False, "".join(map(str, ds)), "PPP"))
            out.append(MV.action(f"evil_tele{word}{b[0]}", f"{name} ({'socos' if b[0] == 'LP' else 'chutes'})", "Golpes únicos",
                                 MV.motion_steps(ds, b), 120, slot="barra", command=f"{''.join(map(str, ds))} + 3 {'socos' if b[0] == 'LP' else 'chutes'}"))
    air = named(0x10, (True, "236", "P"))
    for b in ("LP", "MP", "HP"):
        out.append(MV.action(f"evil_ar{b}", f"{air} ({MV.STRENGTH[b[0]]})", "Especiais",
                             [(9, [], 4), (5, [], 8)] + MV.motion_steps((2, 3, 6), [b], 2), 110, slot="barra",
                             command="no ar, 236 + soco"))
    return out + shakunetsu_actions(exe) + evil_links(exe)


def shakunetsu_actions(exe):
    """Shakunetsu Hadouken da Evil Sakura (63214 + soco, no chao), com o nome da lista do Akuma."""
    name = next(m["nome"] for m in MV.movelist(exe, 0x10) if MV.glyph_signature(m["icones"]) == (False, "63214", "P"))
    return [MV.action(f"evil_shk{b}", f"{name} ({MV.STRENGTH[b[0]]})", "Especiais",
                      MV.motion_steps((6, 3, 2, 1, 4), [b], 2), 150, slot="barra", command="63214 + soco")
            for b in ("LP", "MP", "HP")]


def evil_links(exe):
    """Combos do mod (docs/LINKS.md): LP e LK em pe ate o Shououken, e dele para o Haru-Ichiban com 214 + chute."""
    def named(sig):
        return next(m["nome"] for m in MV.movelist(exe, 0x19) if MV.glyph_signature(m["icones"]) == sig)
    sho, haru = named((False, "623", "P")), named((False, "214214", "K"))
    link = MV.NEAR + [(5, [], 6), (5, ["LP"], 3), (5, [], 12), (5, ["LK"], 3)] + MV.motion_steps((6, 2, 3), ["HP"])
    return [MV.action("evil_link", f"LP, LK, {sho}", "Especiais", link, 150, slot="barra", watch=("p1", "p2"),
                      command="LP, LK, 623 + soco"),
            MV.action("evil_link_haru", f"LP, LK, {sho}, {haru}", "Supers", link + MV.motion_steps((2, 1, 4), ["HK"]), 330,
                      slot="barra", watch=("p1", "p2"), command="LP, LK, 623 + soco, 214 + chute")]


def import_actions(lib, key):
    """Plano de um lutador do EX2: comuns do alpha + golpes dele (nomes e comandos da Command List do disco do EX2)."""
    M.ex2_to_alpha()                          # poe tools/model_view2 no caminho de importacao
    import ex2_moves as EM
    return MV.import_plan(key, EM.decode_movelists(lib.read_ex2(EM.OVL_FILE))[M.IMPORTS[key]["ex2"]])


# Variantes entradas pelo Select (extra_characters.c, es_picking/confirm): Select segurado na celula do lutador e
# qualquer botao; o plugin conta a escolha em "<variante>.selected". A celula e a do lutador do slot.
VARIANTS = {"19E": {"nome": "Evil Sakura", "slot": 0x19, "contador": "evil_sakura.selected", "key": "19E"},
            **{k.upper(): {"nome": v["name"], "slot": v["slot"], "key": k.upper(),
                           "contador": f"{v.get('tag', v['name'].lower())}.selected"}
               for k, v in M.IMPORTS.items()}}


def parse_key(text):
    """'19E' -> (0x19, variante); '0CS' -> (0x0C, variante); '0E' e a Chun-Li (nao e variante); '7' -> '07'."""
    key = text.strip().upper()
    key = key if key in VARIANTS else key.zfill(2)
    if key in VARIANTS:
        return key, VARIANTS[key]["slot"], VARIANTS[key]
    if not (len(key) == 2 and all(c in "0123456789ABCDEF" for c in key) and int(key, 16) < len(M.NAMES)):
        raise ValueError(f"lutador '{text}' desconhecido (use 00 a 19, {', '.join(VARIANTS)})")
    return key, int(key, 16), None


def enter_variant(sw, variant):
    """Versus com a variante nos dois lados: Select segurado na celula do lutador do slot e Select + X."""
    cell = OS.CELLS[variant["slot"]]
    sw.cmd("turbo", enabled=0)
    sw.cmd("clear_input")
    sw.s.savestate("load", OS.SLOT_MENU)
    sw.wait(40)
    sw.tap("r2", port=2)
    for _ in range(3):
        sw.tap("up")
    sw.tap("cross", w=400)
    for home, port in ((OS.P1_HOME, 1), (OS.P2_HOME, 2)):
        d = (cell[1] - home[1]) % 8
        for b in (["right"] * d if d <= 4 else ["left"] * (8 - d)) + ["down"] * (cell[0] - 1):
            sw.tap(b, f=10, w=20, port=port)
        kw = {"port": 2} if port == 2 else {}
        sw.cmd("press", buttons=AS.buttons_word(["select"]), frames=60, **kw)
        sw.wait(70)
        sw.tap("select", "cross", f=14, w=40, port=port)
    sw.tap("cross", w=100)
    sw.tap("cross", f=12, w=100, port=2)
    sw.tap("cross", w=200)
    sw.cmd("turbo", enabled=1)
    for _ in range(40):
        if sw.u8(BC.ADDR_SCENE) == 1:
            break
        sw.wait(20)
    sw.wait(380)
    counters = sw.cmd("mod_counters")
    if (sw.u8(BC.ADDR_P1_ID), sw.u8(BC.ADDR_P2_ID)) != (variant["slot"],) * 2 or variant["contador"] not in json.dumps(counters):
        raise RuntimeError(f"{variant['nome']} nao entrou: {counters}")
    sw.s.savestate("save", OS.SLOT_FIGHT)


def anim_now(sw, side):
    return sw.s.read_ram(FIGHTER[side] + ANIM_OFF + 6, 2)[0]


def charge_gauge(rec, cid):
    """Estado com a barra cheia para especiais e supers (OS.SLOT_GAUGE). Os dois trocam especiais, como em
    OS.Sweep.fill_gauge, mas so se salva com os dois de volta a postura: o fill_gauge salva no meio da troca e,
    se o lutador ficou atordoado, caido ou em dano, nenhum especial sai a partir dali."""
    sw = rec.sw
    sw.s.savestate("load", OS.SLOT_FIGHT)
    f0 = rec.frame()
    sw.wait(150)
    # a postura pode alternar entre duas animacoes (Darun: 0x100 e 0x200)
    idle = [set(rec.read(side, f0 + 30, rec.frame())["anim"]) for side in (0, 1)]
    saved = 0
    for k in range(54):
        a = OS.motion(OS.SPECIALS[k % 3], OS.SIX[(k // 3) % 6])
        sw.play((a, 46), (a, 46))
        if k % 6 != 5:
            continue
        sw.wait(90)
        if sw.s.read_ram(OS.ADDR_FLAGS, 4)[0] & 0x600:        # round ou luta decididos
            break
        ids = (sw.u8(BC.ADDR_P1_ID), sw.u8(BC.ADDR_P2_ID))
        if anim_now(sw, 0) in idle[0] and anim_now(sw, 1) in idle[1] and ids == (cid, cid):
            sw.s.savestate("save", OS.SLOT_GAUGE)
            saved += 1
    # sem nenhum momento desses (Sagat: os golpes dele derrubam), parte do comeco da luta: a barra e escrita logo abaixo
    sw.s.savestate("load", OS.SLOT_GAUGE if saved else OS.SLOT_FIGHT)
    sw.wait(6 if saved else 150)
    # as trocas nem sempre enchem as tres barras, e sem elas o nivel 3 nao sai (Super Electricity virava Surprise Forward)
    for addr in FIGHTER:
        sw.cmd("write_ram", addr=f"0x{addr + GAUGE_OFF:08X}", val=f"0x{GAUGE_FULL:02X}")
    sw.wait(4)
    got = [sw.u8(addr + GAUGE_OFF) for addr in FIGHTER]
    if got != [GAUGE_FULL] * 2:
        raise RuntimeError(f"barra: o valor escrito nao se manteve ({got})")
    sw.s.savestate("save", OS.SLOT_GAUGE)
    return saved


def merge_only(previous, clips, only):
    """Gravacao anterior com as acoes `only` (chaves) trocadas pelas de `clips`, no mesmo lugar; as novas vao antes do
    fim de round. Uma acao que nao saiu desta vez mantem a gravacao antiga."""
    new = {}
    for clip in clips:
        new.setdefault(clip["chave"].removesuffix("_p2"), []).append(clip)
    out = []
    for clip in previous:
        key = clip["chave"].removesuffix("_p2")
        if key in only and key in new:
            out += new.pop(key)
        elif not (key in only and any(c["chave"] == clip["chave"] for c in out)):
            out.append(clip)
    at = next((i for i, clip in enumerate(out) if clip["grupo"] == "Fim de round"), len(out))
    return out[:at] + [clip for got in new.values() for clip in got] + out[at:]


def record_char(rec, cid, deadline, variant=None, only=(), previous=None):
    """Grava um lutador; `variant` e uma entrada de VARIANTS (Evil Sakura, Sagat...) ou None. `only`: so as acoes com
    essas chaves, trocadas em `previous` (o JSON ja gravado)."""
    sw = rec.sw
    lib = M.Library()
    exe, ovl = lib.read("SLUS_005.48"), lib.read(f"OVL/PL{cid:02X}_1.OVL")
    evil = variant is VARIANTS["19E"]
    imported = variant["key"].lower() if variant and not evil else None
    if imported:
        acts = import_actions(lib, imported)  # os golpes do dono do slot ficam de fora
        sg = lib.imported(imported)
        anims = sg["anims"] + sg["common"]
    else:
        acts = MV.plan(exe, ovl, cid) + (evil_actions(exe) if evil else [])
        if evil:
            mem, base, *_ = lib.evil()
            anims = F.decode_anims(mem, base)
        else:
            anims = F.decode_anims(lib.pac(f"{cid:02x}"))
        anims += F.decode_common(lib.read("STG2/S00D.PAC"))
    valid = {a["id"] for a in anims}
    if only:
        acts = [a for a in acts if a["chave"] in only]
        if {a["chave"] for a in acts} != set(only):
            raise ValueError(f"acoes desconhecidas: {sorted(set(only) - {a['chave'] for a in acts})}")
    clips = []
    t0 = time.time()
    rec.watch_all()
    if variant:
        enter_variant(sw, variant)
    else:
        sw.enter_versus(cid)
    sw.cmd("turbo", enabled=1)
    print(f"  barra: {charge_gauge(rec, cid)} estados com os dois parados", flush=True)
    slots = {"luta": OS.SLOT_FIGHT, "barra": OS.SLOT_GAUGE}
    rest, base = set(), set()
    if only:
        rest = set(previous["postura"])
        base = {a for c in previous["clips"] if c["grupo"] in NAMED_BASE for a in c["anim"]} - rest
    for i, act in enumerate(acts):
        if time.time() > deadline:
            print("  tempo esgotado", flush=True)
            break
        # golpe com nome que nao mostrou animacao nova as vezes so nao saiu: tenta mais duas vezes
        named = act["grupo"] in SPECIAL_GROUPS and not act["nome"].startswith("Golpe ")
        for attempt in range(3 if named else 1):
            sw.s.savestate("load", slots[act["estado"]])
            sw.wait(6)
            f0 = rec.frame()
            p2 = (act["p2"], 4) if act["p2"] else OS.IDLE
            sw.play((act["passos"], act["espera"]), p2)
            f1 = rec.frame()
            got = []
            for side in (0, 1):
                if ("p1", "p2")[side] not in act["olhar"]:
                    continue
                rows = rec.read(side, f0, f1)
                if act["chave"] == "parado":
                    rest = {max(set(rows["anim"]), key=rows["anim"].count)}
                rows = trim(rows, rest, act["chave"] == "parado")
                if side == 1:
                    rows = trim_start(rows, rest)
                if not rows["anim"] or (side == 1 and set(rows["anim"]) <= rest):
                    continue
                got.append({"chave": act["chave"] + ("" if side == 0 else "_p2"), "nome": side_label(act, side),
                            "grupo": act["grupo"] if side == 0 else "Defesa e dano", "lado": side,
                            "comando": act["comando"], **rows})
            if not named or {a for c in got if c["lado"] == 0 for a in c["anim"]} - rest - base:
                break
            if attempt < 2:
                print(f"  {act['nome']}: nada novo, tentando de novo", flush=True)
        clips += got
        for c in got:
            if c["grupo"] in NAMED_BASE:
                base |= set(c["anim"]) - rest
        if i % 10 == 9:
            print(f"  {i + 1}/{len(acts)} ações, {time.time() - t0:.0f} s", flush=True)
    if only:
        sw.cmd("turbo", enabled=0)
        return merge_only(previous["clips"], clips, only), sorted(rest), previous["descartados"]
    # a postura e a volta a ela (a animacao entre o fim de um golpe e a postura) nao contam como golpe
    back = [c["anim"] for c in clips if c["chave"] == "longe_LP"]
    if back:
        seq = [a for i, a in enumerate(back[0]) if not i or back[0][i - 1] != a]
        rest |= set(seq[-2:])
    # fim de round e fim da luta: o lado 1 ataca ate decidir; grava a vitoria e o nocaute
    sw.s.savestate("load", OS.SLOT_GAUGE)
    sw.wait(6)
    for stage, flag in (("round", 0x200), ("luta", 0x400)):
        for k in range(160):
            a = ([(6, [], 14)] + OS.motion(OS.SPECIALS[k % 3], OS.SIX[(k // 3) % 6]), 30)
            sw.play(a, OS.IDLE)
            if sw.s.read_ram(OS.ADDR_FLAGS, 4)[0] & flag:
                break
        sw.cmd("input_route_stop")                      # a rota repete sozinha depois do fim
        sw.cmd("input_route_clear")
        f0 = rec.frame()
        sw.wait(900)
        for side, name in ((0, f"Vitória do {stage}" if stage == "round" else "Vitória da luta"), (1, "Nocaute" + (" (último round)" if stage == "luta" else ""))):
            rows = cut(rec.read(side, f0 - 60, rec.frame()), valid)
            if rows:
                clips.append({"chave": f"fim_{stage}{side}", "nome": name, "grupo": "Fim de round", "lado": side,
                              "comando": None, **trim_start(trim(rows, rest), rest)})
        if sw.decided():
            break
    sw.cmd("turbo", enabled=0)
    raw = sw.out / f"PL{variant['key'] if variant else f'{cid:02X}'}_bruto.json"     # tudo, inclusive o descartado
    raw.write_text(json.dumps({"postura": sorted(rest), "clips": clips}, separators=(",", ":"), ensure_ascii=False),
                   encoding="utf-8")
    clips, gone = drop_repeats(clips, rest)
    if gone:
        print("  sem animação própria (descartados):", ", ".join(sorted(set(gone))), flush=True)
    return clips, sorted(rest), sorted(set(gone))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", required=True)
    ap.add_argument("--chars", default="0C", help="ids em hexadecimal separados por virgula (19E = Evil Sakura, "
                    "0CS = Sagat, 01H = Hayate, 08B = Blanka, 00K = Kairi X2), ou all; no PowerShell, entre aspas")
    ap.add_argument("--only", default="", help="chaves de acoes separadas por virgula (ex.: cmd16): regrava so elas e as "
                    "troca no JSON que ja existe; um lutador por vez")
    ap.add_argument("--minutes", type=float, default=25, help="limite por lutador")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    lib = M.Library()
    chars = ([f"{i:02X}" for i in range(26)] + ["19E"] + ([k.upper() for k in M.IMPORTS] if lib.has_ex2() else [])
             if args.chars == "all" else [c for c in args.chars.split(",") if c.strip()])
    parsed = [parse_key(c) for c in chars]
    if any(k.lower() in M.IMPORTS for k, _c, _v in parsed) and not lib.has_ex2():
        print(f"estes lutadores precisam do disco do EX2: {lib.disc_ex2}")
        return 1
    only = tuple(k.strip() for k in args.only.split(",") if k.strip())
    previous = None
    if only:
        old = OUT / f"PL{parsed[0][0]}.json"
        if len(parsed) != 1 or not old.is_file():
            print("--only pede um lutador só, já gravado")
            return 1
        previous = json.loads(old.read_text(encoding="utf-8"))
    build = AS.resolve_build_dir(args.build_dir)
    evidence = EVIDENCE / time.strftime("%Y%m%d-%H%M%S")
    evidence.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    before = BC.preflight_saves()
    sw = OS.Sweep(build, evidence)
    rec = Recorder(sw)
    summary = {}
    try:
        sw.start(AS.pick_monitor1(AS.Win().monitors()))
        sw.game_option([(1, "left", 8), (2, "left", 5)])
        for key, cid, variant in parsed:
            name = f"PL{key}"
            print(f"{name} {variant['nome'] if variant else M.NAMES[cid]}", flush=True)
            t = time.time()
            try:
                clips, rest, gone = record_char(rec, cid, t + args.minutes * 60, variant, only, previous)
            except Exception as exc:  # noqa: BLE001 - registra e segue para o proximo lutador
                print(f"  FALHOU: {exc!r}", flush=True)
                print(traceback.format_exc(), flush=True)
                summary[name] = {"erro": repr(exc)}
                continue
            data = {"lutador": cid, "evil": key == "19E", "variante": key if variant else None, "versao": 1, "postura": rest, "descartados": gone, "clips": clips}
            (OUT / f"{name}.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
            anims = sorted({a for c in clips for a in c["anim"]})
            summary[name] = {"clips": len(clips), "animacoes": len(anims), "segundos": round(time.time() - t)}
            print(f"  {len(clips)} gravações, {len(anims)} animações distintas, {time.time() - t:.0f} s", flush=True)
    finally:
        sw.s.shutdown()
        summary["saves"] = "alterados" if BC.preflight_saves() != before else "intactos"
        (evidence / "resumo.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

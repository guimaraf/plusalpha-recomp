#!/usr/bin/env python3
"""Varredura autonoma de golpes: exercita o codigo dos overlays de personagem (PLxx_1 e PLxx_2).

Abre o jogo oculto no monitor 1 (auto_session.Session), entra no Versus 2P com o mesmo personagem
dos dois lados e injeta nos dois pads, de forma independente, golpes normais, especiais, supers,
arremessos e sequencias aleatorias. A cada lote le `overlay_static_entries` (overlay_native.py) e
continua enquanto aparecerem entradas nativas novas. Registra tambem os PCs interpretados.

Usa so input e savestate da propria sessao; nao escreve na RAM do jogo. O memory card e uma copia
de saves/card1AllUnlock.mcd na pasta de evidencia.

  python overlay_sweep.py --build-dir build-auto-f30b --chars all --out <pasta>
  python overlay_sweep.py --build-dir build-auto-f30b --chars 0C,10 --seconds 240
"""
import argparse
import json
import random
import shutil
import sys
import time
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import auto_session as AS  # noqa: E402
import bloco_b_collector as BC  # noqa: E402
import overlay_moves as OM  # noqa: E402
import overlay_native as ON  # noqa: E402

ADDR_FLAGS = 0x801D39E4        # bit 0x400 = partida decidida (docs/VERSUS_SCORE.md)
SLOT_MENU, SLOT_FIGHT, SLOT_GAUGE, SLOT_KO = 1, 3, 6, 5
ADDR_X1 = 0x801D4EB2            # posicao horizontal no mundo (s16); P2 = +0x1528
IDLE = ([(5, [], 4)], 4)

# id -> (celula da grade, extra). Extra = confirma com Select + X (so no Versus 2P).
CELLS = {0x0F: (1, 1), 0x08: (1, 2), 0x01: (1, 3), 0x0C: (1, 4), 0x0D: (1, 5), 0x0E: (1, 6),
         0x03: (1, 7), 0x09: (1, 8), 0x04: (2, 1), 0x02: (2, 2), 0x00: (2, 3), 0x19: (2, 4),
         0x18: (2, 5), 0x07: (2, 6), 0x05: (2, 7), 0x06: (2, 8), 0x10: (3, 1), 0x14: (3, 2),
         0x15: (3, 3), 0x12: (3, 4), 0x13: (3, 5), 0x17: (3, 6), 0x16: (3, 7)}
EXTRAS = {0x11: (3, 1), 0x0A: (3, 2), 0x0B: (3, 3)}
P1_HOME, P2_HOME = (1, 4), (1, 5)

DIRS = {1: ("down", "left"), 2: ("down",), 3: ("down", "right"), 4: ("left",), 5: (), 6: ("right",),
        7: ("up", "left"), 8: ("up",), 9: ("up", "right")}
MIRROR = {1: 3, 3: 1, 4: 6, 6: 4, 7: 9, 9: 7, 2: 2, 5: 5, 8: 8}
BTN = {"LP": "square", "MP": "triangle", "HP": "l1", "LK": "cross", "MK": "circle", "HK": "r1"}
SIX = [["LP"], ["MP"], ["HP"], ["LK"], ["MK"], ["HK"]]

SPECIALS = [(2, 3, 6), (2, 1, 4), (6, 2, 3), (4, 2, 1), (4, 1, 2, 3, 6), (6, 3, 2, 1, 4), (2, 5, 2),
            (6, 5, 6), (4, 5, 4)]
SUPERS = [(2, 3, 6, 2, 3, 6), (2, 1, 4, 2, 1, 4), (6, 3, 2, 1, 4, 6, 3, 2, 1, 4), (4, 1, 2, 3, 6, 4, 1, 2, 3, 6),
          (2, 3, 6, 3, 2, 1, 4), (2, 1, 4, 1, 2, 3, 6), (6, 2, 3, 6, 2, 3)]


def word(d, buttons, face):
    names = list(DIRS[MIRROR[d] if face < 0 else d]) + [BTN.get(b, b) for b in buttons]
    return AS.buttons_word(names) if names else AS.IDLE_WORD


def motion(ds, buttons, hold=3, press=4):
    """Comando: cada direcao por `hold` frames; a ultima leva o(s) botao(oes)."""
    return [(d, [], hold) for d in ds[:-1]] + [(ds[-1], [], 1), (ds[-1], buttons, press), (5, [], 2)]


def structured(supers):
    """Lista fixa de acoes [(passos, frames de espera)]. passos = [(dir, botoes, frames)]."""
    out = []
    if not supers:
        for d in (5, 2, 6, 4):                      # normais em pe, agachado, para a frente e para tras
            out += [([(d, [], 3), (d, b, 4), (5, [], 2)], 34) for b in SIX]
        for d in (8, 9, 7):                         # normais no ar
            out += [([(d, [], 5), (5, [], 12), (5, b, 4), (5, [], 2)], 40) for b in SIX]
        out += [([(5, b, 4), (5, [], 2)], 45) for b in (["LP", "LK"], ["MP", "MK"], ["HP", "HK"],
                ["LP", "MP"], ["MP", "HP"], ["LK", "MK"], ["MK", "HK"], ["LP", "MP", "HP"], ["LK", "MK", "HK"])]
        out += [(motion((6, 5, 6), []), 30), (motion((4, 5, 4), []), 30), ([(4, [], 60)], 5), ([(1, [], 60)], 5)]
        for ds in SPECIALS:
            out += [(motion(ds, b), 70) for b in SIX]
        for a, b in ((4, 6), (2, 8), (1, 9), (1, 6)):  # carga
            out += [([(a, [], 62), (b, [], 1), (b, k, 4), (5, [], 2)], 60) for k in SIX]
        out += [([(d, [], 3) for d in (6, 3, 2, 1, 4, 7, 8, 9)] + [(5, b, 4), (5, [], 2)], 80) for b in SIX]
        out += [([(5, b, 2), (5, [], 2)] * 9, 40) for b in SIX]           # botao repetido
        near = [(6, [], 46)]                        # encostado: arremessos e agarroes
        out += [(near + [(6, [], 2), (6, b, 4), (5, [], 2)], 80) for b in SIX]
        for ds in ((6, 3, 2, 1, 4, 7, 8, 9), (6, 3, 2, 1, 4), (4, 1, 2, 3, 6)):
            out += [(near + motion(ds, b, 2), 90) for b in SIX]
        for ds in ((2, 3, 6), (2, 1, 4)):           # especiais no ar
            out += [([(9, [], 5), (5, [], 8)] + motion(ds, b, 2), 60) for b in SIX]
    else:
        for ds in SUPERS:
            out += [(motion(ds, b), 170) for b in SIX]
        out += [([(4, [], 62), (6, [], 4), (4, [], 4), (6, b, 4), (5, [], 2)], 170) for b in SIX]
        out += [([(1, [], 62), (3, [], 4), (1, [], 4), (9, b, 4), (5, [], 2)], 170) for b in SIX]
        out += [([(d, [], 2) for d in (6, 3, 2, 1, 4, 7, 8, 9) * 2] + [(5, b, 4), (5, [], 2)], 170) for b in SIX]
        out += [([(5, ["LP"], 3), (5, [], 3), (5, ["LP"], 3), (5, [], 2), (6, [], 4), (6, ["LK"], 3), (5, ["HP"], 4)], 200),
                ([(5, ["HP"], 3), (5, ["LK"], 3), (4, [], 4), (4, ["LP"], 3), (4, [], 2), (5, ["LP"], 4)], 200)]
        out += [(motion(ds, b), 170) for ds in SUPERS[:3] for b in (["LP", "MP", "HP"], ["LK", "MK", "HK"])]
        out += [([(6, [], 46)] + [(d, [], 2) for d in (6, 3, 2, 1, 4, 7, 8, 9) * 2] + [(5, b, 4), (5, [], 2)], 170)
                for b in (["LP"], ["HP"], ["LK"], ["HK"])]            # 720 encostado
        for ds in ((2, 3, 6, 2, 3, 6), (2, 1, 4, 2, 1, 4)):   # super no ar
            out += [([(9, [], 5), (5, [], 4)] + motion(ds, b, 2), 150) for b in SIX]
    return out


def command_steps(cmd, b):
    """Comando lido do overlay (overlay_moves.decode) + botao -> (passos, espera ate o golpe acabar)."""
    kind, ds, wait = cmd["tipo"], tuple(cmd["passos"]), 130
    if kind == "motion3":
        b = cmd["botoes"]
        st = motion(ds, b, 3) if ds else [(5, b, 4), (5, [], 2)]
    elif kind == "motion":
        st, wait = motion(ds, b, 2 if len(ds) > 3 else 3), 240 if len(ds) > 3 else 130
    elif kind == "sequencia":
        st, wait = [], 260
        for d, k in ds:
            st += [(d, k, 3), (5, [], 2)]
    elif kind == "carga":
        st = [(ds[0], [], cmd["quadros"][0] + 14)] + [(d, [], 3) for d in ds[1:-1]] + [(ds[-1], [], 1), (ds[-1], b, 4), (5, [], 2)]
        wait = 240 if len(ds) > 2 else 130
    elif kind == "giro":
        st = [(6, [], 2)] + [(d, [], 2) for d in ds] + [(5, b, 4), (5, [], 2)]
        wait = 200
    elif kind == "repetir":
        st = [(5, b, 2), (5, [], 2)] * 12
    elif kind == "segurar":
        st = [(5, cmd["botoes"], cmd["hold"]), (5, [], 2)]
    else:                                               # toque e toque_duplo
        st = [(d, [], 3) for d in ds[:-1]] + [(ds[-1], [], 1), (ds[-1], b if kind == "toque" else [], 5), (5, [], 2)]
    return st, wait


def character_actions(cmds, short=False):
    """Todas as variacoes dos comandos do personagem; short = um botao por comando."""
    out, seen = [], set()
    for c in cmds:
        key = (c["tipo"], str(c["passos"]), tuple(c["botoes"]))
        if key in seen:
            continue
        seen.add(key)
        if c["tipo"] == "segurar":
            holds = [c["quadros"][0] + 10] if short else [c["quadros"][i] + 10 for i in (0, 2, 4) if i < len(c["quadros"])]
            out += [command_steps(dict(c, hold=h), None) for h in holds]
        elif c["tipo"] in ("sequencia", "toque_duplo", "motion3"):
            out.append(command_steps(c, None))
        else:
            out += [command_steps(c, [b]) for b in (c["botoes"][-1:] if short else c["botoes"])]
    return out


def calm_pairs(cmds):
    """Segunda passada: so um lado ataca e cada golpe vai ate o fim. -> [(estado, acao P1, acao P2)]."""
    normals = [([(d, [], 3), (d, b, 4), (5, [], 2)], 70) for d in (5, 2, 6, 4) for b in SIX]
    air = [([(d, [], 5), (5, [], 10), (5, b, 4), (5, [], 2)], 70) for d in (8, 9) for b in SIX]
    full, short = character_actions(cmds), character_actions(cmds, short=True)

    def near(acts, frames=46):
        return [([(6, [], frames)] + s, w) for s, w in acts]
    out = [("luta", a, IDLE) for a in normals + air]                             # no vazio
    out += [("barra", a, IDLE) for a in full]
    out += [("luta", a, IDLE) for a in near(normals)]                            # acertando
    out += [("luta", ([(6, [], 80), (d, b, 4), (5, [], 2)], 170), IDLE)            # arremesso: so agarra encostado
            for d in (6, 4) for b in (["MP"], ["HP"], ["MK"], ["HK"])]
    out += [("barra", a, IDLE) for a in near(full)]
    for a in near(short):                                                        # defendido
        out.append(("barra", a, ([(1, [], sum(n for _, _, n in a[0]) + 90)], 4)))
    for a in near(short, 30):                                                    # adversario no ar
        out.append(("barra", a, ([(5, [], max(1, sum(n for _, _, n in a[0]) - 14)), (8, [], 6)], 60)))
    out += [("barra", ([(9, [], 5), (5, [], 7)] + s, w), IDLE) for s, w in short]    # comando no ar
    out += [("barra", ([(6, [], 46), (2, ["LK"], 4), (5, [], 4)] + s, w), IDLE) for s, w in short]  # cancelando um normal
    out += [("barra", ([(6, [], 46)] + s + [(5, [], 24)] + s + [(5, [], 24)] + s, w), IDLE) for s, w in short]  # repetido
    return out


def random_action(rng):
    """Sequencia aleatoria: aproximacao, normal, especial/super em cancelamento, arremesso, defesa."""
    st = []
    for _ in range(rng.randint(1, 4)):
        k = rng.random()
        b = rng.choice(SIX)
        if k < .22:
            st += [(rng.choice((6, 6, 4, 9, 7, 3)), [], rng.randint(4, 30))]
        elif k < .42:
            st += [(rng.choice((5, 2, 6, 4, 3)), b, 4), (5, [], rng.randint(1, 10))]
        elif k < .70:
            st += motion(rng.choice(SPECIALS), b, rng.randint(2, 3)) + [(5, [], rng.randint(0, 14) + 1)]
        elif k < .88:
            st += motion(rng.choice(SUPERS), b, 2) + [(5, [], rng.randint(1, 20))]
        elif k < .94:
            st += [(rng.choice((4, 1)), [], rng.randint(30, 64)), (rng.choice((6, 8, 9)), b, 4), (5, [], 4)]
        else:
            st += [(5, rng.choice((["MP", "MK"], ["HP", "HK"], ["LP", "LK"])), 4), (5, [], 4)]
    return st, rng.randint(10, 80)


class Sweep:
    def __init__(self, build_dir, out, port=AS.DEFAULT_PORT, seed=1):
        self.build, self.out, self.port = Path(build_dir), Path(out), port
        self.rng = random.Random(seed)
        self.s = AS.Session(self.build, self.out, port)
        self.em = ON.EntryMap.load(self.build / "static-overlays" / "AOT_STATIC_AUDIT.json")
        self.tracker = ON.NativeTracker(self.em)
        self.probe = BC.build_probe(self.em, BC.build_iso())
        if self.probe is None:
            raise RuntimeError("sem disco/mapa de codigo: nao da para atribuir entradas")
        self.interp = {}
        self.results = {}
        self.random_only = self.second_pass = False
        self.iso = BC.build_iso()
        self.t0 = time.time()

    # -- comandos
    def cmd(self, name, **kw):
        return self.s.cmd(name, **kw)

    def wait(self, n):
        self.s.wait_frames(n)

    def tap(self, *b, f=6, w=20, port=1):
        kw = {"port": 2} if port == 2 else {}
        self.cmd("press", buttons=AS.buttons_word(b), frames=f, **kw)
        self.wait(f + w)

    def u8(self, a):
        return self.s.read_ram(a, 1)[0]

    def shot(self, name):
        """O framebuffer alterna entre quadros parciais: fica a captura com mais conteudo. O PNG do
        runtime nao tem compressao, entao o tamanho do arquivo nao serve para comparar."""
        best, richest = None, -1
        for _ in range(5):
            r = self.cmd("screenshot_file", path=str(self.out / "_tmp.png").replace("\\", "/"))
            if r.get("ok"):
                d = (self.out / "_tmp.png").read_bytes()
                n = len(zlib.compress(d, 1))
                if n > richest:
                    best, richest = d, n
            self.wait(2)
        (self.out / "_tmp.png").unlink(missing_ok=True)
        if best:
            (self.out / f"{name}.png").write_bytes(best)

    def sample(self, mark):
        res = self.probe.residents(lambda a, n: BC.read_bytes(self.port, a, n))
        r = self.tracker.ingest(ON.query_hits(self.cmd), res, None, mark)
        for pc, (h, i) in BC.per_pc_map(self.cmd("dirty_ram_stats").get("per_pc")).items():
            cls, reg = BC.classify_pc(pc)
            if cls in ("exe", "overlay", "outro") and pc not in self.interp:
                self.interp[pc] = {"pc": f"0x{pc:08X}", "classe": cls, "regiao": reg, "hits": h,
                                   "insns": i, "marca": mark, "residentes": {k: sorted(v) for k, v in res.items()}}
                print(f"  PC INTERPRETADO 0x{pc:08X} ({cls}) em {mark}", flush=True)
        return r

    # -- navegacao
    def start(self, monitor):
        mc = self.out / "memcard"
        mc.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BC.CARD_SRC, mc / "card1.mcd")
        self.s.launch(monitor)
        ON.check_runtime(self.cmd, self.em)
        self.cmd("turbo", enabled=1)
        while self.s.frame() < 3500:
            time.sleep(0.2)
        self.cmd("turbo", enabled=0)
        self.tap("start", w=120)
        self.tap("start", w=120)
        if self.u8(BC.ADDR_SCENE) != 7:
            raise RuntimeError("Mode Select nao alcancado")
        for b in ("down", "down", "down", "right"):
            self.tap(b)
        self.tap("cross", w=400)                                    # Option
        for b, w in (("down", 20), ("down", 20), ("cross", 200), ("cross", 200), ("cross", 400), ("start", 300)):
            self.tap(b, w=w)                                        # Memory Card > Load > slot 1
        self.shot("option_apos_load")

    def game_option(self, changes):
        """changes: [(linha, direcao, vezes)]; sai para o Mode Select com o cursor em Option."""
        self.tap("up")
        self.tap("up")
        self.tap("cross", w=200)
        row = 0
        for line, b, n in changes:
            while row < line:
                self.tap("down")
                row += 1
            for _ in range(n):
                self.tap(b, w=14)
        self.wait(40)
        self.shot("game_option")
        self.tap("start", w=300)
        self.tap("start", w=300)
        if self.u8(BC.ADDR_SCENE) != 7:
            raise RuntimeError("Mode Select nao alcancado depois do Option")
        self.s.savestate("save", SLOT_MENU)

    def pick(self, home, cell, extra, port):
        d = (cell[1] - home[1]) % 8
        for b in (["right"] * d if d <= 4 else ["left"] * (8 - d)) + ["down"] * (cell[0] - 1):
            self.tap(b, f=10, w=20, port=port)
        self.tap(*(("select", "cross") if extra else ("cross",)), f=14, w=40, port=port)

    def enter_versus(self, cid, tries=3):
        for k in range(tries):
            try:
                return self._enter_versus(cid)
            except RuntimeError as exc:
                self.shot(f"PL{cid:02X}_entrada_falhou_{k}")
                print(f"  PL{cid:02X}: entrada {k + 1} falhou ({exc})", flush=True)
                if k + 1 == tries:
                    raise

    def _enter_versus(self, cid):
        cell, extra = (EXTRAS[cid], True) if cid in EXTRAS else (CELLS[cid], False)
        self.cmd("turbo", enabled=0)
        self.cmd("clear_input")
        self.s.savestate("load", SLOT_MENU)
        self.wait(40)
        self.tap("r2", port=2)                                      # "pluga" o pad 2
        for _ in range(3):
            self.tap("up")
        self.tap("cross", w=400)
        self.pick(P1_HOME, cell, extra, 1)
        self.pick(P2_HOME, cell, extra, 2)
        self.tap("cross", w=100)
        self.tap("cross", f=12, w=100, port=2)
        self.tap("cross", w=200)
        self.cmd("turbo", enabled=1)
        for _ in range(40):
            if self.u8(BC.ADDR_SCENE) == 1:
                break
            self.wait(20)
        self.wait(380)
        got = self.u8(BC.ADDR_P1_ID), self.u8(BC.ADDR_P2_ID)
        if got != (cid, cid):
            raise RuntimeError(f"esperado id 0x{cid:02X} dos dois lados, veio {got}")
        self.s.savestate("save", SLOT_FIGHT)

    # -- acoes simultaneas nos dois pads
    def faces(self):
        """Lado para onde cada um olha, pela posicao: um golpe que atravessa troca os lados."""
        x1, x2 = (AS.le_value(self.s.read_ram(a, 2)[1], 2) for a in (ADDR_X1, ADDR_X1 + 0x1528))
        x1, x2 = (x - 0x10000 if x & 0x8000 else x for x in (x1, x2))
        return (1, -1) if x1 <= x2 else (-1, 1)

    def play(self, a1, a2):
        """a1 vai pela input_route (exata por leitura do pad); a2 por `press` na porta 2."""
        f1, f2 = self.faces()
        (s1, w1), (s2, w2) = a1, a2
        self.cmd("input_route_stop")
        self.cmd("input_route_clear")
        for d, b, n in s1:
            self.cmd("input_route_append", buttons=word(d, b, f1), frames=n)
        t1 = sum(n for _, _, n in s1)
        begin = self.s.frame()
        self.cmd("input_route_start")
        at = begin
        for d, b, n in s2:
            self.cmd("press", buttons=word(d, b, f2), frames=n + 2, port=2)
            at += n
            while self.s.frame() < at:
                time.sleep(0.0005)
        end = max(begin + t1 + w1, at + w2)
        t = time.time()
        while self.s.frame() < end:
            time.sleep(0.001)
            if time.time() - t > 60:
                raise TimeoutError("jogo parou durante a acao")

    def batch(self, acts, slot, size, mark, deadline):
        """Executa pares de acoes, recarregando o estado a cada `size`; devolve entradas novas."""
        new = 0
        for k in range(0, len(acts), size):
            if time.time() > deadline:
                break
            self.s.savestate("load", slot)
            self.wait(6)
            for a1, a2 in acts[k:k + size]:
                self.play(a1, a2)
                if self.decided():
                    break
            new += sum(self.sample(mark)["novas"].values())
        return new

    def decided(self):
        return bool(self.s.read_ram(ADDR_FLAGS, 4)[0] & 0x400)

    def fill_gauge(self, mark):
        """Os dois enchem a barra com especiais. Cada salvamento e um estado com mais barra; o
        ultimo antes do fim da partida fica em SLOT_GAUGE."""
        self.s.savestate("load", SLOT_FIGHT)
        self.wait(6)
        for k in range(54):
            a = motion(SPECIALS[k % 3], SIX[(k // 3) % 6])
            self.play((a, 46), (a, 46))
            fl = self.s.read_ram(ADDR_FLAGS, 4)[0]
            if fl & 0x400:
                break
            if k % 6 == 5 and not fl & 0x200:       # 0x200 = round decidido
                self.s.savestate("save", SLOT_GAUGE)
        self.sample(mark)

    def finish_match(self, winner, mark):
        """Luta ate o fim sem recarregar: KO, fim de round, pose de vitoria e tela de resultado."""
        self.s.savestate("load", SLOT_GAUGE)
        self.wait(6)
        idle = ([(5, [], 4)], 4)
        for k in range(90):
            a = ([(6, [], 14)] + motion(SPECIALS[k % 3], SIX[(k // 3) % 6]), 30)
            self.play(*((a, idle) if winner == 1 else (idle, a)))
            if self.decided():
                break
        for _ in range(4):
            self.wait(150)
            self.sample(mark)

    def calm(self, ch, deadline):
        """Segunda passada: cada acao parte do estado salvo e roda inteira, sem o outro lado atacar."""
        cmds = [m["comando"] for m in OM.moves(self.iso.read_file(f"OVL/{ch}_1.OVL")) if m["comando"]]
        slots = {"luta": SLOT_FIGHT, "barra": SLOT_GAUGE}
        acts = calm_pairs(cmds)
        for k, (where, a1, a2) in enumerate(acts):
            if time.time() > deadline:
                return k, len(acts)
            self.s.savestate("load", slots[where])
            self.wait(6)
            self.play(a1, a2)
            if k % 8 == 7:
                self.sample(ch)
        self.sample(ch)
        return len(acts), len(acts)

    def endings(self, ch, times=4):
        """Fins de luta repetidos para os dois lados: a pose e sorteada pelo jogo."""
        for winner in (1, 2):
            self.s.savestate("load", SLOT_GAUGE)
            self.wait(6)
            saved = False
            for k in range(90):
                a = ([(6, [], 14)] + motion(SPECIALS[k % 3], SIX[(k // 3) % 6]), 30)
                self.play(*((a, IDLE) if winner == 1 else (IDLE, a)))
                fl = self.s.read_ram(ADDR_FLAGS, 4)[0]
                if fl & 0x400:
                    break
                if k % 4 == 3 and not fl & 0x200:
                    self.s.savestate("save", SLOT_KO)
                    saved = True
            self.wait(420)
            self.sample(ch)
            for n in range(times if saved else 0):
                self.s.savestate("load", SLOT_KO)
                self.wait(7 + 5 * n)                    # outro instante, outro sorteio
                for k in range(40):
                    a = ([(6, [], 14)] + motion(SPECIALS[(k + n) % 3], SIX[(k + n) % 6]), 30)
                    self.play(*((a, IDLE) if winner == 1 else (IDLE, a)))
                    if self.decided():
                        break
                self.wait(420)
                self.sample(ch)

    def progress(self, ch):
        s = self.tracker
        f1, f2 = self.em.canon(f"OVL/{ch}_1.OVL"), self.em.canon(f"OVL2/{ch}_2.OVL")
        n = self.em.natural_of(f1)
        o1 = s.state.get(f1, {}).get("obs", set()) & n
        o2 = {a - ON.P2_DELTA for a in s.state.get(f2, {}).get("obs", set())} & n
        return len(o1), len(o2), len(o1 | o2), len(n)

    def sweep_char(self, cid, seconds):
        ch = f"PL{cid:02X}"
        name = BC.char_name(cid)
        t0 = time.time()
        deadline = t0 + seconds
        steps = []

        def done(step):
            steps.append([step, round(time.time() - t0), self.progress(ch)[2]])

        self.enter_versus(cid)
        self.shot(f"{ch}_luta")
        self.sample(ch)
        self.cmd("turbo", enabled=1)
        idle = ([(5, [], 4)], 4)
        base = structured(False)
        if not self.random_only:
            self.batch([(a, a) for a in base], SLOT_FIGHT, 8, ch, deadline)     # os dois lados juntos
            done("golpes")
        self.fill_gauge(ch)
        done("barra")
        if self.second_pass:
            ran, total = self.calm(ch, deadline)
            done(f"calma {ran}/{total}")
            self.endings(ch)
            done("poses")
        if not self.random_only:
            self.batch([(a, idle) for a in structured(True)], SLOT_GAUGE, 1, ch, deadline)
            done("supers")
            for w in (1, 2):
                self.finish_match(w, ch)
            done("fim_de_luta")
        dry = n = 0
        while time.time() < deadline and dry < 10:
            acts = [(random_action(self.rng), random_action(self.rng)) for _ in range(6)]
            got = self.batch(acts, self.rng.choice((SLOT_FIGHT, SLOT_GAUGE, SLOT_GAUGE)), 6, ch, deadline)
            n += 1
            dry = 0 if got else dry + 1
        done("aleatorio")
        self.cmd("turbo", enabled=0)
        o1, o2, o, t = self.progress(ch)
        self.results[ch] = {"nome": name, "naturais_p1": o1, "naturais_p2": o2, "naturais_uniao": o,
                            "naturais_total": t, "etapas": steps, "lotes_aleatorios": n,
                            "parou_por": "sem_novidade" if dry >= 10 else "tempo",
                            "segundos": round(time.time() - t0, 1)}
        print(f"{ch} {name}: {o}/{t} (P1 {o1}, P2 {o2}; {self.results[ch]['parou_por']}, "
              f"{self.results[ch]['segundos']} s) {steps}", flush=True)

    def save(self, erro=None):
        st = self.cmd("dispatch_stats") if self.s.proc and self.s.proc.poll() is None else {}
        data = {"ferramenta": "overlay_sweep.py", "build_dir": str(self.build), "erro": erro,
                "duracao_s": round(time.time() - self.t0, 1), "personagens": self.results,
                "miss_total": st.get("miss_total"),
                "pcs_interpretados": sorted(self.interp.values(), key=lambda r: r["pc"]),
                "nativo": self.tracker.summary()}
        (self.out / "resumo.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        return data


def parse_chars(text):
    if text == "all":
        return sorted(CELLS) + sorted(EXTRAS)
    ids = [int(x, 16) for x in text.split(",") if x.strip()]
    bad = [x for x in ids if x not in CELLS and x not in EXTRAS]
    if bad:
        raise ValueError(f"ids desconhecidos: {[hex(x) for x in bad]}")
    return ids


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", required=True)
    ap.add_argument("--chars", default="all", help="ids hex separados por virgula, ou all")
    ap.add_argument("--seconds", type=float, default=300, help="limite por personagem")
    ap.add_argument("--random-only", action="store_true",
                    help="segunda passada: so a barra cheia e as sequencias aleatorias")
    ap.add_argument("--second-pass", action="store_true",
                    help="segunda passada: comandos lidos do overlay, um lado so, cada golpe ate o fim")
    ap.add_argument("--out", required=True, help="pasta nova de evidencia")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--port", type=int, default=AS.DEFAULT_PORT)
    args = ap.parse_args(argv)
    ids = parse_chars(args.chars)
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        ap.error(f"evidencia existente preservada: {out}")
    out.mkdir(parents=True, exist_ok=True)
    monitor = AS.pick_monitor1(AS.Win().monitors())
    before = BC.preflight_saves()
    sw = Sweep(AS.resolve_build_dir(args.build_dir), out, args.port, args.seed)
    sw.second_pass = args.second_pass
    sw.random_only = args.random_only or args.second_pass
    err = None
    try:
        sw.start(monitor)
        # DAMAGE no minimo e TIME COUNT no maximo, para as lutas durarem
        sw.game_option([(1, "left", 8), (2, "left", 5)])
        for cid in ids:
            try:
                sw.sweep_char(cid, args.seconds)
            except (RuntimeError, TimeoutError) as exc:
                sw.results[f"PL{cid:02X}"] = {"nome": BC.char_name(cid), "erro": repr(exc)}
                print(f"PL{cid:02X} ERRO {exc!r}", flush=True)
                if sw.s.proc.poll() is not None:
                    raise
            sw.save()
    except Exception as exc:  # noqa: BLE001
        err = repr(exc)
        print(f"ERRO: {err}", file=sys.stderr)
    finally:
        try:
            sw.save(err)
        finally:
            sw.s.shutdown()
    if BC.preflight_saves() != before:
        print("ERRO: saves/ mudou durante a sessao", file=sys.stderr)
        return 2
    failed = [c for c, r in sw.results.items() if "erro" in r]
    if failed:
        print(f"ERRO: personagens sem varredura: {failed}", file=sys.stderr)
    return 1 if err or failed else 0


if __name__ == "__main__":
    sys.exit(main())

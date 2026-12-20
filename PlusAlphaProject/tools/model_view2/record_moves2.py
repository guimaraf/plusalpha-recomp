#!/usr/bin/env python3
"""Grava no EX2 Plus as animacoes de cada acao dos lutadores, para o Model View 2 dar nome a elas.

Adapta o gravador do alpha (model_view/record_moves.py): abre o jogo do EX2 oculto, entra no Versus com o mesmo
lutador dos dois lados e executa o plano de ex2_moves.py (movimentos, golpes normais, arremessos, defesa e dano,
especiais, supers e golpes unicos da lista do proprio jogo, fim de round e de luta). A cada quadro le, do historico
da porta de debug, a animacao, o quadro, a posicao e a rotacao dos dois lutadores. Usa so entrada de controle e
savestates da propria sessao; o memory card e uma copia.

O EX2 tem de ser a build de analise (docs/IMPORTAR_LUTADOR_EX2.md, "Build de analise do EX2"): a do launcher nao
tem `read_frame_ram_range`.

  python tools/model_view2/record_moves2.py --chars 16          (Sagat)
  python tools/model_view2/record_moves2.py --chars "0C,16"     (lista em hexa, entre aspas no PowerShell)

Saida: PlusAlphaProject/local/model_view2/clips/PLxx.json, no mesmo esquema das gravacoes do alpha
(lutador, versao, postura, descartados, clips[chave, nome, grupo, lado, comando, anim, fr, tk, x, y, z, ry]).
No EX2 nao ha tique: `tk` repete o quadro da animacao (`fr`). Os clips crus ficam nas evidencias.
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
PROJECT = TOOLS.parent
REPO = PROJECT.parent
sys.path[:0] = [str(HERE), str(TOOLS / "model_view"), str(TOOLS)]

import alpha_map as AM  # noqa: E402
import auto_session as AS  # noqa: E402
import ex2_formats as X  # noqa: E402
import ex2_moves as EM  # noqa: E402
import moves as MV  # noqa: E402
import overlay_sweep as OS  # noqa: E402
import record_moves as RM  # noqa: E402  (o gravador do alpha: corte, descarte e rotulos)

PORT = 4370
BUILD = REPO / "ex2plus-recomp" / "build-debug"
EXE = BUILD / "Street_Fighter_EX2_Plus.exe"
DISC_CUE = PROJECT / "disc-ex2" / "Street Fighter EX2 Plus (USA).cue"
UCRT = REPO / "tools" / "msys64" / "ucrt64" / "bin"
BIOS_CANDIDATES = (Path(r"E:\GamesRecompsPorts\PS1\SCPH1001.BIN"), REPO / "gameFiles" / "bios" / "SCPH1001.BIN")
# save do EX2 com todos liberados; sem ele, Kairi, Shadow, Garuda e Hayate ficam bloqueados na selecao
CARD_CANDIDATES = (PROJECT / "local" / "model_view2" / "ex2_card1.mcd",
                   Path(r"E:\GamesRecompsPorts\PS1\street-fighter-ex2-plus.23006.mcd"))
CARD_SAVE = b"BASLUS-01105"                             # nome do save do EX2 Plus (USA) no diretorio do card
OUT = PROJECT / "local" / "model_view2" / "clips"
EVIDENCE = REPO.parent / "relatorios" / "model_view2" / "gravacao"

# lutador do EX2 (estrutura igual a do alpha, com outros deslocamentos; docs/IMPORTAR_LUTADOR_EX2.md)
FIGHTER = (0x801E7FD0, 0x801E7FD0 + 0x187C)             # lado 1 e lado 2
BASE_LEN, ANIM_OFF, ANIM_LEN = 0x50, 0x1D0, 0x12
ANIM_AT, FRAME_AT = 0xA, 0x10                           # id da animacao (+0x1DA) e quadro (+0x1E0)
ADDR_SCENE = 0x801E6670                                 # 7 Mode Select, 0 selecao, 1 luta (ja no carregamento)
ADDR_FLAGS = 0x801E669C                                 # 0x600 liga no primeiro nocaute e nao separa round de partida
ADDR_CURSOR = 0x801E6680                                # id do lutador sob o cursor, +0 lado 1, +1 lado 2
ADDR_SAVE = 0x801F4ED0                                  # bits de liberacao na copia viva do save (0xFF = tudo liberado)
START_X = -352                                          # x do lado 1 na postura, no comeco da luta
SLOT_MENU, SLOT_FIGHT, SLOT_GAUGE = 3, 1, 6

# botoes do EX2: HP = R1 e HK = R2 (no alpha: L1 e R1)
BTN = {"LP": "square", "MP": "triangle", "HP": "r1", "LK": "cross", "MK": "circle", "HK": "r2"}


def word(d, buttons, face):
    """Palavra do pad (ativo-baixo) para direcao `d` do teclado numerico olhando para `face` (1 = direita)."""
    names = list(OS.DIRS[OS.MIRROR[d] if face < 0 else d]) + [BTN.get(b, b) for b in buttons]
    return AS.buttons_word(names) if names else AS.IDLE_WORD


def decode_fields(base, anim):
    """Campos de um quadro do lutador: `base` = 0x50 bytes do inicio da estrutura, `anim` = bytes a partir de +0x1D0."""
    row = {"anim": struct.unpack_from("<H", anim, ANIM_AT)[0], "fr": struct.unpack_from("<h", anim, FRAME_AT)[0]}
    row["tk"] = row["fr"]                               # sem tique no EX2
    for key, off in (("x", 0x12), ("y", 0x16), ("z", 0x1A), ("ry", 0x4A)):
        row[key] = struct.unpack_from("<h", base, off)[0]
    return row


def first_existing(paths, what):
    for p in paths:
        if Path(p).is_file():
            return Path(p)
    raise FileNotFoundError(f"{what} nao encontrado em: {', '.join(map(str, paths))}")


class Ex2Session(AS.Session):
    """Sessao com o EX2: so o lancamento muda em relacao a do alpha."""

    def __init__(self, evidence, port=PORT, card=None, bios=None):
        super().__init__(BUILD, evidence, port)
        self.card, self.bios = card, bios

    def launch(self, monitor=None):
        if not EXE.is_file():
            raise FileNotFoundError(f"build de analise do EX2 ausente: {EXE}")
        if not AS.port_is_free(self.port):
            raise RuntimeError(f"porta {self.port} ocupada; nao lanco.")
        mc = self.evidence / "memcard"
        mc.mkdir(parents=True, exist_ok=True)
        card = Path(self.card or first_existing(CARD_CANDIDATES, "memory card do EX2 (--card)"))
        if CARD_SAVE not in card.read_bytes()[:0x800]:
            raise RuntimeError(f"{card} nao tem save do EX2 Plus: nem todos os lutadores estariam liberados")
        shutil.copyfile(card, mc / "card1.mcd")
        bios = self.bios or first_existing(BIOS_CANDIDATES, "BIOS")
        cmd = [str(EXE), "--no-launcher", "--game", "game.toml", "--memcard-dir", str(mc), "--bios", str(bios),
               "--disc", str(DISC_CUE), "--debug-port", str(self.port), "--hidden-window"]
        env = dict(os.environ, **AS.NO_HOST_PADS, SDL_AUDIO_DRIVER="dummy")
        env["PATH"] = str(UCRT) + os.pathsep + env["PATH"]     # a build nao e estatica
        out = open(self.evidence / "game_stdout.log", "w", encoding="utf-8", errors="replace")
        err = open(self.evidence / "game_stderr.log", "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(cmd, cwd=str(BUILD), env=env, stdout=out, stderr=err,
                                     creationflags=AS.BELOW_NORMAL)
        self.pid = self.proc.pid
        deadline = time.time() + 120
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"jogo encerrou cedo (exit {self.proc.returncode}); veja game_stderr.log")
            try:
                self.cmd("ping")
                return
            except OSError:
                time.sleep(0.25)
        raise TimeoutError("debug server do EX2 nao respondeu em 120s")


class Game:
    """Navegacao e entrada no EX2 (o equivalente de overlay_sweep.Sweep para o jogo do EX2)."""

    def __init__(self, session, out):
        self.s, self.out = session, Path(out)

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

    def s16(self, a):
        v = AS.le_value(self.s.read_ram(a, 2)[1], 2)
        return v - 0x10000 if v & 0x8000 else v

    def u16(self, a):
        return self.s.read_ram(a, 2)[0]

    def shot(self, name):
        r = self.cmd("screenshot_file", path=str(self.out / f"{name}.png").replace("\\", "/"))
        self.wait(2)
        return r

    # -- navegacao
    def start(self):
        self.s.launch()
        self.cmd("turbo", enabled=1)
        while self.s.frame() < 5200:
            time.sleep(0.2)
        self.cmd("turbo", enabled=0)
        for _ in range(20):                                         # o numero de toques varia (abertura e ranking)
            if self.u8(ADDR_SCENE) == 7:
                break
            self.tap("start", w=90)
        else:
            raise RuntimeError("Mode Select nao alcancado")
        self.wait(60)

    def load_card(self):
        """Option > Memory Card > Data Load > slot 1 > YES: o jogo nao le o save sozinho, e sem ele Kairi, Shadow,
        Garuda e Hayate ficam bloqueados na selecao. Volta ao Mode Select com o cursor em Arcade."""
        for b, w in (("down", 30), ("down", 30), ("cross", 200), ("down", 30), ("down", 30), ("cross", 250),
                     ("cross", 400), ("cross", 400), ("left", 40), ("cross", 900)):
            self.tap(b, w=w)
        self.shot("memory_card")
        if 0xFF not in bytes.fromhex(self.s.read_ram(ADDR_SAVE, 0x20)[1]):
            raise RuntimeError("o save do EX2 nao carregou (ver memory_card.png)")
        for _ in range(4):
            if self.u8(ADDR_SCENE) == 7:
                break
            self.tap("start", w=200)
        else:
            raise RuntimeError("Mode Select nao alcancado depois do Memory Card")
        self.tap("up")
        self.tap("up")

    def game_option(self):
        """DAMAGE em LIGHT e TIME STOP em ON, para as lutas durarem; sai para o Mode Select (cursor em Option)."""
        self.tap("down")
        self.tap("down")
        self.tap("cross", w=200)                                    # Option > Game Option
        self.tap("cross", w=150)
        self.tap("down")
        self.tap("left", w=14)                                      # DAMAGE: MEDIUM -> LIGHT
        self.tap("down")
        self.tap("right", w=14)                                     # TIME STOP: OFF -> ON
        self.wait(40)
        self.shot("game_option")
        self.tap("start", w=200)
        self.tap("start", w=200)
        if self.u8(ADDR_SCENE) != 7:
            raise RuntimeError("Mode Select nao alcancado depois do Option")
        self.s.savestate("save", SLOT_MENU)

    def goto(self, target, side, steps=24):
        """Aperta para o lado (as linhas dao a volta) ate o id sob o cursor ser o desejado."""
        port = side + 1
        for _ in range(3):
            for _ in range(steps):
                if self.u8(ADDR_CURSOR + side) == target:
                    return True
                self.tap("right", f=8, w=16, port=port)
            self.tap("down", f=8, w=16, port=port)
        return False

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
        self.cmd("turbo", enabled=0)
        self.cmd("clear_input")
        self.s.savestate("load", SLOT_MENU)
        self.wait(40)
        if self.u8(ADDR_SCENE) != 7:
            raise RuntimeError("savestate do menu nao voltou ao Mode Select")
        self.tap("up", w=15)                                        # de Option para Versus
        self.tap("cross", w=100)
        self.wait(100)
        self.tap("cross", w=100)                                    # VS BATTLE > Player Select
        self.wait(150)
        self.tap("start", f=6, w=40, port=2)                        # liga o controle 2 (senao o lado 2 e a CPU)
        if not (self.goto(cid, 0) and self.goto(cid, 1)):
            raise RuntimeError(f"cursor nao chegou em 0x{cid:02X}")
        self.tap("cross", f=12, w=60)
        self.tap("cross", f=12, w=60, port=2)
        self.cmd("turbo", enabled=1)
        t0 = time.time()
        while self.u8(ADDR_SCENE) != 1 and time.time() - t0 < 120:
            self.wait(20)
        if self.u8(ADDR_SCENE) != 1:
            raise RuntimeError("a luta nao carregou")
        # a cena vale 1 ja no carregamento. O lado 1 fica numa pose de abertura (no Sagat, 0x317) e so entra na
        # postura de luta, igual a do lado 2 (que ja esta nela), cerca de 500 quadros depois, quando "FIGHT"
        # aparece: so ai o controle responde
        ready = 0
        while time.time() - t0 < 180:
            a1, a2 = (self.u16(FIGHTER[s] + ANIM_OFF + ANIM_AT) for s in (0, 1))
            if self.s16(FIGHTER[0] + 0x12) == START_X and a1 == a2 and self.u8(FIGHTER[0] + 2) == cid:
                ready += 1
                if ready >= 2:
                    break
            else:
                ready = 0
            self.wait(15)
        else:
            raise RuntimeError("a luta nao comecou")
        self.cmd("turbo", enabled=0)
        self.wait(60)
        got = self.u8(FIGHTER[0] + 2), self.u8(FIGHTER[1] + 2)
        if got != (cid, cid):
            raise RuntimeError(f"esperado id 0x{cid:02X} dos dois lados, veio {got}")
        self.shot(f"PL{cid:02X}_luta")
        self.s.savestate("save", SLOT_FIGHT)

    # -- acoes simultaneas nos dois pads (como em Sweep.play)
    def faces(self):
        x1, x2 = (self.s16(a + 0x12) for a in FIGHTER)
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


class Recorder:
    def __init__(self, game):
        self.g = game

    def frame(self):
        return self.g.s.frame()

    def watch_all(self):
        regions = [FIGHTER[0], FIGHTER[0] + ANIM_OFF, FIGHTER[1], FIGHTER[1] + ANIM_OFF]
        for i, a in enumerate(regions):
            self.g.cmd("set_snapshot", slot=i, addr=f"0x{a:08X}")

    def _range(self, addr, length, f0, count):
        r = self.g.cmd("read_frame_ram_range", addr=f"0x{addr:08X}", len=length, frame=f0, count=count)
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
            for key, v in decode_fields(base[k], anim[k]).items():
                rows[key].append(v)
        return rows

    def anim_now(self, side):
        return self.g.u16(FIGHTER[side] + ANIM_OFF + ANIM_AT)


SPECIALS = OS.SPECIALS
SIX = OS.SIX
IDLE = OS.IDLE


def idle_sets(rec):
    """Animacoes de postura de cada lado (a postura alterna entre duas: de volta e parada)."""
    f0 = rec.frame()
    rec.g.wait(150)
    return [set(rec.read(side, f0 + 30, rec.frame())["anim"]) for side in (0, 1)]


def charge_gauge(rec, cid, rounds=60):
    """Estado com a barra do lado 1 cheia (a barra fica toda vermelha: os tres niveis) para especiais e supers
    (SLOT_GAUGE). O lado 1 solta especiais e o lado 2 defende: a barra enche sem tirar a vida de ninguem, ao
    contrario de uma troca de golpes (que derruba um dos dois antes da barra encher). So se salva com os dois de
    volta a postura."""
    g = rec.g
    g.s.savestate("load", SLOT_FIGHT)
    idle = idle_sets(rec)
    saved = 0
    for k in range(rounds):
        a = OS.motion(SPECIALS[k % 3], SIX[(k // 3) % 6])
        g.play((a, 50), ([(4, [], 50 + sum(n for _, _, n in a))], 4))      # lado 2 segura para tras (defende)
        if k < rounds - 6 or k % 3 != 2:
            continue
        g.wait(40)
        g.play(([(4, [], 60)], 40), IDLE)                           # o lado 1 se afasta: os especiais o empurram
        if g.s.read_ram(ADDR_FLAGS, 4)[0] & 0x600:                  # alguem caiu: para
            break
        ids = (g.u8(FIGHTER[0] + 2), g.u8(FIGHTER[1] + 2))
        if rec.anim_now(0) in idle[0] and rec.anim_now(1) in idle[1] and ids == (cid, cid):
            g.s.savestate("save", SLOT_GAUGE)
            saved += 1
    if not saved:
        raise RuntimeError("barra: nenhum momento com os dois parados na postura")
    return saved


def charge_gauge_any(rec, cid, tries=(60, 45, 30)):
    """Com 60 especiais defendidos, alguns lutadores (Ken, Pullum) nao deixam estado aproveitavel: tenta com menos."""
    for k, rounds in enumerate(tries):
        try:
            return charge_gauge(rec, cid, rounds)
        except RuntimeError as exc:
            flags = rec.g.s.read_ram(ADDR_FLAGS, 4)[0] & 0x600
            print(f"  barra com {rounds} especiais: {exc} (nocaute: {bool(flags)})", flush=True)
            if k + 1 == len(tries):
                raise


def drop_dead_throws(clips):
    """Arremessos cuja animacao ja aparece num golpe normal nao agarraram (o botao deu um golpe normal perto)."""
    plain = {a for c in clips if c["grupo"] == "Golpes normais" for a in c["anim"]}
    keep, gone = [], []
    for c in clips:
        if c["grupo"] == "Arremessos" and c["lado"] == 0 and set(c["anim"]) <= plain:
            gone.append(c["nome"])
        else:
            keep.append(c)
    return keep, gone


def run_actions(rec, acts, deadline):
    """Executa o plano e devolve (clips, postura). Igual ao laco de record_moves.record_char."""
    g = rec.g
    slots = {"luta": SLOT_FIGHT, "barra": SLOT_GAUGE}
    clips, rest, base = [], set(), set()
    t0 = time.time()
    for i, act in enumerate(acts):
        if time.time() > deadline:
            print("  tempo esgotado", flush=True)
            break
        named = act["grupo"] in RM.SPECIAL_GROUPS
        for attempt in range(3 if named else 1):
            g.s.savestate("load", slots[act["estado"]])
            g.wait(6)
            f0 = rec.frame()
            p2 = (act["p2"], 4) if act["p2"] else IDLE
            g.play((act["passos"], act["espera"]), p2)
            f1 = rec.frame()
            got = []
            for side in (0, 1):
                if ("p1", "p2")[side] not in act["olhar"]:
                    continue
                rows = rec.read(side, f0, f1)
                if act["chave"] == "parado":
                    rest = {max(set(rows["anim"]), key=rows["anim"].count)}
                rows = RM.trim(rows, rest, act["chave"] == "parado")
                if side == 1:
                    rows = RM.trim_start(rows, rest)
                if not rows["anim"] or (side == 1 and set(rows["anim"]) <= rest):
                    continue
                got.append({"chave": act["chave"] + ("" if side == 0 else "_p2"), "nome": RM.side_label(act, side),
                            "grupo": act["grupo"] if side == 0 else "Defesa e dano", "lado": side,
                            "comando": act["comando"], **rows})
            if not named or {a for c in got if c["lado"] == 0 for a in c["anim"]} - rest - base:
                break
            if attempt < 2:
                print(f"  {act['nome']}: nada novo, tentando de novo", flush=True)
        clips += got
        for c in got:
            if c["grupo"] in RM.NAMED_BASE:
                base |= set(c["anim"]) - rest
        if i % 10 == 9:
            print(f"  {i + 1}/{len(acts)} ações, {time.time() - t0:.0f} s", flush=True)
    # a postura e a volta a ela (a animacao entre o fim de um golpe e a postura) nao contam como golpe
    back = [c["anim"] for c in clips if c["chave"] == "longe_LP"]
    if back:
        seq = [a for i, a in enumerate(back[0]) if not i or back[0][i - 1] != a]
        rest |= set(seq[-2:])
    return clips, rest


def fresh_start(rows, seen, lead):
    """Comeca `lead` quadros antes da primeira animacao que ainda nao apareceu em nenhum clip (o inicio da pose de
    vitoria ou da queda do nocaute, sem o golpe que derrubou); None se nao ha animacao nova."""
    idx = next((i for i, a in enumerate(rows["anim"]) if a not in seen), None)
    if idx is None:
        return None
    start = max(0, idx - lead)
    return {k: v[start:] for k, v in rows.items()}


def tail_start(rows, rest, lead):
    """Comeca `lead` quadros antes da ultima animacao que nao e postura: a pose que fica ate o fim (vitoria ou
    corpo no chao). Serve quando a animacao do nocaute ja apareceu antes (o corpo no chao e o mesmo de um arremesso)."""
    anim = rows["anim"]
    end = len(anim)
    while end > 1 and anim[end - 1] in rest:
        end -= 1
    start = end - 1
    while start > 0 and anim[start - 1] == anim[end - 1]:
        start -= 1
    start = max(0, start - lead)
    return {k: v[start:] for k, v in rows.items()}


def cap_tail(rows, limit):
    """Pose de vitoria e nocaute ficam repetindo ate o fim: guarda no maximo `limit` quadros da ultima animacao."""
    n = len(rows["anim"])
    if not n:
        return rows
    last = rows["anim"][-1]
    run = 0
    while run < n and rows["anim"][n - 1 - run] == last:
        run += 1
    end = n - max(0, run - limit)
    return {k: v[:end] for k, v in rows.items()}


def end_of_fight(rec, valid, rest, seen):
    """Fim de round e da luta: o lado 1 ataca ate decidir; grava a vitoria e o nocaute de cada um. O estado da
    partida (0x801E669C) liga 0x200 no fim do round e 0x400 no fim da luta."""
    g = rec.g
    clips = []
    g.s.savestate("load", SLOT_GAUGE)
    g.wait(6)
    for stage, flag in (("round", 0x200), ("luta", 0x400)):
        if stage == "luta":                                         # espera o round seguinte comecar
            for _ in range(30):
                if not g.s.read_ram(ADDR_FLAGS, 4)[0] & 0x600:
                    break
                g.wait(60)
            g.wait(120)
        fl = 0
        for k in range(200):
            a = ([(6, [], 14)] + OS.motion(SPECIALS[k % 3], SIX[(k // 3) % 6]), 30)
            g.play(a, IDLE)
            fl = g.s.read_ram(ADDR_FLAGS, 4)[0]
            if fl & flag:
                break
        else:
            print(f"  fim de {stage}: nao decidiu em 200 golpes", flush=True)
            break
        g.cmd("input_route_stop")                                   # a rota repete sozinha depois do fim
        g.cmd("input_route_clear")
        decisive = bool(fl & 0x400)
        name = "luta" if decisive else "round"
        f0 = rec.frame()
        g.wait(520)
        for side, label, lead in ((0, "Vitória da luta" if decisive else "Vitória do round", 4),
                                  (1, "Nocaute (último round)" if decisive else "Nocaute", 60)):
            rows = RM.cut(rec.read(side, f0 - 60, rec.frame()), valid)
            if rows:
                # o vencedor comeca na pose nova; o derrotado, na queda que leva ao corpo no chao
                rows = (fresh_start(rows, seen | rest, lead) if side == 0 else None) or tail_start(rows, rest, lead)
            if rows:
                rows = cap_tail(RM.trim(rows, rest), 90)
                clips.append({"chave": f"fim_{name}{side}", "nome": label, "grupo": "Fim de round", "lado": side,
                              "comando": None, **rows})
        if decisive:
            break
    return clips


def record_char(rec, cid, deadline, lists, valid):
    g = rec.g
    acts, skipped = EM.plan(lists[cid])
    rec.watch_all()
    g.enter_versus(cid)
    g.cmd("turbo", enabled=1)
    print(f"  barra: {charge_gauge_any(rec, cid)} estados com os dois parados", flush=True)
    clips, rest = run_actions(rec, acts, deadline)
    seen = {a for c in clips for a in c["anim"]}
    clips += end_of_fight(rec, valid, rest, seen)
    g.cmd("turbo", enabled=0)
    return clips, rest, skipped


def anim_sequence(anims):
    """Ids da animacao sem repeticao seguida: a ordem em que aparecem, sem depender do tempo de cada uma."""
    return [a for i, a in enumerate(anims) if not i or anims[i - 1] != a]


def contains(big, small):
    """`small` aparece inteira e em sequencia dentro de `big` (so sobra animacao no comeco ou no fim)."""
    n = len(small)
    return n > 0 and any(big[i:i + n] == small for i in range(len(big) - n + 1))


def compare_with_alpha_map(clips, inherited, rest=()):
    """Confere a gravacao contra as acoes que o alpha_map (etapa 1) previu para o lutador do EX2.

    `inherited` = clips de local/model_view2/alpha_map/PLxx.json (ids do alpha trocados pelos do EX2). Casa por
    (chave, lado). Resultado, com as chaves de cada acao:
      iguais       mesma sequencia de ids da animacao (a postura fica de fora)
      so_bordas    uma sequencia contem a outra: so sobra uma animacao no comeco ou no fim (a volta a postura)
      mesmos_ids   mesmo conjunto de ids, em outra ordem
      diferentes   [{chave, previsto, gravado}] ids que nao batem (poses de vitoria e nocaute sao sorteadas)
      ausentes     acoes de base (movimentos, normais, arremessos, defesa) previstas e nao gravadas
      sem_chave    golpes do lutador (cmdN e uniN do alpha): a chave depende da ordem do plano de cada jogo, e a
                   comparacao desses fica por nome, a olho
    """
    rest = set(rest)
    got = {(c["chave"], c["lado"]): c for c in clips}
    out = {"iguais": [], "so_bordas": [], "mesmos_ids": [], "diferentes": [], "ausentes": [], "sem_chave": []}
    for c in inherited:
        key = (c["chave"], c["lado"])
        mine = got.get(key)
        if mine is None:
            out["sem_chave" if c["chave"].startswith(("cmd", "uni")) else "ausentes"].append(c["chave"])
            continue
        want = anim_sequence([a for a in c["anim"] if a not in rest])
        have = anim_sequence([a for a in mine["anim"] if a not in rest])
        if want == have:
            out["iguais"].append(c["chave"])
        elif contains(have, want) or contains(want, have):
            out["so_bordas"].append(c["chave"])
        elif set(want) == set(have):
            out["mesmos_ids"].append(c["chave"])
        else:
            out["diferentes"].append({"chave": c["chave"], "previsto": want, "gravado": have})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chars", default="16", help="ids do EX2 em hexadecimal separados por virgula")
    ap.add_argument("--minutes", type=float, default=25, help="limite por lutador")
    ap.add_argument("--card", help="memory card do EX2 com tudo liberado (copiado; o original nao e tocado)")
    ap.add_argument("--bios")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--compare-only", action="store_true",
                    help="nao abre o jogo: so confere local/model_view2/clips/PLxx.json contra o alpha_map")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    chars = [int(c, 16) for c in args.chars.split(",") if c.strip()]
    evidence = EVIDENCE / time.strftime("%Y%m%d-%H%M%S")
    evidence.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.compare_only:
        for cid in chars:
            name = f"PL{cid:02X}"
            data = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
            inherited = json.loads((AM.OUT / f"{name}.json").read_text(encoding="utf-8"))["clips"]
            cmp = compare_with_alpha_map(data["clips"], inherited, data["postura"])
            (evidence / f"{name}_conferencia_alpha_map.json").write_text(json.dumps(cmp, indent=1, ensure_ascii=False),
                                                                         encoding="utf-8")
            print(name, {k: len(v) for k, v in cmp.items()}, flush=True)
            for d in cmp["diferentes"]:
                print("  diferente:", d["chave"], d["previsto"], "->", d["gravado"], flush=True)
        return 0
    dx = AM.Disc(AM.DISC_X)
    lists = EM.decode_movelists(dx.read(EM.OVL_FILE))
    common = X.decode_common(dx.read("PL2/BAS.PAC"))
    session = Ex2Session(evidence, args.port, Path(args.card) if args.card else None,
                         Path(args.bios) if args.bios else None)
    game = Game(session, evidence)
    rec = Recorder(game)
    summary = {}
    try:
        game.start()
        game.load_card()
        game.game_option()
        for cid in chars:
            name = f"PL{cid:02X}"
            print(f"{name}", flush=True)
            t = time.time()
            try:
                valid = {a["id"] for a in X.decode_anims(dx.read(X.pac_path(cid))) + common}
                clips, rest, skipped = record_char(rec, cid, t + args.minutes * 60, lists, valid)
            except Exception as exc:  # noqa: BLE001 - registra e segue para o proximo lutador
                print(f"  FALHOU: {exc!r}", flush=True)
                print(traceback.format_exc(), flush=True)
                summary[name] = {"erro": repr(exc)}
                continue
            raw = evidence / f"{name}_bruto.json"
            raw.write_text(json.dumps({"postura": sorted(rest), "clips": clips, "sem_comando": skipped},
                                      separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
            clips, gone = RM.drop_repeats(clips, rest)
            clips, dead = drop_dead_throws(clips)
            gone = sorted(set(gone) | set(dead))
            data = {"lutador": cid, "versao": 1, "postura": sorted(rest), "descartados": gone, "clips": clips}
            (OUT / f"{name}.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
            anims = sorted({a for c in clips for a in c["anim"]})
            summary[name] = {"clips": len(clips), "animacoes": len(anims), "descartados": gone,
                             "sem_comando": skipped, "segundos": round(time.time() - t)}
            mapped = AM.OUT / f"{name}.json"
            if mapped.exists():                                     # lutador que o alpha_map (etapa 1) previu
                inherited = json.loads(mapped.read_text(encoding="utf-8"))["clips"]
                cmp = compare_with_alpha_map(clips, inherited, rest)
                (evidence / f"{name}_conferencia_alpha_map.json").write_text(
                    json.dumps(cmp, indent=1, ensure_ascii=False), encoding="utf-8")
                summary[name]["conferencia_alpha_map"] = {k: len(v) for k, v in cmp.items()}
                print("  conferência com o alpha_map:", summary[name]["conferencia_alpha_map"], flush=True)
            print(f"  {len(clips)} gravações, {len(anims)} animações distintas, {time.time() - t:.0f} s", flush=True)
    finally:
        session.shutdown()
        (evidence / "resumo.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

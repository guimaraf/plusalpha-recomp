#!/usr/bin/env python3
"""Robo de teste do Extra Characters: entra no Versus 2P, executa um roteiro e grava o que aconteceu.

Abre o jogo oculto no monitor 1 (overlay_sweep.Sweep / auto_session.Session), entra no Versus offline com os
dois lados humanos (variantes pelo Select), salva o savestate "luta" e o "barra" (as duas barras cheias,
escritas na RAM) e executa os passos do roteiro. Por quadro e dos dois lados grava animacao, quadro, modo,
estado, subestado, x, y, vida e barra; tira fotos; e no fim escreve resumo.json.

  python tools/xc_probe.py --build-dir <build> --p1 01H --p2 0C --out <pasta> --moves --mosaic
  python tools/xc_probe.py --build-dir ... --p1 0CS --p2 01 --out <pasta> --script roteiro.json [--keep-open]
  python tools/xc_probe.py --mosaic --out <pasta>             (so refaz o contato a partir das fotos)

Lutadores: id hexadecimal (00..19); "01H" = Hayate, "08B" = Blanka, "00K" = Kairi do EX2, "0CS" = Sagat, "19E" = Evil Sakura (Select na celula);
":1", ":2", ":3" escolhe a roupa ("01H:2").

Roteiro: lista JSON de passos {"nome", "estado": "luta"|"barra", "p1": [[direcao numpad, [botoes], quadros], ...],
"p2": [...], "dist": 120, "quadros": 150, "fotos": [10, 30], "olhar": ["p1", "p2"]}. As direcoes sao dadas
olhando para a direita e espelhadas pelo lado. Botoes: LP MP HP LK MK HK (ou os do controle; no controle 2,
HP e HK sao traduzidos para R1 e R2). "quadros" e
"fotos" contam a partir do primeiro quadro de entrada.

Memory card: copia de saves/card1AllUnlock.mcd em <pasta>/memcard. O jogo e fechado no fim (salvo com
--keep-open); so o processo aberto por este script e encerrado.
"""
import argparse
import ctypes
import json
import re
import struct
import subprocess
import sys
import threading
import time
import traceback
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import auto_session as AS  # noqa: E402
import bloco_b_collector as BC  # noqa: E402
import overlay_sweep as OS  # noqa: E402

FIGHTER = 0x801D4EA0
STEP = 0x1528
GAUGE_FULL = 0x96
SIDES = ("p1", "p2")

# Variantes pelo Select (extra_characters.c). O contador de um lutador nao existe na build sem o mod dele.
VARIANTS = {"01H": {"nome": "Hayate", "slot": 0x01, "contador": "hayate.selected"},
            "08B": {"nome": "Blanka", "slot": 0x08, "contador": "blanka.selected"},
            "00K": {"nome": "Kairi (EX2)", "slot": 0x00, "contador": "kairi.selected"},
            "0CS": {"nome": "Sagat", "slot": 0x0C, "contador": "sagat.selected"},
            "19E": {"nome": "Evil Sakura", "slot": 0x19, "contador": "evil_sakura.selected"}}
# roupa -> botao de confirmacao (conferido no jogo pelo byte +3: fraco = 0, medio = 1, forte = 2; X = fraco)
COSTUME_BUTTON = ({1: "square", 2: "triangle", 3: "l1"}, {1: "square", 2: "triangle", 3: "r1"})
# O controle 2 do card usado tem outra configuracao: HP = R1 e HK = R2 (L1 e L2 nao fazem nada).
P2_BUTTONS = {"HP": "r1", "HK": "r2"}

# Campos por lado: nome -> (deslocamento, formato struct)
FIELDS = {"id": (0x2, "B"), "x": (0x12, "h"), "y": (0x16, "h"), "anim": (0x1D6, "H"), "quadro": (0x1DA, "h"),
          "modo": (0x1512, "B"), "vida": (0x1514, "B"), "barra": (0x1515, "B"), "estado": (0x1517, "B"),
          "subestado": (0x1518, "B")}
# As 4 regioes de 128 bytes do anel por quadro. A primeira cobre o modo/vida/barra/estado do lado 1 e o
# id/x/y do lado 2 (que comeca em +0x1528). O modo/vida/barra/estado do lado 2 vem do rastro de escritas.
REGIONS = (FIGHTER + 0x1510, FIGHTER + 0x1D0, FIGHTER + STEP + 0x1D0, FIGHTER)
REGION_LEN = 0x80
P2_STATE = (FIGHTER + STEP + 0x1510, 0x10)
# A porta 2 so existe enquanto houver um `press`: sem ele o jogo a ve desconectada e a primeira entrada se
# perde. Por isso ela fica sempre segurada (parada ou no comando do passo) por muitos quadros.
HOLD = 1_000_000


# ---------------------------------------------------------------- logica pura

def pad_word(side, d, buttons, face):
    """Palavra do controle do lado (0 ou 1) para uma direcao do numpad + botoes."""
    if side:
        buttons = [P2_BUTTONS.get(b, b) for b in buttons]
    return OS.word(d, buttons, face)


def parse_spec(text):
    """'01H:2' -> {"key": "01H", "id": 1, "variant": {...}, "costume": 2}."""
    m = re.fullmatch(r"\s*([0-9A-Za-z]+?)(?::([1-3]))?\s*", str(text))
    if not m:
        raise ValueError(f"lutador invalido: {text!r} (ex.: 0C, 01H, 08B, 0CS, 19E, 01H:2)")
    key = m.group(1).upper()
    costume = int(m.group(2)) if m.group(2) else None
    if key in VARIANTS:
        return {"key": key, "id": VARIANTS[key]["slot"], "variant": VARIANTS[key], "costume": costume}
    if not re.fullmatch(r"[0-9A-F]{1,2}", key) or int(key, 16) > 0x19:
        raise ValueError(f"lutador desconhecido: {text!r} (use 00..19, 01H, 08B, 0CS ou 19E)")
    return {"key": key.zfill(2), "id": int(key, 16), "variant": None, "costume": costume}


def _inputs(value, where):
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{where}: deve ser lista")
    out = []
    for item in value:
        if not (isinstance(item, list) and len(item) == 3):
            raise ValueError(f"{where}: cada item e [direcao, [botoes], quadros]")
        d, buttons, n = item
        if d not in OS.DIRS or not isinstance(buttons, list) or not isinstance(n, int) or n <= 0:
            raise ValueError(f"{where}: item invalido {item!r}")
        AS.button_mask([OS.BTN.get(b, b) for b in buttons])
        out.append((d, list(buttons), n))
    return out


def normalize_script(script):
    """Valida o roteiro e preenche os padroes."""
    if not isinstance(script, list) or not script:
        raise ValueError("o roteiro e uma lista nao vazia de passos")
    out, names = [], set()
    for i, raw in enumerate(script):
        where = f"passo {i}"
        if not isinstance(raw, dict) or not raw.get("nome"):
            raise ValueError(f"{where}: sem nome")
        unknown = set(raw) - {"nome", "estado", "p1", "p2", "dist", "quadros", "fotos", "olhar"}
        if unknown:
            raise ValueError(f"{where}: chaves desconhecidas {sorted(unknown)}")
        name = str(raw["nome"])
        if name in names:
            raise ValueError(f"{where}: nome repetido {name!r}")
        names.add(name)
        state = raw.get("estado", "luta")
        if state not in ("luta", "barra"):
            raise ValueError(f"{where}: estado deve ser luta ou barra")
        p1, p2 = _inputs(raw.get("p1"), where + " p1"), _inputs(raw.get("p2"), where + " p2")
        length = max(sum(n for _, _, n in p1), sum(n for _, _, n in p2))
        frames = raw.get("quadros", length + 60)
        shots = raw.get("fotos", [])
        look = raw.get("olhar", list(SIDES))
        dist = raw.get("dist")
        if not isinstance(frames, int) or frames <= 0:
            raise ValueError(f"{where}: quadros deve ser inteiro positivo")
        if not all(isinstance(f, int) and 0 <= f for f in shots):
            raise ValueError(f"{where}: fotos deve ser lista de quadros")
        if not look or not set(look) <= set(SIDES):
            raise ValueError(f"{where}: olhar so aceita p1/p2")
        if dist is not None and (not isinstance(dist, int) or not 0 <= dist <= 2000):
            raise ValueError(f"{where}: dist fora de 0..2000")
        frames = max([frames, length + 1] + [f + 1 for f in shots])
        out.append({"nome": name, "estado": state, "p1": p1, "p2": p2, "dist": dist, "quadros": frames,
                    "fotos": sorted(set(shots)), "olhar": list(look)})
    return out


def moves_script():
    """Roteiro do modo --moves: movimentos, 18 normais, arremessos e os comandos do Hayate."""
    near, mid = 160, 210        # o jogo afasta quem estiver mais perto que o minimo (dist 0 espalha demais)
    steps = []

    def add(name, p1, frames, shots, state="luta", p2=None, dist=None):
        s = {"nome": name, "estado": state, "p1": [list(x) for x in p1], "quadros": frames, "fotos": shots}
        if p2:
            s["p2"] = [list(x) for x in p2]
        if dist is not None:
            s["dist"] = dist
        steps.append(s)

    add("parado", [(5, [], 4)], 90, [5, 30, 60])
    add("andar_frente", [(6, [], 60)], 80, [10, 30, 50])
    add("andar_tras", [(4, [], 60)], 80, [10, 30, 50])
    add("agachar", [(2, [], 50)], 80, [5, 20, 45])
    for d, name in ((8, "pulo"), (9, "pulo_frente"), (7, "pulo_tras")):
        add(name, [(d, [], 6)], 80, [10, 24, 40])
    buttons = ("LP", "MP", "HP", "LK", "MK", "HK")
    for b in buttons:
        add(f"pe_{b}", [(5, [b], 4), (5, [], 2)], 60, [6, 12, 22], dist=mid)
    for b in buttons:
        add(f"agachado_{b}", [(2, [], 3), (2, [b], 4), (5, [], 2)], 60, [9, 15, 25], dist=mid)
    for b in buttons:
        add(f"ar_{b}", [(8, [], 5), (5, [], 12), (5, [b], 4), (5, [], 2)], 80, [22, 28, 38], dist=mid)
    for d in (6, 4):
        for b in ("MP", "HP", "MK", "HK"):
            add(f"arremesso_{d}{b}", [(d, [], 2), (d, [b], 4), (5, [], 2)], 150, [10, 35, 70], dist=near)
    add("arremesso_ar_2MP", [(8, [], 5), (5, [], 10), (2, ["MP"], 4), (5, [], 2)], 130, [22, 40, 65],
        p2=[(8, [], 5)], dist=near)
    add("cmd_6HP", [(6, [], 1), (6, ["HP"], 4), (5, [], 2)], 90, [8, 18, 32], dist=mid)

    def special(name, ds, btns, frames, offsets, dist=None, p2=None, air=False):
        lead = [(8, [], 4), (5, [], 8)] if air else []
        seq = lead + OS.motion(ds, btns, 2 if air or len(ds) > 3 else 3, 4)
        press = sum(n for _, _, n in seq[:next(i for i, x in enumerate(seq) if x[1])])     # quadro do botao
        add(name, seq, frames, [press + o for o in offsets], "barra", p2=p2, dist=dist)

    for s in ("LP", "MP", "HP"):
        special(f"236{s}", (2, 3, 6), [s], 130, (8, 24, 48))
    for s in ("LK", "MK", "HK"):
        special(f"236{s}", (2, 3, 6), [s], 130, (8, 24, 48))
    for s in ("LP", "MP", "HP"):
        special(f"623{s}", (6, 2, 3), [s], 130, (8, 20, 40), dist=near)
    for s in ("LP", "MP", "HP"):
        special(f"421{s}_contra", (4, 2, 1), [s], 150, (8, 24, 48), dist=near, p2=[(5, [], 14), (5, ["HP"], 4)])
    special("236236P", (2, 3, 6, 2, 3, 6), ["HP"], 260, (20, 60, 120), dist=300)
    special("236236K", (2, 3, 6, 2, 3, 6), ["HK"], 260, (20, 60, 120), dist=300)
    special("ar_214214P", (2, 1, 4, 2, 1, 4), ["HP"], 260, (15, 45, 100), air=True)
    special("ar_214214PPP", (2, 1, 4, 2, 1, 4), ["LP", "MP", "HP"], 260, (15, 45, 100), air=True)
    return steps


def decode_fields(blocks, side):
    """Campos de um lado a partir das regioes do anel: {endereco_base: bytes}. Campo sem regiao fica de fora."""
    out = {}
    for name, (off, fmt) in FIELDS.items():
        addr, size = FIGHTER + side * STEP + off, struct.calcsize(fmt)
        for base, data in blocks.items():
            if data is not None and base <= addr and addr + size <= base + len(data):
                out[name] = struct.unpack_from("<" + fmt, data, addr - base)[0]
                break
    return out


def replay_writes(initial, base, writes, frames):
    """Reconstroi um bloco quadro a quadro. writes: [(seq, frame, endereco_fisico, valor, largura)].
    Devolve um bytes por quadro de `frames` (estado no fim do quadro)."""
    block, out = bytearray(initial), []
    writes = sorted(writes)
    i = 0
    phys = base & 0x1FFFFFFF
    for f in frames:
        while i < len(writes) and writes[i][1] <= f:
            _seq, _f, addr, value, width = writes[i]
            for k in range(width):
                off = (addr & 0x1FFFFFFF) - phys + k
                if 0 <= off < len(block):
                    block[off] = (value >> (8 * k)) & 0xFF
            i += 1
        out.append(bytes(block))
    return out


def anim_sequence(rows):
    """[[quadro_relativo, id_hex], ...] so com as trocas de animacao."""
    out, last = [], None
    for i, r in enumerate(rows):
        a = r.get("anim")
        if a is not None and a != last:
            out.append([i, f"0x{a:03X}"])
            last = a
    return out


def damage_events(rows):
    """Quedas de vida do lado: [[quadro_relativo, dano], ...]."""
    out, last = [], None
    for i, r in enumerate(rows):
        v = r.get("vida")
        if v is None:
            continue
        if last is not None and v < last:
            out.append([i, last - v])
        last = v
    return out


def summarize_step(step, rows):
    """rows: {"p1": [dict por quadro], "p2": [...]}."""
    out = {}
    for side in SIDES:
        r = rows[side]
        hits = damage_events(r)
        entry = {"vida_tirada": sum(h[1] for h in hits), "golpes_recebidos": len(hits), "danos": hits,
                 "quadros_do_combo": hits[-1][0] - hits[0][0] if hits else 0}
        for key in ("vida", "barra", "x", "y"):
            vals = [x[key] for x in r if key in x]
            entry[key] = [vals[0], vals[-1]] if vals else None
        ys = [x["y"] for x in r if "y" in x]
        entry["y_minimo"] = min(ys) if ys else None
        if side in step["olhar"]:
            entry["animacoes"] = anim_sequence(r)
        out[side] = entry
    tail = [(rows["p1"][i].get("anim"), rows["p1"][i].get("quadro"), rows["p2"][i].get("anim"),
             rows["p2"][i].get("quadro")) for i in range(max(0, len(rows["p1"]) - 90), len(rows["p1"]))]
    out["animacao_congelada"] = len(tail) >= 90 and len(set(tail)) == 1
    return out


def safe_name(text):
    return re.sub(r"[^0-9A-Za-z_+-]+", "_", text)[:40]


# ---------------------------------------------------------------- mosaico

def make_mosaic(out, per_page=16):
    """Contato legendado das fotos de <out> (resumo.json): mosaico.png e mosaico_NN.png (16 passos por pagina)."""
    from PIL import Image, ImageDraw, ImageFont
    out = Path(out)
    data = json.loads((out / "resumo.json").read_text(encoding="utf-8"))
    steps = [s for s in data["passos"] if s.get("fotos")]
    if not steps:
        return []
    try:
        font = ImageFont.load_default(size=13)
    except TypeError:
        font = ImageFont.load_default()
    tw, th, bar = 256, 192, 32
    shots = max(3, max(len(s["fotos"]) for s in steps))

    def cell(s):
        img = Image.new("RGB", (tw * shots + 6, th + bar), (60, 60, 60))
        draw = ImageDraw.Draw(img)
        p1, p2 = (s.get("resultado", {}).get(k, {}) for k in SIDES)
        anims = " ".join(a for _, a in p1.get("animacoes", [])[:7])
        draw.text((4, 1), f"{s['indice']:02d} {s['nome']} [{s['estado']}]  dano em P2: {p2.get('vida_tirada', '?')} "
                          f"({p2.get('golpes_recebidos', '?')} golpes)  dano em P1: {p1.get('vida_tirada', '?')}",
                  fill=(255, 255, 0), font=font)
        draw.text((4, 16), f"P1 anim: {anims}", fill=(220, 220, 220), font=font)
        for k, shot in enumerate(s["fotos"]):
            path = out / shot["arquivo"]
            if path.is_file():
                with Image.open(path) as im:
                    img.paste(im.convert("RGB").resize((tw, th)), (k * tw, bar))
                draw.text((k * tw + 4, bar + 2), f"q{shot['quadro']}", fill=(0, 255, 0), font=font)
        return img

    cells = [cell(s) for s in steps]
    cw, ch = cells[0].size

    def sheet(items, name):
        rows = (len(items) + 1) // 2
        img = Image.new("RGB", (cw * 2, ch * rows), (0, 0, 0))
        for i, c in enumerate(items):
            img.paste(c, ((i % 2) * cw, (i // 2) * ch))
        img.save(out / name)
        return out / name

    for old in out.glob("mosaico*.png"):
        old.unlink()
    made = [sheet(cells, "mosaico.png")]
    if len(cells) > per_page:
        made += [sheet(cells[i:i + per_page], f"mosaico_{i // per_page + 1:02d}.png")
                 for i in range(0, len(cells), per_page)]
    return made


# ---------------------------------------------------------------- jogo

def listening_pids(port):
    """PIDs que escutam na porta TCP (IPv4), pela tabela do Windows; nao abre conexao nenhuma."""
    from ctypes import wintypes as w
    api = ctypes.WinDLL("iphlpapi")
    size = w.DWORD(0)
    api.GetExtendedTcpTable(None, ctypes.byref(size), False, 2, 3, 0)     # AF_INET, TABLE_OWNER_PID_LISTENER
    for _ in range(4):
        buf = ctypes.create_string_buffer(size.value + 4096)
        size = w.DWORD(len(buf))
        rc = api.GetExtendedTcpTable(buf, ctypes.byref(size), False, 2, 3, 0)
        if rc == 0:
            break
        if rc != 122:                                                      # ERROR_INSUFFICIENT_BUFFER
            raise OSError(f"GetExtendedTcpTable: {rc}")
    else:
        raise OSError("tabela TCP instavel")
    count = struct.unpack_from("<I", buf, 0)[0]
    rows = (struct.unpack_from("<6I", buf, 4 + 24 * i) for i in range(count))
    return {pid for _state, _addr, lport, _raddr, _rport, pid in rows
            if ((lport & 0xFF) << 8 | (lport >> 8) & 0xFF) == port}


def guard_commands(session):
    """Todo comando (inclusive o quit) so sai se quem escuta a porta for o processo que a sessao abriu."""
    send = session.cmd

    def cmd(name, **kw):
        proc = session.proc
        if proc is None or proc.poll() is not None:
            raise ConnectionError(f"'{name}' nao enviado: o jogo deste script nao esta rodando")
        owners = listening_pids(session.port)
        if not owners:
            raise ConnectionError(f"'{name}' nao enviado: nada escuta a porta {session.port}")
        if owners != {proc.pid}:
            raise RuntimeError(f"'{name}' nao enviado: a porta {session.port} e de outro processo "
                               f"(PIDs {sorted(owners)}, o meu e {proc.pid})")
        return send(name, **kw)

    session.cmd = cmd

def kill_on_exit_job(pid):
    """Job do Windows com KILL_ON_JOB_CLOSE: se este script morrer de qualquer jeito, o jogo que ele abriu
    morre junto. Devolve o handle (manter vivo) ou None."""
    from ctypes import wintypes as w

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", w.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", w.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("Basic", Basic), ("IoInfo", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.OpenProcess.restype = w.HANDLE
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.CloseHandle.argtypes = [w.HANDLE]
    job = k.CreateJobObjectW(None, None)
    info = Extended()
    info.Basic.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    proc = k.OpenProcess(0x0101, False, pid)   # TERMINATE | SET_QUOTA
    ok = (job and proc and k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
          and k.AssignProcessToJobObject(job, proc))
    if proc:
        k.CloseHandle(proc)
    return job if ok else None


class Probe(OS.Sweep):
    def __init__(self, build, out, port, keep_open=False):
        super().__init__(build, out, port)
        guard_commands(self.s)
        self.keep_open = keep_open
        self.job = None

    def guard_process(self):
        """Liga o jogo ao job assim que o processo existir (o launch so volta depois do TCP responder)."""
        def watch():
            end = time.time() + 60
            while time.time() < end:
                if self.s.proc is not None:
                    try:
                        self.job = kill_on_exit_job(self.s.proc.pid)
                    except OSError:
                        pass
                    return
                time.sleep(0.02)
        if not self.keep_open:
            threading.Thread(target=watch, daemon=True).start()

    def write(self, addr, data):
        for k, b in enumerate(data):
            r = self.cmd("write_ram", addr=f"0x{addr + k:08X}", val=f"0x{b:02X}")
            if not r.get("ok"):
                raise RuntimeError(f"write_ram: {r}")

    def field(self, side, name):
        off, fmt = FIELDS[name]
        size = struct.calcsize(fmt)
        raw = bytes.fromhex(self.cmd("read_ram", addr=f"0x{FIGHTER + side * STEP + off:08X}", len=size)["hex"])
        return struct.unpack("<" + fmt, raw)[0]

    def counters(self):
        return {c["name"]: c["count"] for c in self.cmd("mod_counters").get("counters", [])}

    def arm(self):
        for i, a in enumerate(REGIONS):
            self.cmd("set_snapshot", slot=i, addr=f"0x{a:08X}")
        self.cmd("wtrace_disarm_all")
        base, n = P2_STATE
        r = self.cmd("wtrace_arm", lo=f"0x{base:08X}", hi=f"0x{base + n:08X}")
        if not r.get("ok"):
            raise RuntimeError(f"wtrace_arm: {r}")

    def enter(self, specs):
        """Versus com um lutador (ou variante, ou roupa) por lado; salva o estado 'luta'."""
        self.cmd("turbo", enabled=0)
        self.cmd("clear_input")
        self.s.savestate("load", OS.SLOT_MENU)
        self.wait(40)
        before = self.counters()
        self.tap("r2", port=2)
        for _ in range(3):
            self.tap("up")
        self.tap("cross", w=400)
        for spec, home, port in zip(specs, (OS.P1_HOME, OS.P2_HOME), (1, 2)):
            cid, variant = spec["id"], spec["variant"]
            extra = cid in OS.EXTRAS
            cell = OS.EXTRAS[cid] if extra else OS.CELLS[cid]
            d = (cell[1] - home[1]) % 8
            for b in (["right"] * d if d <= 4 else ["left"] * (8 - d)) + ["down"] * (cell[0] - 1):
                self.tap(b, f=10, w=20, port=port)
            button = COSTUME_BUTTON[port - 1][spec["costume"]] if spec["costume"] else "cross"
            if variant:
                kw = {"port": 2} if port == 2 else {}
                self.cmd("press", buttons=AS.buttons_word(["select"]), frames=60, **kw)
                self.wait(70)
            names = ("select", button) if variant or extra else (button,)
            self.tap(*names, f=14, w=40, port=port)
        self.tap("cross", w=100)
        self.tap("cross", f=12, w=100, port=2)
        self.tap("cross", w=200)
        self.shot("versus_antes_da_luta")
        self.cmd("turbo", enabled=1)
        for _ in range(60):
            if self.u8(BC.ADDR_SCENE) == 1:
                break
            self.wait(20)
        self.wait(380)
        self.cmd("turbo", enabled=0)
        self.wait(120)
        got = (self.u8(BC.ADDR_P1_ID), self.u8(BC.ADDR_P2_ID))
        scene = self.u8(BC.ADDR_SCENE)
        after = self.counters()
        wanted = {}
        for spec in specs:
            if spec["variant"]:
                name = spec["variant"]["contador"]
                wanted[name] = wanted.get(name, 0) + 1
        self.shot("luta_inicio")
        if scene != 1 or got != (specs[0]["id"], specs[1]["id"]):
            raise RuntimeError(f"a luta nao comecou: cena {scene}, ids {got}; contadores {after}")
        missing = [n for n, c in wanted.items() if after.get(n, 0) - before.get(n, 0) < c]
        if missing:
            raise RuntimeError(f"variante nao entrou (contador {missing} nao subiu): {after}")
        info = {"ids": list(got), "roupas": [self.u8(FIGHTER + i * STEP + 3) + 1 for i in (0, 1)]}
        for i, spec in enumerate(specs):
            if spec["costume"] and info["roupas"][i] != spec["costume"]:
                print(f"AVISO: P{i + 1} pediu a roupa {spec['costume']} e veio a {info['roupas'][i]}", flush=True)
        self.s.savestate("save", OS.SLOT_FIGHT)
        return info

    def save_gauge(self):
        self.s.savestate("load", OS.SLOT_FIGHT)
        self.wait(6)
        for side in (0, 1):
            self.write(FIGHTER + side * STEP + FIELDS["barra"][0], bytes([GAUGE_FULL]))
        self.wait(30)
        got = [self.field(i, "barra") for i in (0, 1)]
        if got != [GAUGE_FULL] * 2:
            raise RuntimeError(f"a barra escrita nao se manteve: {got}")
        self.shot("estado_barra")
        self.s.savestate("save", OS.SLOT_GAUGE)

    def set_distance(self, dist):
        x1, x2 = self.field(0, "x"), self.field(1, "x")
        mid = (x1 + x2) // 2
        sign = 1 if x1 <= x2 else -1
        self.write(FIGHTER + FIELDS["x"][0], struct.pack("<h", mid - sign * (dist // 2)))
        self.write(FIGHTER + STEP + FIELDS["x"][0], struct.pack("<h", mid + sign * (dist - dist // 2)))

    def capture(self, path):
        """Em alguns quadros a imagem sai sem os lutadores: tira em 3 quadros seguidos e fica a mais cheia."""
        best, richest = None, -1
        tmp = self.out / "_tmp.png"
        for k in range(3):
            if k:
                now = self.s.frame()
                end = time.time() + 1
                while self.s.frame() == now and time.time() < end:
                    time.sleep(0.001)
            r = self.cmd("screenshot_file", path=str(tmp).replace("\\", "/"))
            if r.get("ok"):
                d = tmp.read_bytes()
                n = len(zlib.compress(d, 1))
                if n > richest:
                    best, richest = d, n
        tmp.unlink(missing_ok=True)
        if best:
            path.write_bytes(best)
        return bool(best)

    def run_step(self, step, index, result):
        """Carrega o estado, executa as entradas e devolve as linhas por quadro dos dois lados."""
        self.cmd("input_route_stop")
        self.cmd("input_route_clear")
        self.s.savestate("load", OS.SLOT_FIGHT if step["estado"] == "luta" else OS.SLOT_GAUGE)
        self.cmd("press", buttons=AS.IDLE_WORD, frames=HOLD, port=2)
        self.wait(6)
        if step["dist"] is not None:
            self.set_distance(step["dist"])
        self.wait(40)
        faces = self.faces()
        result["x_inicial"] = [self.field(0, "x"), self.field(1, "x")]
        result["dist_real"] = abs(result["x_inicial"][1] - result["x_inicial"][0])
        before = self.counters()
        self.cmd("wtrace_reset")
        init_frame = self.s.frame()
        base, size = P2_STATE
        initial = bytes.fromhex(self.cmd("read_ram", addr=f"0x{base:08X}", len=size)["hex"])
        for d, b, n in step["p1"]:
            self.cmd("input_route_append", buttons=pad_word(0, d, b, faces[0]), frames=n)
        events, at = [], 0
        for d, b, n in step["p2"]:
            events.append((at, "p2", pad_word(1, d, b, faces[1])))
            at += n
        if step["p2"]:
            events.append((at, "p2", AS.IDLE_WORD))
        events += [(f, "foto", f) for f in step["fotos"]]
        events.sort(key=lambda e: (e[0], e[1] != "p2"))
        begin = self.s.frame()
        if step["p1"]:
            self.cmd("input_route_start")
        last_frame, last_move = begin, time.time()

        def until(target):
            nonlocal last_frame, last_move
            while True:
                now = self.s.frame()
                if now >= target:
                    return now
                if now != last_frame:
                    last_frame, last_move = now, time.time()
                elif time.time() - last_move > 15:
                    raise TimeoutError(f"o quadro parou em {now}")
                time.sleep(0.001)

        for offset, kind, arg in events:
            now = until(begin + offset)
            if kind == "p2":
                self.cmd("press", buttons=arg, frames=HOLD, port=2)
            else:
                rel = f"fotos/{index:02d}_{safe_name(step['nome'])}_{arg:03d}.png"
                if self.capture(self.out / rel):
                    result["fotos"].append({"pedido": arg, "quadro": now - begin, "arquivo": rel})
        until(begin + step["quadros"] + 2)
        rows = self.read_rows(begin, step["quadros"], init_frame, initial)
        after = self.counters()
        result["contadores_do_passo"] = {k: v - before.get(k, 0) for k, v in after.items() if v != before.get(k, 0)}
        result["cena_no_fim"] = self.u8(BC.ADDR_SCENE)
        return rows

    def read_rows(self, begin, count, init_frame, initial):
        blocks = []
        for base in REGIONS:
            r = self.cmd("read_frame_ram_range", addr=f"0x{base:08X}", len=REGION_LEN, frame=begin, count=count)
            if not r.get("ok"):
                raise RuntimeError(f"read_frame_ram_range: {r}")
            data, missing = bytes.fromhex(r["hex"]), set(r.get("missing", []))
            blocks.append([None if k in missing else data[k * REGION_LEN:(k + 1) * REGION_LEN]
                           for k in range(count)])
        base, size = P2_STATE
        writes, lo = {}, init_frame
        while True:
            r = self.cmd("wtrace_dump", frame_lo=lo, frame_hi=begin + count, count=2048,
                         addr_lo=f"0x{base - 3:08X}", addr_hi=f"0x{base + size:08X}")
            if not r.get("ok"):
                raise RuntimeError(f"wtrace_dump: {r}")
            entries = r.get("entries", [])
            new = 0
            for e in entries:
                seq = e["seq"]
                if seq not in writes:
                    new += 1
                    writes[seq] = (seq, e["frame"], int(e["addr"], 16), int(e["new"], 16), e["w"])
            if len(entries) < 100 or not new:
                break
            lo = entries[-1]["frame"]
        p2_state = replay_writes(initial, base, writes.values(), range(begin, begin + count))
        rows = {"p1": [], "p2": []}
        for k in range(count):
            regions = {a: blocks[i][k] for i, a in enumerate(REGIONS)}
            rows["p1"].append(decode_fields(regions, 0))
            p2 = decode_fields(regions, 1)
            p2.update(decode_fields({base: p2_state[k]}, 1))
            rows["p2"].append(p2)
        return rows


def run(args):
    specs = [parse_spec(args.p1), parse_spec(args.p2)]
    script = moves_script() if args.moves else json.loads(Path(args.script).read_text(encoding="utf-8"))
    steps = normalize_script(script)
    if args.only:
        steps = [s for s in steps if re.search(args.only, s["nome"])]
        if not steps:
            raise ValueError(f"--only {args.only!r} nao casa com nenhum passo")
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"a pasta de saida ja tem evidencia: {out}")
    (out / "passos").mkdir(parents=True, exist_ok=True)
    (out / "fotos").mkdir(exist_ok=True)
    (out / "script.json").write_text(json.dumps(script, indent=1, ensure_ascii=False), encoding="utf-8")
    build = AS.resolve_build_dir(args.build_dir)
    monitor = AS.pick_monitor1(AS.Win().monitors())
    if not AS.port_is_free(args.port):
        raise RuntimeError(f"porta {args.port} ocupada: ja ha um jogo aberto; nao lanco outro")
    saves = BC.preflight_saves()
    crash = build / "logs" / "psx_crash.txt"
    crash_before = crash.stat().st_mtime if crash.is_file() else None
    summary = {"ferramenta": "xc_probe.py", "build_dir": str(build), "p1": args.p1, "p2": args.p2,
               "travou": False, "caiu": False, "erro": None, "relancamentos": 0, "falhas": [], "passos": []}
    t0 = time.time()

    def save():
        summary["duracao_s"] = round(time.time() - t0, 1)
        (out / "resumo.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")

    def boot():
        probe = Probe(build, out, args.port, args.keep_open)
        probe.s.show_window = args.show
        try:
            probe.guard_process()
            probe.start(monitor)
            summary["pid"], summary["porta"] = probe.s.proc.pid, args.port
            probe.game_option([(2, "left", 5)])                    # so o tempo: dano fica no padrao
            probe.arm()
            summary["luta"] = probe.enter(specs)
            probe.save_gauge()
        except BaseException as exc:
            failure(probe, exc, "preparacao")
            close(probe)
            raise
        print(f"luta pronta em {time.time() - t0:.0f} s: {summary['luta']}", flush=True)
        return probe

    def failure(probe, exc, where):
        """Classifica a falha: processo encerrado = caiu; porta ou quadro parado = travou."""
        info = {"onde": where, "erro": repr(exc)}
        proc = probe.s.proc
        if proc is not None and isinstance(exc, OSError):
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        if proc is not None and proc.poll() is not None:
            summary["caiu"], info["exit_code"] = True, proc.returncode
        elif isinstance(exc, (TimeoutError, OSError)):
            summary["travou"] = True
        log = out / "game_stderr.log"
        if log.is_file():
            info["stderr"] = log.read_text(encoding="utf-8", errors="replace").splitlines()[-8:]
        summary["falhas"].append(info)
        print(traceback.format_exc(), file=sys.stderr, flush=True)

    def close(probe, keep=False):
        proc = probe.s.proc
        if proc is None:
            return
        if proc.poll() is None and listening_pids(args.port) == {proc.pid}:
            try:
                probe.cmd("input_route_stop")
                probe.cmd("input_route_clear")
                probe.cmd("clear_input")
                probe.cmd("turbo", enabled=0)
                probe.cmd("wtrace_disarm_all")
            except (OSError, ValueError):
                pass
            if keep:
                summary["jogo_aberto"] = {"pid": proc.pid, "porta": args.port}
                print(f"jogo mantido aberto: PID {proc.pid}, porta {args.port}", flush=True)
                return
        summary["fechamento"] = probe.s.shutdown()

    probe, index, boots_failed = None, 0, 0
    try:
        while index < len(steps):
            if probe is None:
                try:
                    probe = boot()
                except (TimeoutError, OSError) as exc:        # falha passageira da porta: mais uma tentativa
                    boots_failed += 1
                    if boots_failed >= 2:
                        summary["erro"] = repr(exc)
                        break
                    continue
            step = steps[index]
            result = {"indice": index, "nome": step["nome"], "estado": step["estado"], "fotos": []}
            summary["passos"].append(result)
            try:
                rows = probe.run_step(step, index, result)
            except Exception as exc:  # noqa: BLE001 - registra o passo, relanca e segue
                result["erro"] = repr(exc)
                failure(probe, exc, step["nome"])
                close(probe)
                probe = None
                index += 1
                summary["relancamentos"] += 1
                if summary["relancamentos"] > 3:
                    summary["erro"] = "mais de 3 falhas: roteiro interrompido"
                    break
                save()
                continue
            result["resultado"] = summarize_step(step, rows)
            data = {"passo": step, "p1": rows["p1"], "p2": rows["p2"], **result}
            (out / "passos" / f"{index:02d}_{safe_name(step['nome'])}.json").write_text(
                json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
            r = result["resultado"]
            print(f"{index + 1}/{len(steps)} {step['nome']}: P1 "
                  f"{' '.join(a for _, a in r['p1'].get('animacoes', [])[:6])}"
                  f" | dano P2 {r['p2']['vida_tirada']} P1 {r['p1']['vida_tirada']}", flush=True)
            if result["cena_no_fim"] != 1:
                result["aviso"] = "a cena saiu da luta"
            index += 1
        if probe is not None:
            summary["contadores"] = probe.counters()
    except Exception as exc:  # noqa: BLE001
        summary["erro"] = repr(exc)
        print(traceback.format_exc(), file=sys.stderr, flush=True)
    finally:
        try:
            if probe is not None:
                close(probe, args.keep_open)
        finally:
            summary["passos_nao_executados"] = [s["nome"] for s in steps[index:]]
            if crash.is_file() and crash.stat().st_mtime != crash_before:
                summary["caiu"] = True
                summary["psx_crash"] = str(crash)
            summary["saves"] = "intactos" if BC.preflight_saves() == saves else "ALTERADOS"
            save()
    if args.mosaic:
        for p in make_mosaic(out):
            print(f"mosaico: {p}", flush=True)
    print(f"resumo: {out / 'resumo.json'} ({summary['duracao_s']} s; travou={summary['travou']} "
          f"caiu={summary['caiu']} erro={summary['erro']} saves={summary['saves']})", flush=True)
    return 1 if summary["erro"] or summary["falhas"] or summary["caiu"] or summary["saves"] != "intactos" else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir")
    ap.add_argument("--p1", default="01H")
    ap.add_argument("--p2", default="0C")
    ap.add_argument("--out", required=True, help="pasta nova de evidencia")
    ap.add_argument("--script", help="roteiro JSON")
    ap.add_argument("--moves", action="store_true", help="gera o roteiro de golpes (comandos do Hayate)")
    ap.add_argument("--only", help="regex: so os passos cujo nome casa")
    ap.add_argument("--mosaic", action="store_true", help="monta mosaico.png com as fotos")
    ap.add_argument("--keep-open", action="store_true", help="nao fecha o jogo no fim")
    ap.add_argument("--show", action="store_true", help="mostra a janela no monitor 1")
    ap.add_argument("--port", type=int, default=AS.DEFAULT_PORT)
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not (args.script or args.moves):
        if args.mosaic:
            for p in make_mosaic(args.out):
                print(f"mosaico: {p}")
            return 0
        ap.error("use --script, --moves ou (sozinho) --mosaic")
    if args.script and args.moves:
        ap.error("--script e --moves nao se combinam")
    if not args.build_dir:
        ap.error("--build-dir e obrigatorio para executar")
    try:
        return run(args)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

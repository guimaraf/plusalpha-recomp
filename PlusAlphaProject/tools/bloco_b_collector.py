#!/usr/bin/env python3
"""Coletor SOMENTE LEITURA do Bloco B da Fase 3 (docs/PLANO_100.md, "Bloco B - manual").

Observa o jogo pela porta TCP de debug enquanto o USUARIO joga (M1 golpes no Treinamento,
M2 Expert, M3 telas, M4 memory card/Arcade) e registra o que rodou interpretado, com marcas
por personagem/modo. NUNCA envia comando de input (press/set_input/input_route_*/pause/...):
toda chamada passa por `ro_cmd`, que recusa o que nao esta na lista de leitura.

Modos:
  --launch --build-dir build-auto-f30b   inicia o jogo (janela normal, controle do usuario),
                                         com COPIA de saves/card1AllUnlock.mcd na pasta da sessao.
  --attach                               conecta a um jogo ja aberto na porta (--wait-port S espera o
                                         jogo abrir; util em paralelo com auto_session.py run).
  --hidden-monitor1                      (so smoke) janela oculta e posicionada no monitor 1,
                                         via auto_session.Session.launch.

Entradas nativas: com o audit (<build-dir>/static-overlays/AOT_STATIC_AUDIT.json, em --launch e
--attach) o coletor soma os despachos nativos por arquivo do disco (overlay_native.py); o resumo.json
ganha `nativo` e `overlay_native.py merge` soma varias sessoes. `--no-native` desliga.

Marcas: digite `mark M1 Ryu` no console do coletor, ou acrescente linhas ao arquivo marks.txt da
pasta de saida. Saida: relatorios/fase3/blocoB/<timestamp>/ (snapshots.jsonl, eventos.jsonl,
resumo.json).
"""
import argparse
import datetime
import json
import os
import queue
import shutil
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import auto_session as AS  # noqa: E402  (funcoes reaproveitadas: send_command, build_game_command, ...)
import overlay_native as ON  # noqa: E402  (entradas nativas por arquivo; sem dependencia do coletor)

OUT_BASE = AS.EVIDENCE_BASE / "fase3" / "blocoB"
SAVES_DIR = AS.PROJECT_ROOT / "saves"
CARD_SRC = SAVES_DIR / "card1AllUnlock.mcd"
DEFAULT_PORT = AS.DEFAULT_PORT
NO_MARK = "(sem marca)"

# RAM observada (docs/VERSUS_NAMEPLATES.md e rotas watch_sweep)
ADDR_SCENE = 0x801D39B8   # 7 = Mode Select, 1 = luta, 0 = selecao de personagem
ADDR_MODE = 0x801DC9D0    # 0 Arcade, 1 Versus, 5 Practice (Training/Expert), 7 Option
ADDR_P1_ID = 0x801D4EA2   # id do lutador lado 1 (== PLxx_1.OVL, xx em hex)
ADDR_P2_ID = 0x801D63CA   # id do lutador lado 2 (== PLxx_2.OVL)
SCENE_NAMES = {0: "selecao_personagem", 1: "luta", 7: "mode_select"}
MODE_NAMES = {0: "Arcade", 1: "Versus", 5: "Practice(Training/Expert)", 7: "Option"}
# ids -> nome (observados na F3.1a; os demais ficam como id hex)
CHAR_NAMES = {0: "Kairi", 1: "Hokuto", 2: "Darun", 3: "D.Dark", 4: "Pullum", 5: "Blair",
              6: "Skullomania", 7: "Allen", 8: "C.Jack", 9: "Guile", 12: "Ryu", 13: "Ken",
              14: "Chun-Li", 15: "Zangief", 16: "Akuma", 20: "M.Bison", 21: "Garuda",
              24: "Dhalsim", 25: "Sakura"}

# Classificacao de PC
QUARANTINES = [(0x801AB1F4, 0x801AB238), (0x801AB2C0, 0x801AB2F0)]  # [lo, hi)
EXE_RANGE = (0x80101000, 0x801C0000)
REGIONS = [("BONUS", 0x80018800, 0x80020800), ("OPTS", 0x80020800, 0x80043000),
           ("PL_1", 0x80043000, 0x8008CA00), ("PL_2", 0x8008CA00, 0x800D6400),
           ("MODES", 0x800D6400, 0x80101000)]
FIXED_FILES = {"BONUS": "OVL3/BONUS.OVL", "OPTS": "OVL3/OPTS.OVL"}
# Alvos em espera (docs/PLANO_100.md F3.5): faixa de 75 palavras e cluster de 47 palavras.
WAIT_RANGES = [(0x8015547C, 0x801555A8), (0x801AB180, 0x801AB3E8)]
DEFAULT_ARM = [
    0x8015547C, 0x8015549C, 0x801554C0, 0x801554CC, 0x801554F0, 0x80155508, 0x8015553C,
    0x80155544, 0x80155554, 0x80155564, 0x80155570, 0x80155578, 0x8015558C, 0x80155594,  # preview_8015547C
]  # + cluster abaixo (limite FNTRACE_ARM_MAX = 32)
DEFAULT_ARM += [0x801AB180, 0x801AB190, 0x801AB198, 0x801AB1A0, 0x801AB1D0,
                0x801AB35C, 0x801AB364, 0x801AB36C,
                0x801AB380, 0x801AB390, 0x801AB39C, 0x801AB3B0, 0x801AB3C4, 0x801AB3CC, 0x801AB3D4]

# Comandos que o coletor pode enviar. Nada de input, pausa, savestate, escrita de RAM.
READ_ONLY_CMDS = {
    "ping", "frame", "dirty_ram_stats", "dispatch_stats", "overlay_loader_status", "read_ram",
    "cd_read_log", "fntrace_arm", "fntrace_arm_clear", "fntrace_dump", "fntrace_armed",
    "overlay_interp_hot", "static_text_misses", "unknown_dispatch_log", "overlay_static_entries",
}
FN_DUMP_COUNT = 512
SHUTDOWN_CMD = "quit"  # so via Collector-owned shutdown do jogo que o proprio coletor lancou


# ------------------------------------------------------------ logica pura

def norm_pc(pc):
    """PC fisico -> virtual KSEG0 (0x80000000|phys); BIOS ROM fica em 0xBFC...."""
    phys = int(pc) & 0x1FFFFFFF
    if phys >= 0x1FC00000:
        return 0xBFC00000 | (phys & 0x000FFFFF)
    return 0x80000000 | phys


def classify_pc(pc):
    """(classe, regiao): classe em bios_rom, bios_baixa, quarentena, exe, overlay, outro."""
    pc = norm_pc(pc)
    if pc >= 0xBFC00000:
        return "bios_rom", None
    if pc < 0x80010000:
        return "bios_baixa", None
    for lo, hi in QUARANTINES:
        if lo <= pc < hi:
            return "quarentena", None
    if EXE_RANGE[0] <= pc < EXE_RANGE[1]:
        return "exe", None
    for name, lo, hi in REGIONS:
        if lo <= pc < hi:
            return "overlay", name
    return "outro", None


def region_of_dest(dest):
    """Regiao de overlay cujo inicio recebeu um DMA do CD (dest virtual ou fisico)."""
    d = norm_pc(dest)
    for name, lo, hi in REGIONS:
        if lo <= d < hi:
            return name
    return None


def in_wait_range(pc):
    """PC dentro das faixas em espera e fora das quarentenas (que se sobrepoem ao cluster 0x801AB180)."""
    pc = norm_pc(pc)
    if classify_pc(pc)[0] != "exe":
        return False
    return any(lo <= pc < hi for lo, hi in WAIT_RANGES)


REGION_DIRS = {"PL_1": "OVL/", "PL_2": "OVL2/", "MODES": "OVL3/", "BONUS": "OVL3/", "OPTS": "OVL3/"}


def is_overlay_file_for(region, path):
    """So arquivos de overlay (OVL/, OVL2/, OVL3/) contam como carga de uma regiao; os demais DMAs
    (texturas, PAC de personagem) usam as mesmas faixas de RAM como buffer."""
    prefix = REGION_DIRS.get(region)
    return bool(path) and prefix is not None and path.startswith(prefix)


def char_name(cid):
    if cid is None:
        return None
    return CHAR_NAMES.get(cid, f"id0x{cid:02X}")


def ram_fighter_file(region, cid):
    if cid is None:
        return None
    if region == "PL_1":
        return f"OVL/PL{cid:02X}_1.OVL"
    if region == "PL_2":
        return f"OVL2/PL{cid:02X}_2.OVL"
    return None


def merge_clusters(pcs, gap=0x40):
    """Agrupa PCs armados em faixas [lo, hi) para consultar o fntrace_dump por faixa."""
    out = []
    for pc in sorted(set(pcs)):
        if out and pc - (out[-1][1] - 4) <= gap:
            out[-1][1] = pc + 4
        else:
            out.append([pc, pc + 4])
    return [tuple(r) for r in out]


def parse_arm_list(text):
    pcs = [AS.parse_addr(x) for x in str(text).replace(";", ",").split(",") if x.strip()]
    if len(pcs) > AS.FNTRACE_ARM_MAX:
        raise ValueError(f"no maximo {AS.FNTRACE_ARM_MAX} PCs armados (FNTRACE_ARM_MAX)")
    return pcs


def per_pc_map(per_pc):
    """dirty_ram_stats.per_pc -> {pc_virtual: (hits, insns)}."""
    out = {}
    for e in per_pc or []:
        try:
            pc = norm_pc(AS.parse_addr(e.get("pc", 0)))
        except (ValueError, TypeError):
            continue
        h, i = int(e.get("hits", 0)), int(e.get("insns", 0))
        ph, pi = out.get(pc, (0, 0))
        out[pc] = (ph + h, pi + i)
    return out


# ---- ISO9660 (mapa LBA -> arquivo do disco) ------------------------------------

class IsoIndex:
    """Le o diretorio ISO9660 de um .bin (2352 cru ou 2048 cozido) e mapeia LBA -> arquivo."""

    def __init__(self, bin_path):
        self.bin_path = Path(bin_path)
        self.files = []  # (path, lba, nsectors)
        size = self.bin_path.stat().st_size
        self.raw = size % 2352 == 0
        self.sector = 2352 if self.raw else 2048
        self.user_off = 24 if self.raw else 0
        with open(self.bin_path, "rb") as f:
            self.f = f
            self._walk_root()
        self.f = None
        self.files.sort(key=lambda t: t[1])
        self.offset_votes = {}

    def _sector(self, lba):
        self.f.seek(lba * self.sector + self.user_off)
        return self.f.read(2048)

    def _walk_root(self):
        pvd = self._sector(16)
        if pvd[1:6] != b"CD001":
            raise ValueError("PVD ISO9660 ausente")
        self._walk(struct.unpack_from("<I", pvd, 156 + 2)[0], struct.unpack_from("<I", pvd, 156 + 10)[0], "")

    def _walk(self, lba, size, prefix, depth=0):
        data = b"".join(self._sector(lba + i) for i in range((size + 2047) // 2048))[:size]
        pos = 0
        while pos < len(data):
            ln = data[pos]
            if ln == 0:
                pos = (pos // 2048 + 1) * 2048
                continue
            rec = data[pos:pos + ln]
            pos += ln
            ext, dsize = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
            flags, nlen = rec[25], rec[32]
            name = rec[33:33 + nlen]
            if name in (b"\x00", b"\x01"):
                continue
            name = name.decode("ascii", "replace").split(";")[0]
            path = prefix + name
            if flags & 2:
                if depth < 8:
                    self._walk(ext, dsize, path + "/", depth + 1)
            else:
                self.files.append((path, ext, max(1, (dsize + 2047) // 2048)))

    def read_file(self, path):
        """Conteudo do arquivo (em setores inteiros) ou None."""
        for p, start, n in self.files:
            if p == path:
                with open(self.bin_path, "rb") as f:
                    out = []
                    for i in range(n):
                        f.seek((start + i) * self.sector + self.user_off)
                        out.append(f.read(2048))
                return b"".join(out)
        return None

    def lookup(self, lba):
        """Arquivo que contem a LBA. O cd_read_log do runtime usa a LBA absoluta do ISO (smoke:
        PL0C_1.OVL = 1266 casa exato), sem o deslocamento de 150 setores do MSF."""
        for path, start, n in self.files:
            if start <= lba < start + n:
                self.offset_votes[0] = self.offset_votes.get(0, 0) + 1
                return path
        return None


class Collector:
    """Estado e agregacao. Alimentado por `ingest(poll)` (dict), sem I/O de rede (testavel)."""

    def __init__(self, iso=None, arm=None):
        self.iso = iso
        self.arm = list(arm or [])
        self.mark = NO_MARK
        self.marks = []                 # [{mark, t, frame}]
        self.prev_pc = {}               # pc -> (hits, insns) do poll anterior
        self.seen = set()               # (grupo, pc) ja vistos
        self.pcs = {}                   # (grupo, pc) -> registro
        self.region_file = {}           # regiao -> {"file","lba"} (via cd_read_log)
        self.state = {}                 # scene/mode/p1/p2 anteriores
        self.fn = {f"0x{p:08X}": {"hits": 0, "first_frame": None, "last_frame": None,
                                  "marcas": {}, "personagens": {}, "cenas": {}}
                   for p in self.arm}
        self.scenes_seen, self.modes_seen = {}, {}
        self.chars_seen = {"p1": {}, "p2": {}}
        self.by_mark = {}
        self.polls = 0
        self.first_frame = None
        self.last_frame = None
        self.last_poll = {}
        self.cd_total = 0
        self.fn_seq = 0
        self.native = None              # ON.NativeTracker (opcional)
        self.class_counts = {}
        self.t0 = time.time()

    # -- marcas
    def set_mark(self, text, t=None, frame=None):
        text = (text or "").strip() or NO_MARK
        self.mark = text
        rec = {"mark": text, "t": round(t if t is not None else time.time(), 3),
               "frame": frame if frame is not None else self.last_frame}
        self.marks.append(rec)
        self._mark_rec(text)
        return {"type": "marca", **rec}

    def _mark_rec(self, mark):
        return self.by_mark.setdefault(mark, {
            "polls": 0, "frame_min": None, "frame_max": None, "pcs": {}, "classes": {},
            "fntrace_hits": 0})

    # -- identificacao de arquivo
    def file_for(self, region):
        if region in self.region_file:
            return self.region_file[region]["file"]
        rf = ram_fighter_file(region, self.state.get("p1" if region == "PL_1" else "p2"))
        if rf:
            return rf + " (inferido do id em RAM)"
        return FIXED_FILES.get(region, f"{region}?")

    def _on_cd(self, ents, events):
        for e in ents:
            region = region_of_dest(AS.parse_addr(e["dest"])) if "dest" in e else None
            lba = int(e.get("lba", -1))
            fname = self.iso.lookup(lba) if (self.iso and lba >= 0) else None
            if region and is_overlay_file_for(region, fname):
                # so o primeiro setor de cada arquivo marca a troca; chunks seguintes ficam no mesmo arquivo
                cur = self.region_file.get(region)
                if not cur or cur["file"] != fname:
                    self.region_file[region] = {"file": fname, "lba": lba}
                    events.append({"type": "overlay", "regiao": region, "arquivo": fname, "lba": lba})

    def native_status(self):
        """'nativo P1 412/1347 P2 398/1390' dos personagens atuais, ou None."""
        if not self.native:
            return None
        parts = []
        for side, region in (("P1", "PL_1"), ("P2", "PL_2")):
            cid = self.state.get("p1" if side == "P1" else "p2")
            f = ram_fighter_file(region, cid)
            if f:
                o, t = self.native.progress(f)
                parts.append(f"{side} {o}/{t}")
        return ("nativo " + " ".join(parts)) if parts else None

    # -- ingestao
    def ingest(self, poll):
        """poll: {t, frame, scene, mode, p1, p2, per_pc, dirty, dispatch, cd_new, fn_entries, ...}.
        Devolve (snapshot, eventos)."""
        events = []
        t = poll.get("t", time.time())
        frame = poll.get("frame")
        self.polls += 1
        if frame is not None:
            self.first_frame = frame if self.first_frame is None else min(self.first_frame, frame)
            self.last_frame = frame if self.last_frame is None else max(self.last_frame, frame)

        # estado: cena / modo / personagens
        new = {k: poll.get(k) for k in ("scene", "mode", "p1", "p2")}
        for k, ev in (("scene", "cena"), ("mode", "modo")):
            if new[k] is not None and new[k] != self.state.get(k) and k in self.state:
                events.append({"type": ev, "de": self.state.get(k), "para": new[k], "frame": frame,
                               "nome": (SCENE_NAMES if k == "scene" else MODE_NAMES).get(new[k])})
        for side in ("p1", "p2"):
            if new[side] is not None and new[side] != self.state.get(side):
                events.append({"type": "personagem", "lado": side, "de": self.state.get(side),
                               "para": new[side], "nome": char_name(new[side]), "frame": frame})
        for k, v in new.items():
            if v is not None:
                self.state[k] = v
        if new["scene"] is not None:
            self.scenes_seen[new["scene"]] = self.scenes_seen.get(new["scene"], 0) + 1
        if new["mode"] is not None:
            self.modes_seen[new["mode"]] = self.modes_seen.get(new["mode"], 0) + 1
        for side in ("p1", "p2"):
            if new[side] is not None and self.state.get("scene") == 1:
                nm = char_name(new[side])
                self.chars_seen[side][nm] = self.chars_seen[side].get(nm, 0) + 1

        self._on_cd(poll.get("cd_new") or [], events)

        mk = self._mark_rec(self.mark)
        mk["polls"] += 1
        if frame is not None:
            mk["frame_min"] = frame if mk["frame_min"] is None else min(mk["frame_min"], frame)
            mk["frame_max"] = frame if mk["frame_max"] is None else max(mk["frame_max"], frame)

        # PCs interpretados (delta do contador cumulativo)
        cur = per_pc_map(poll.get("per_pc"))
        new_pcs = 0
        for pc, (h, i) in cur.items():
            ph, pi = self.prev_pc.get(pc, (0, 0))
            dh, di = (h - ph, i - pi) if (h >= ph and i >= pi) else (h, i)
            if dh == 0 and di == 0 and (pc in self.prev_pc):
                continue
            cls, region = classify_pc(pc)
            file = "EXE" if cls == "exe" else (self.file_for(region) if cls == "overlay" else cls)
            key = (file, pc)
            rec = self.pcs.get(key)
            if rec is None:
                rec = {"pc": f"0x{pc:08X}", "classe": cls, "regiao": region, "arquivo": file,
                       "hits": 0, "insns": 0, "first_frame": frame, "primeira_marca": self.mark,
                       "primeira_cena": self.state.get("scene"),
                       "p1": char_name(self.state.get("p1")), "p2": char_name(self.state.get("p2")),
                       "em_espera": in_wait_range(pc), "marcas": {}}
                self.pcs[key] = rec
                self.class_counts[cls] = self.class_counts.get(cls, 0) + 1
                new_pcs += 1
                if cls not in ("bios_baixa", "bios_rom", "quarentena"):
                    events.append({"type": "pc_novo", "frame": frame, "marca": self.mark, **{
                        k: rec[k] for k in ("pc", "classe", "arquivo", "em_espera")}, "hits": dh, "insns": di})
            rec["hits"] += dh
            rec["insns"] += di
            m = rec["marcas"].setdefault(self.mark, {"hits": 0, "insns": 0})
            m["hits"] += dh
            m["insns"] += di
            bm = mk["pcs"].setdefault(f"{file}|0x{pc:08X}", {"hits": 0, "insns": 0, "classe": cls})
            bm["hits"] += dh
            bm["insns"] += di
            mk["classes"][cls] = mk["classes"].get(cls, 0) + di
        if cur:
            self.prev_pc = {pc: v for pc, v in cur.items()}

        # fntrace: entradas novas nos alvos armados
        fn_new = {}
        for e in poll.get("fn_entries") or []:
            try:
                key = f"0x{AS.parse_addr(e['target']):08X}"
            except (KeyError, ValueError):
                continue
            r = self.fn.get(key)
            if r is None:
                continue
            fr = e.get("frame")
            r["hits"] += 1
            if fr is not None:
                r["first_frame"] = fr if r["first_frame"] is None else min(r["first_frame"], fr)
                r["last_frame"] = fr if r["last_frame"] is None else max(r["last_frame"], fr)
            r["marcas"][self.mark] = r["marcas"].get(self.mark, 0) + 1
            who = f"{char_name(self.state.get('p1'))} x {char_name(self.state.get('p2'))}"
            r["personagens"][who] = r["personagens"].get(who, 0) + 1
            sc = str(self.state.get("scene"))
            r["cenas"][sc] = r["cenas"].get(sc, 0) + 1
            fn_new[key] = fn_new.get(key, 0) + 1
            mk["fntrace_hits"] += 1
        for key, n in fn_new.items():
            events.append({"type": "fntrace_hit", "alvo": key, "novos": n, "frame": frame,
                           "marca": self.mark, "p1": char_name(self.state.get("p1")),
                           "p2": char_name(self.state.get("p2")), "cena": self.state.get("scene")})

        nat = None
        if self.native is not None and poll.get("native_hits") is not None:
            # sem a sonda de RAM nao ha residente provado: so contam as entradas de arquivo unico
            nat = self.native.ingest(poll["native_hits"], poll.get("residents") or {}, frame, self.mark)
            if nat["novas"] or nat["ambiguas_novas"]:
                events.append({"type": "nativo_novas", "frame": frame, "marca": self.mark,
                               "novas": dict(sorted(nat["novas"].items())),
                               "ambiguas_novas": nat["ambiguas_novas"]})

        d = poll.get("dispatch") or {}
        dirty = poll.get("dirty") or {}
        snap = {"t": round(t, 3), "frame": frame, "marca": self.mark,
                "cena": new["scene"], "cena_nome": SCENE_NAMES.get(new["scene"]),
                "modo": new["mode"], "modo_nome": MODE_NAMES.get(new["mode"]),
                "p1": char_name(new["p1"]), "p2": char_name(new["p2"]),
                "overlays": {k: v["file"] for k, v in sorted(self.region_file.items())},
                "pcs_interpretados": len(cur), "pcs_novos": new_pcs,
                "fntrace_novos": sum(fn_new.values()),
                "insns_run": dirty.get("insns_run"), "native_handoffs": dirty.get("native_handoffs"),
                "miss_total": d.get("miss_total"), "static_hits": d.get("static_hits")}
        if nat is not None:
            snap["nativo_observadas"] = nat["observadas_total"]
            snap["nativo_hits_novos"] = nat["hits_novos"]
        for k in ("falha", "wall_dt_s", "fps"):
            if poll.get(k) is not None:
                snap[k] = poll[k]
        self.last_poll = snap
        return snap, events

    # -- resumo
    def summary(self, extra=None):
        interesting = [r for r in self.pcs.values() if r["classe"] in ("exe", "overlay", "outro")]
        by_file = {}
        for r in interesting:
            g = by_file.setdefault(r["arquivo"], {"pcs": 0, "insns": 0, "hits": 0, "em_espera": 0})
            g["pcs"] += 1
            g["insns"] += r["insns"]
            g["hits"] += r["hits"]
            g["em_espera"] += 1 if r["em_espera"] else 0
        top = sorted(interesting, key=lambda r: -r["insns"])
        marks = {}
        for name, mk in self.by_mark.items():
            files = {}
            for k, v in mk["pcs"].items():
                f, pc = k.rsplit("|", 1)
                if v["classe"] not in ("exe", "overlay", "outro"):
                    continue
                g = files.setdefault(f, {"pcs": 0, "insns": 0})
                g["pcs"] += 1
                g["insns"] += v["insns"]
            novos = sorted(f"{r['arquivo']}|{r['pc']}" for r in interesting if r["primeira_marca"] == name)
            marks[name] = {"polls": mk["polls"], "frame_min": mk["frame_min"], "frame_max": mk["frame_max"],
                           "pcs_interpretados_por_arquivo": files,
                           "pcs_novos_nesta_marca": novos, "fntrace_hits": mk["fntrace_hits"],
                           "insns_por_classe": mk["classes"]}
        out = {
            "schema": "bloco_b_resumo v1",
            "polls": self.polls, "frame_inicial": self.first_frame, "frame_final": self.last_frame,
            "marcas_ordem": self.marks,
            "cenas_vistas": {str(k): v for k, v in sorted(self.scenes_seen.items())},
            "modos_vistos": {f"{k} ({MODE_NAMES.get(k, '?')})": v for k, v in sorted(self.modes_seen.items())},
            "personagens_em_luta": self.chars_seen,
            "overlays_carregados": {k: v for k, v in sorted(self.region_file.items())},
            "pcs_distintos_por_classe": dict(sorted(self.class_counts.items())),
            "pcs_fora_bios_quarentena": {
                "total": len(interesting), "por_arquivo": dict(sorted(by_file.items())),
                "lista": [{k: r[k] for k in ("pc", "arquivo", "classe", "hits", "insns", "first_frame",
                                             "primeira_marca", "p1", "p2", "em_espera", "marcas")}
                          for r in top]},
            "por_marca": marks,
            "alvos_em_espera": self.fn,
            "alvos_em_espera_com_hit": [k for k, v in self.fn.items() if v["hits"] > 0],
            "pcs_interpretados_em_faixa_de_espera": [r["pc"] for r in interesting if r["em_espera"]],
            "candidatos_F3L": [{"pc": r["pc"], "arquivo": r["arquivo"], "classe": r["classe"],
                                "insns": r["insns"], "hits": r["hits"], "marcas": sorted(r["marcas"]),
                                "p1": r["p1"], "p2": r["p2"], "em_espera": r["em_espera"]}
                               for r in top],
        }
        if self.native is not None:
            out["nativo"] = self.native.summary()
        if extra:
            out.update(extra)
        return out


# ------------------------------------------------------------------ I/O

def now_stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def ro_cmd(port, name, **kw):
    if name not in READ_ONLY_CMDS:
        raise PermissionError(f"comando recusado (nao e de leitura): {name}")
    req = {"id": 1, "cmd": name}
    req.update(kw)
    return AS.send_command(port, req, timeout=10.0)


def wait_for_port(port, seconds, ping=None, sleep=time.sleep, clock=time.time):
    """Espera o debug server responder ao ping (attach em paralelo com auto_session.py run)."""
    ping = ping or (lambda: ro_cmd(port, "ping"))
    deadline = clock() + seconds
    while True:
        try:
            ping()
            return True
        except OSError:
            if clock() >= deadline:
                raise TimeoutError(f"porta {port} nao respondeu em {seconds:g}s")
            sleep(0.5)


def read_bytes(port, addr, n):
    r = ro_cmd(port, "read_ram", addr=f"0x{addr:08X}", len=n)
    return bytes.fromhex(r["hex"]) if r.get("ok") else b""


def build_probe(em, iso, profile=None, code_map=None):
    """ResidentProbe com os bytes do disco, ou None se faltar o disco, o perfil ou o mapa."""
    profile = profile or AS.PROJECT_ROOT / "aot" / "overlays.json"
    code_map = code_map or AS.PROJECT_ROOT / "coverage" / "overlay_code_map.json"
    if iso is None or not Path(profile).is_file() or not Path(code_map).is_file():
        return None
    images = {f: (base, iso.read_file(f)) for f, base in ON.load_bases(profile).items()}
    return ON.ResidentProbe(em, {f: v for f, v in images.items() if v[1]}, ON.load_code_ranges(code_map))


def read_u8(port, addr):
    r = ro_cmd(port, "read_ram", addr=f"0x{addr:08X}", len=1)
    if not r.get("ok"):
        return None
    return AS.le_value(r["hex"], 1)


class Runner:
    def __init__(self, args, out_dir, iso):
        self.args = args
        self.out = out_dir
        self.port = args.port
        arm = parse_arm_list(args.arm) if args.arm else list(DEFAULT_ARM)
        self.arm = [] if args.no_arm else arm
        self.col = Collector(iso=iso, arm=self.arm)
        self.native_on = False
        self.probe = None               # ON.ResidentProbe (arquivo residente pela RAM)
        self.native_checked = False
        self.proc = None
        self.session = None
        self.optional_disabled = set()
        self.cmds = queue.Queue()
        self.stop = False
        self.mark_offset = 0
        self.fails = 0
        self.total_fails = 0
        self.snap_f = open(out_dir / "snapshots.jsonl", "a", encoding="utf-8")
        self.ev_f = open(out_dir / "eventos.jsonl", "a", encoding="utf-8")
        self.last_wall = None
        self.last_frame_wall = None
        self.last_status = 0.0
        self.conn_ok = True

    # -- saidas
    def emit(self, events):
        for e in events:
            e.setdefault("t", round(time.time(), 3))
            self.ev_f.write(json.dumps(e, ensure_ascii=False) + "\n")
        self.ev_f.flush()

    def setup_native(self):
        """Liga o rastreador de entradas nativas se houver audit; sem audit segue sem essa parte."""
        if getattr(self.args, "no_native", False):
            return
        bd = self.args.build_dir
        audit = Path(bd) / "static-overlays" / "AOT_STATIC_AUDIT.json" if bd else None
        if audit is None or not audit.is_file():
            self.emit([{"type": "aviso", "msg": "entradas nativas desligadas: AOT_STATIC_AUDIT.json "
                        "ausente (informe --build-dir)", "audit": str(audit) if audit else None}])
            return
        try:
            em = ON.EntryMap.load(audit)
        except (OSError, ValueError, KeyError) as exc:
            self.emit([{"type": "aviso", "msg": f"entradas nativas desligadas: audit ilegivel ({exc!r})"}])
            return
        self.col.native = ON.NativeTracker(em)
        self.native_on = True
        self.probe = build_probe(em, self.col.iso)
        if self.probe is None:
            self.emit([{"type": "aviso", "msg": "sem disco, perfil ou mapa de codigo: so contam "
                        "as entradas que pertencem a um unico arquivo"}])
        _, bad = em.pair_report()
        self.emit([{"type": "nativo_pronto", "audit": str(audit), "sha256": em.sha256,
                    "arquivos": len(em.files), "entradas": em.n_entries,
                    "personagens_nao_unidos": sorted(bad)}])

    def poll_native(self, p):
        if not self.native_on:
            return
        send = lambda name, **kw: ro_cmd(self.port, name, **kw)  # noqa: E731
        try:
            if not self.native_checked:
                ON.check_runtime(send, self.col.native.em)
                self.native_checked = True
            if self.probe is not None:
                p["residents"] = self.probe.residents(lambda a, n: read_bytes(self.port, a, n))
            p["native_hits"] = ON.query_hits(send)
        except ON.OverlayNativeError as exc:
            self.native_on = False
            self.emit([{"type": "nativo_desligado", "cmd": "overlay_static_entries", "erro": str(exc)}])

    # -- armar fntrace (estado do runtime, nao do jogo)
    def arm_fntrace(self):
        if not self.arm:
            return
        try:
            ro_cmd(self.port, "fntrace_arm_clear")
            res = []
            for pc in self.arm:
                r = ro_cmd(self.port, "fntrace_arm", target=f"0x{pc:08X}")
                res.append({"pc": f"0x{pc:08X}", "ok": r.get("ok")})
            self.emit([{"type": "fntrace_armado", "alvos": res}])
        except OSError as exc:
            self.emit([{"type": "erro", "onde": "fntrace_arm", "erro": repr(exc)}])

    def poll(self):
        t = time.time()
        p = {"t": t}
        p["frame"] = int(ro_cmd(self.port, "frame").get("frame", 0))
        p["scene"] = read_u8(self.port, ADDR_SCENE)
        p["mode"] = read_u8(self.port, ADDR_MODE)
        p["p1"] = read_u8(self.port, ADDR_P1_ID)
        p["p2"] = read_u8(self.port, ADDR_P2_ID)
        dirty = ro_cmd(self.port, "dirty_ram_stats")
        p["dirty"] = {k: dirty.get(k) for k in ("insns_run", "native_handoffs", "ok")}
        p["per_pc"] = dirty.get("per_pc") or []
        disp = ro_cmd(self.port, "dispatch_stats")
        p["dispatch"] = {k: disp.get(k) for k in ("miss_total", "miss_unique", "static_hits")}
        # CD: entradas novas
        try:
            tail = 8192 if self.col.cd_total == 0 else 256
            cd = ro_cmd(self.port, "cd_read_log", tail=tail)
            total = int(cd.get("total", 0))
            ents = cd.get("entries") or []
            new_n = total - self.col.cd_total
            p["cd_new"] = ents[-new_n:] if 0 < new_n <= len(ents) else ([] if new_n <= 0 else ents)
            self.col.cd_total = total
        except OSError:
            raise
        except Exception:  # noqa: BLE001
            p["cd_new"] = []
        # fntrace: entradas novas por faixa
        p["fn_entries"] = self.poll_fntrace()
        self.poll_native(p)
        # opcionais (podem nao existir neste runtime)
        for name, kw in (("overlay_interp_hot", dict(sort="insns", min_entries=1, offset=0, limit=64)),
                         ("static_text_misses", {"class": "all", "offset": 0, "limit": 64})):
            if name in self.optional_disabled:
                continue
            r = ro_cmd(self.port, name, **kw)
            if not r.get("ok"):
                self.optional_disabled.add(name)
                self.emit([{"type": "comando_ausente", "cmd": name, "erro": r.get("error")}])
            else:
                p[name] = {k: r.get(k) for k in ("total", "count", "entries") if k in r}
        if self.last_frame_wall and p["frame"] > self.last_frame_wall[0]:
            dt = t - self.last_frame_wall[1]
            if dt > 0:
                p["fps"] = round((p["frame"] - self.last_frame_wall[0]) / dt, 1)
                p["wall_dt_s"] = round(dt, 2)
        self.last_frame_wall = (p["frame"], t)
        return p

    def poll_fntrace(self):
        """Entradas novas (seq >= fn_seq) nos alvos armados, por faixa. O ring e sempre ligado;
        a janela avanca ate o total do ring, ou ate a ultima entrada lida se alguma faixa truncou."""
        if not self.arm:
            return []
        entries, totals, trunc_next = [], [], []
        for lo, hi in merge_clusters(self.arm):
            r = ro_cmd(self.port, "fntrace_dump", target_lo=f"0x{lo:08X}", target_hi=f"0x{hi:08X}",
                       seq_lo=str(self.col.fn_seq), count=FN_DUMP_COUNT)
            if not r.get("ok"):
                continue
            ents = r.get("entries") or []
            entries += ents
            totals.append(int(r.get("total", 0)))
            if len(ents) >= FN_DUMP_COUNT:
                trunc_next.append(max(int(e["seq"]) for e in ents) + 1)
                self.emit([{"type": "aviso", "msg": f"fntrace_dump truncado em {FN_DUMP_COUNT} entradas"}])
        if totals:
            self.col.fn_seq = min(trunc_next) if trunc_next else max(totals)
        return entries

    def write_summary(self, final=False, extra=None):
        base = {"coletor": "bloco_b_collector.py", "saida": str(self.out), "final": final,
                "build_dir": str(self.args.build_dir) if self.args.build_dir else None,
                "porta": self.port, "intervalo_s": self.args.interval,
                "fntrace_armado": [f"0x{p:08X}" for p in self.arm],
                "faixas_em_espera": [[f"0x{a:08X}", f"0x{b:08X}"] for a, b in WAIT_RANGES],
                "quarentenas_excluidas": [[f"0x{a:08X}", f"0x{b:08X}"] for a, b in QUARANTINES],
                "polls_com_falha": self.total_fails,
                "comandos_opcionais_ausentes": sorted(self.optional_disabled),
                "duracao_s": round(time.time() - self.col.t0, 1)}
        if extra:
            base.update(extra)
        data = self.col.summary(base)
        tmp = self.out / "resumo.json.tmp"
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.out / "resumo.json")
        return data

    # -- entrada de marcas
    def console_thread(self):
        try:
            for line in sys.stdin:
                self.cmds.put(line.strip())
        except Exception:  # noqa: BLE001
            pass

    def drain_marks_file(self):
        f = self.out / "marks.txt"
        if not f.is_file():
            return
        with open(f, "r", encoding="utf-8", errors="replace") as fh:
            fh.seek(self.mark_offset)
            data = fh.read()
            self.mark_offset = fh.tell()
        for line in data.splitlines():
            line = line.strip()
            if line:
                low = line.lower()
                if low.split()[0] in ("mark", "m", "marca"):
                    line = line.split(None, 1)[1] if len(line.split(None, 1)) > 1 else ""
                self.cmds.put("mark " + line)

    def handle_cmd(self, line):
        """Devolve True se deve encerrar."""
        if not line:
            return False
        low = line.lower()
        if low in ("fim", "quit", "q", "exit", "stop"):
            return True
        if low.split()[0] in ("mark", "m", "marca"):
            text = line.split(None, 1)[1] if len(line.split(None, 1)) > 1 else ""
            self.do_poll()  # fecha o trecho anterior sob a marca antiga
            ev = self.col.set_mark(text, frame=self.col.last_frame)
            self.emit([ev])
            print(f"[marca] {self.col.mark} (frame {self.col.last_frame})", flush=True)
            return False
        if low in ("status", "s"):
            print(json.dumps(self.col.last_poll, ensure_ascii=False), flush=True)
            return False
        print("comandos: mark <texto> | status | fim", flush=True)
        return False

    def do_poll(self):
        try:
            p = self.poll()
            if not self.conn_ok:
                self.emit([{"type": "conexao", "estado": "restaurada"}])
                self.conn_ok = True
            self.fails = 0
        except (OSError, ValueError, KeyError) as exc:
            self.fails += 1
            self.total_fails += 1
            if self.conn_ok:
                self.emit([{"type": "conexao", "estado": "perdida", "erro": repr(exc)}])
                self.conn_ok = False
            return None
        snap, events = self.col.ingest(p)
        self.snap_f.write(json.dumps(snap, ensure_ascii=False) + "\n")
        self.snap_f.flush()
        self.emit(events)
        return snap

    def game_alive(self):
        if self.proc is not None:
            return self.proc.poll() is None
        if self.session is not None and self.session.proc is not None:
            return self.session.proc.poll() is None
        return True  # attach: so a porta diz

    def loop(self):
        a = self.args
        if not a.no_console:
            threading.Thread(target=self.console_thread, daemon=True).start()
        self.setup_native()
        self.arm_fntrace()
        self.emit([self.col.set_mark(a.mark or NO_MARK)])
        t_start = time.time()
        next_poll = 0.0
        next_save = time.time() + 30
        reason = "interrompido"
        try:
            while not self.stop:
                now = time.time()
                if a.duration and now - t_start >= a.duration:
                    reason = "duracao"
                    break
                if now >= next_poll:
                    snap = self.do_poll()
                    next_poll = time.time() + a.interval
                    if snap and time.time() - self.last_status > 10:
                        self.last_status = time.time()
                        ns = self.col.native_status()
                        print(f"[f{snap['frame']}] cena={snap['cena_nome']} modo={snap['modo_nome']} "
                              f"p1={snap['p1']} p2={snap['p2']} marca='{snap['marca']}' "
                              f"pcs={snap['pcs_interpretados']} novos={snap['pcs_novos']} "
                              f"fn={snap['fntrace_novos']}" + (f" {ns}" if ns else ""), flush=True)
                    if not self.game_alive():
                        reason = "jogo_fechado"
                        break
                    limit = a.max_fails
                    if self.fails >= limit:
                        reason = "porta_caiu"
                        break
                    if time.time() >= next_save:
                        self.write_summary(final=False)
                        next_save = time.time() + 30
                self.drain_marks_file()
                try:
                    while True:
                        if self.handle_cmd(self.cmds.get_nowait()):
                            reason = "comando_fim"
                            self.stop = True
                            break
                except queue.Empty:
                    pass
                time.sleep(0.2)
        except KeyboardInterrupt:
            reason = "ctrl_c"
        return reason

    def close(self):
        for f in (self.snap_f, self.ev_f):
            try:
                f.close()
            except OSError:
                pass


# ----------------------------------------------------------------- lancamento

def preflight_saves():
    """sha256 de tudo em saves/ (apenas leitura)."""
    out = {}
    for p in sorted(SAVES_DIR.glob("*.mcd")):
        out[p.name] = AS.sha256_file(p)
    return out


def prepare_card(out_dir):
    memcard = out_dir / "memcard"
    memcard.mkdir(parents=True, exist_ok=True)
    if not CARD_SRC.is_file():
        raise FileNotFoundError(f"card base ausente: {CARD_SRC}")
    shutil.copyfile(CARD_SRC, memcard / "card1.mcd")  # leitura do original; escrita so na copia
    return memcard


def launch_visible(build_dir, out_dir, port):
    """Janela normal para o usuario jogar: sem --hidden-window, audio real, prioridade normal."""
    exe, game_toml = build_dir / AS.EXE_NAME, build_dir / "game.toml"
    if not exe.is_file() or not game_toml.is_file():
        raise FileNotFoundError(f"build incompleto em {build_dir}")
    disc = AS.PROJECT_ROOT / "disc-a" / "Street Fighter EX Plus Alpha (USA).cue"
    bios = AS.REPO_ROOT / "gameFiles" / "bios" / "SCPH1001.BIN"
    cmd = AS.build_game_command(exe, game_toml, out_dir / "memcard", port,
                                disc if disc.is_file() else None, bios if bios.is_file() else None)
    cmd = [c for c in cmd if c != "--hidden-window"]
    if not AS.port_is_free(port):
        raise RuntimeError(f"porta {port} ocupada; nao lanco.")
    out = open(out_dir / "game_stdout.log", "w", encoding="utf-8", errors="replace")
    err = open(out_dir / "game_stderr.log", "w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(cmd, cwd=str(build_dir), stdout=out, stderr=err)
    deadline = time.time() + 180
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"jogo encerrou cedo (exit {proc.returncode}); veja game_stderr.log")
        try:
            ro_cmd(port, "ping")
            return proc, cmd
        except OSError:
            time.sleep(0.25)
    proc.kill()
    raise TimeoutError("debug server nao respondeu em 180s")


def build_iso():
    cue = AS.PROJECT_ROOT / "disc-a" / "Street Fighter EX Plus Alpha (USA).bin"
    try:
        return IsoIndex(cue) if cue.is_file() else None
    except Exception as exc:  # noqa: BLE001
        print(f"AVISO: indice ISO indisponivel ({exc!r}); overlays so por id em RAM", file=sys.stderr)
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--launch", action="store_true", help="inicia o jogo com card copiado")
    g.add_argument("--attach", action="store_true", help="conecta a um jogo ja aberto")
    ap.add_argument("--build-dir", help="PlusAlphaProject/build-auto-* (obrigatorio com --launch; "
                    "com --attach fornece o audit das entradas nativas)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--interval", type=float, default=2.0, help="segundos entre polls (padrao 2)")
    ap.add_argument("--arm", help="PCs do fntrace separados por virgula (padrao: alvos em espera)")
    ap.add_argument("--no-arm", action="store_true", help="nao arma/limpa o fntrace (rotas armam o proprio)")
    ap.add_argument("--no-native", action="store_true", help="nao rastreia entradas nativas de overlay")
    ap.add_argument("--wait-port", type=float, default=0,
                    help="segundos esperando o jogo abrir a porta antes de comecar (padrao 0)")
    ap.add_argument("--out-base", default=str(OUT_BASE))
    ap.add_argument("--mark", help="marca inicial")
    ap.add_argument("--duration", type=float, default=0, help="encerra apos N segundos (smoke)")
    ap.add_argument("--max-fails", type=int, default=15, help="polls seguidos com falha ate desistir")
    ap.add_argument("--hidden-monitor1", action="store_true",
                    help="so smoke: janela oculta no monitor 1 (auto_session.Session.launch)")
    ap.add_argument("--keep-game", action="store_true", help="nao fecha o jogo lancado ao terminar")
    ap.add_argument("--no-console", action="store_true", help="nao le marcas do stdin")
    args = ap.parse_args(argv)
    if args.launch and not args.build_dir:
        ap.error("--launch exige --build-dir")
    if args.hidden_monitor1 and not args.launch:
        ap.error("--hidden-monitor1 so com --launch")
    if args.interval < 0.2:
        ap.error("--interval minimo 0.2")
    if args.wait_port < 0:
        ap.error("--wait-port nao pode ser negativo")

    build_dir = AS.resolve_build_dir(args.build_dir) if args.build_dir else None
    args.build_dir = build_dir
    monitor = None
    if args.hidden_monitor1:
        monitor = AS.pick_monitor1(AS.Win().monitors())  # recusa sem monitor 1, antes de lancar nada

    out_dir = Path(args.out_base) / now_stamp()
    out_dir.mkdir(parents=True, exist_ok=True)
    saves_before = preflight_saves() if args.launch else {}
    iso = build_iso()
    r = Runner(args, out_dir, iso)
    extra = {"modo": "launch" if args.launch else "attach", "hidden_monitor1": bool(args.hidden_monitor1),
             "saves_sha256_antes": saves_before, "card_base": str(CARD_SRC),
             "iso_offset_lba": None}
    print(f"saida: {out_dir}", flush=True)
    reason = "erro"
    shutdown = {}
    try:
        if args.launch:
            prepare_card(out_dir)
            if args.hidden_monitor1:
                sess = AS.Session(build_dir, out_dir, args.port, show_window=False)
                r.session = sess
                sess.launch(monitor)
                extra["lancamento"] = {"comando": sess.record.get("command"),
                                       "janela": sess.record.get("window_note")}
            else:
                proc, cmd = launch_visible(build_dir, out_dir, args.port)
                r.proc = proc
                extra["lancamento"] = {"comando": cmd, "pid": proc.pid}
            print("jogo no ar; digite `mark <texto>` para marcar, `fim` para encerrar.", flush=True)
        if args.attach and args.wait_port > 0:
            print(f"aguardando o jogo na porta {args.port} (ate {args.wait_port:g}s)...", flush=True)
            wait_for_port(args.port, args.wait_port)
        reason = r.loop()
    except KeyboardInterrupt:
        reason = "ctrl_c"
    except Exception as exc:  # noqa: BLE001
        reason = f"erro: {exc!r}"
        print(f"ERRO: {exc!r}", file=sys.stderr)
    finally:
        if args.launch and not args.keep_game:
            try:
                if r.session is not None:
                    shutdown = r.session.shutdown()
                elif r.proc is not None and r.proc.poll() is None:
                    try:
                        AS.send_command(args.port, {"id": 1, "cmd": SHUTDOWN_CMD}, timeout=5.0)
                    except OSError:
                        pass
                    try:
                        r.proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        r.proc.kill()
                        r.proc.wait(timeout=10)
                    shutdown = {"exit_code": r.proc.returncode}
            except Exception as exc:  # noqa: BLE001
                shutdown = {"erro": repr(exc)}
        saves_after = preflight_saves() if args.launch else {}
        extra.update({"motivo_fim": reason, "shutdown": shutdown,
                      "saves_sha256_depois": saves_after,
                      "saves_inalterados": (saves_before == saves_after) if args.launch else None,
                      "iso_offset_lba_votos": getattr(iso, "offset_votes", None)})
        r.emit([{"type": "fim", "motivo": reason}])
        r.write_summary(final=True, extra=extra)
        r.close()
        print(f"resumo: {out_dir / 'resumo.json'} (motivo: {reason})", flush=True)
    return 0 if not reason.startswith("erro") else 1


if __name__ == "__main__":
    sys.exit(main())

"""Motor comum das receitas de golpes dos lutadores do EX2 (Hayate, Blanka, Kairi): as rotinas do overlay do EX2 sao traduzidas
por ex2_translate.py, colocadas nas areas livres do overlay do slot e gravadas num cabecalho C, com as trocas guardadas.

O que e de um lutador fica no modulo dele (hayate_moves_recipe.py e o molde), passado aqui como `S`:
EX2_ID, SLOT, REGIONS, UNITS, TABLES, TABS, COMMANDS, ASM (ASM_COMMON mais o que e dele), ASM_CONSTS, HIT_RECORDS, MOTION,
MOTION_EX2, CALLS, GLOBALS, EXTRA_FIELDS, OVERRIDES, ANIM_MAP, NAME, PREFIX, HEADER_PATH, DEFINES e patches(where, labels).
Opcionais: TRANSLATOR (o tradutor; o de ex2_patch.py entende objetos) e COMMAND_TYPES(lado), para as tabelas do tipo "cmd" (comandos
do EX2 lidos pela decisao traduzida): {endereco do comando no EX2: tipo novo}. EXE_UNITS: rotinas do executavel do EX2 traduzidas
junto, com EXE_CALLS {chamada: nome ou endereco} e EXE_OVERRIDES.

ANIM_MAP: as rotinas somam a forca do golpe ao id da animacao (0x31E + forca), e os ids servidos nao sao seguidos. Com ele o
codigo continua com os ids do EX2 e as rotinas locais que pedem animacao consultam a tabela ANIM_MAP."""
import argparse
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import ex2_anims as A  # noqa: E402
import ex2_formats as X  # noqa: E402
import ex2_hits as H  # noqa: E402
import ex2_to_alpha as C  # noqa: E402
import ex2_translate as T  # noqa: E402
import sagat_special_recipe as SP  # noqa: E402  (montador)

OVL_BASE = (0x80043000, 0x8008CA00)
SIDE_DELTA = 0x49A00
EX2_BASE = 0x8002C000
MOTION_WORDS = 11

# --- Executavel do alpha ----------------------------------------------------------------------------------------------
EXE = {
    "F_SETANIM": 0x801154EC, "F_SETANIM2": 0x80115524, "F_ANIM": 0x80115574, "F_ANIMAT": 0x801157A4, "F_ADV": 0x8011618C,
    "F_POSTURE": 0x80159E44, "F_VEL": 0x80159E90, "F_ZERO": 0x80159F18, "F_INTEG": 0x80159F3C, "F_CLAMP": 0x8015A080,
    "F_SCRIPT": 0x8015A0E8, "F_TURN": 0x8015A180, "F_FACE": 0x8015A428, "F_POS": 0x8015AFEC, "F_DAMAGE": 0x8015C054,
    "F_FX": 0x8015CF38, "F_LAND": 0x8015D040, "F_CROUCH": 0x8015D238, "F_WALK": 0x8015D2BC, "F_JUMP": 0x8015D30C,
    "F_LAND2": 0x8015D368, "F_LANDED": 0x8015D3A8, "F_LANDBONE": 0x8015D3F0, "F_WRONGSIDE": 0x8015D474,
    "F_ATTACK": 0x8015D494, "F_CHAIN": 0x8015D584, "F_PERM": 0x8015D718, "F_NEAR": 0x8015DAB8, "F_REACH": 0x8015DE60,
    "F_SETMODE": 0x8015E12C, "F_RECOVER": 0x8015E188, "F_MATCH": 0x8015830C, "F_MASH": 0x80158194,
    "F_VOICE": 0x80168788, "F_SFX": 0x801690D4, "F_SHAKE": 0x8012C288, "F_SIN": 0x8019C0B8, "F_COS": 0x8019C184,
    "F_EFFECT": 0x80123BA8, "F_PIVOT": 0x8015A50C, "F_SPIN": 0x8015A600, "F_BEHIND": 0x8015DDC4, "F_HANDS": 0x801170D8,
    "F_RAND": 0x80123910, "F_LIGHT": 0x80150470, "F_POOL2": 0x80123A94, "F_PART": 0x8015C000,
}
CALLS = {                                   # EX2 -> alpha
    0x8013DC14: "F_SETANIM", 0x8013DC48: "F_SETANIM2", 0x8013DC94: "F_ANIM", 0x8013DEC8: "F_ANIMAT",
    0x8013ECEC: "adv", 0x801A78B0: "integ", 0x801A7B18: "script",               # com a escala de tempo
    0x801A76B4: "F_POSTURE", 0x801A776C: "F_VEL", 0x801A788C: "F_ZERO", 0x801A7AB0: "F_CLAMP", 0x801A7C64: "F_TURN",
    0x801A80CC: "F_FACE", 0x801A8CF4: "F_POS", 0x801AB434: "F_LAND", 0x801ABB60: "F_CROUCH", 0x801ABC0C: "F_WALK",
    0x801ABC5C: "F_JUMP", 0x801ABCB4: "F_LAND2", 0x801ABCF0: "F_LANDED", 0x801ABD30: "F_LANDBONE",
    0x801ABDB8: "F_WRONGSIDE", 0x801ABDD8: "F_ATTACK", 0x801ABF00: "F_CHAIN", 0x801AC5B4: "F_NEAR",
    0x801ACA50: "F_REACH", 0x801AD180: "F_SETMODE", 0x801AD1D4: "F_RECOVER", 0x801B6488: "F_VOICE",
    0x801B6B04: "sfx", 0x80152C84: "F_SHAKE", 0x801C7298: "F_SIN", 0x801C7368: "F_COS",
    0x801A9ED4: "damage", 0x801AB804: "gb_pay", 0x8017ED14: "super_fx", 0x80031BAC: "effect", 0x80031CA0: "spark",
    0x80144470: "F_EFFECT",                  # o clarao dos supers, criado direto (tipo 8)
    0x80031C2C: T.ZERO,                      # corte em tela do Orochi (objeto 0x42, desenhado pelo overlay do EX2)
    0x80133170: T.ZERO,                      # modo de partida do EX2 (dupla)
    0x8017122C: "gb_ball",                   # bola do Guard Break
    0x801AB6E4: None, 0x801B63A0: None,      # marca do combo Excel; cala o adversario
    0x801AB8C4: None, 0x801AB960: None,      # escurece e clareia a tela
    0x801BC944: None, 0x801BC94C: None,      # vazias no EX2
}
GB_BALL_BONES = 0x801B2394                   # executavel do alpha: BYTE[id] = osso da bola do Guard Break de cada lutador


def gb_ball(bone, owner):
    """ASM_CONSTS da bola e das particulas do Guard Break. bone: o osso do EX2 (0x801D43F4 + 8 * id, ultimo campo); owner: um
    lutador do alpha com esse osso na tabela GB_BALL_BONES, que e como o objeto da bola o escolhe."""
    return {"GB_BONE": bone, "GB_OWNER": owner, "GB_MATRIX": 0x1FC + 0xC0 * bone}


GLOBALS = {0x801E6670 + k: 0x801D39B8 + k for k in range(0, 0x78)}
GLOBALS[0x801E5FBA] = 0x801D1FD2             # distancia entre os lutadores
EXTRA_FIELDS = {0x15C2: 0x1474, 0x1E2: 0x1476}

# Rotinas locais que todo lutador usa: despacho com a escala de tempo, avanco da animacao, dano, faisca, clarao dos supers
ASM_COMMON = """
ndispatch:                          # entrada 0: normais, com a escala de tempo em 100 no comeco
    lbu   v0, 5(a0)
    addiu v1, zero, 100
    bnez  v0, nd_go
    addiu v0, zero, 1
    sh    v1, 0x1474(a0)
    sb    zero, 0x1476(a0)
    sb    v0, 0x1477(a0)
nd_go:
    j     normals
    nop
sdispatch:                          # entradas 2 e 3: especiais e arremessos (tabelas do overlay)
    lui   v1, %hi(SPECIALS)
    j     sd_go
    addiu v1, v1, %lo(SPECIALS)
tdispatch:
    lui   v1, %hi(THROWS)
    addiu v1, v1, %lo(THROWS)
sd_go:
    lbu   v0, 5(a0)
    addiu t0, zero, 100
    bnez  v0, sd_run
    addiu t1, zero, 1
    sh    t0, 0x1474(a0)
    sb    zero, 0x1476(a0)
    sb    t1, 0x1477(a0)
sd_run:
    lbu   v0, 0x1517(a0)
    nop
    sll   v0, v0, 2
    addu  v0, v0, v1
    lw    v0, 0(v0)
    nop
    jr    v0
    nop
steps:                              # a0 = lutador; v0 = passos deste quadro (EX2 0x8013ED7C)
    lbu   v0, 0x1512(a0)            # agarrado (modo 0x1D) = o adversario: os campos da escala nao sao dele
    addiu v1, zero, 0x1d
    beq   v0, v1, st_other
    addiu t0, zero, 1
    lh    v0, 0x1da(a0)
    addiu v1, zero, -1
    beq   v0, v1, st_end            # o primeiro quadro de uma animacao sempre anda um
    addiu t0, zero, 1
    lhu   v0, 0x1474(a0)
    lbu   v1, 0x1476(a0)
    move  t0, zero
    addu  v0, v0, v1
st_loop:
    sltiu v1, v0, 100
    bnez  v1, st_keep
    nop
    addiu v0, v0, -100
    beq   zero, zero, st_loop
    addiu t0, t0, 1
st_keep:
    sb    v0, 0x1476(a0)
st_end:
    sb    t0, 0x1477(a0)
st_other:
    jr    ra
    move  v0, t0
adv:                                # avanca a animacao
    addiu sp, sp, -0x20
    sw    ra, 0x1c(sp)
    sw    s0, 0x10(sp)
    jal   steps
    move  s0, a0
    beq   zero, zero, repeat
    addiu v1, zero, F_ADV_LO
integ:                              # integra a velocidade tantas vezes quantas a animacao andou
    addiu sp, sp, -0x20
    sw    ra, 0x1c(sp)
    sw    s0, 0x10(sp)
    move  s0, a0
    lbu   t0, 0x1512(s0)
    addiu v1, zero, 0
    addiu t1, zero, 0x1d
    beq   t0, t1, repeat            # o adversario agarrado: uma vez por quadro
    addiu v0, zero, 1
    lbu   v0, 0x1477(s0)
    nop
repeat:                             # v0 = vezes; v1 != 0: F_ADV, senao F_INTEG
    sw    s1, 0x14(sp)
    sw    s2, 0x18(sp)
    move  s1, v0
    move  s2, v1
rp_loop:
    beqz  s1, rp_end
    addiu s1, s1, -1
    beqz  s2, rp_integ
    nop
    jal   F_ADV
    move  a0, s0
    beq   zero, zero, rp_loop
    nop
rp_integ:
    jal   F_INTEG
    move  a0, s0
    beq   zero, zero, rp_loop
    nop
rp_end:
    lw    ra, 0x1c(sp)
    lw    s0, 0x10(sp)
    lw    s1, 0x14(sp)
    lw    s2, 0x18(sp)
    jr    ra
    addiu sp, sp, 0x20
script:                             # roteiro de velocidade {quadro, v}: anda e integra (a0, a1 tabela, a2 indice)
    addiu sp, sp, -0x28
    sw    ra, 0x20(sp)
    sw    s0, 0x10(sp)
    sw    s1, 0x14(sp)
    sw    s2, 0x18(sp)
    sw    s3, 0x1c(sp)
    move  s0, a0
    move  s1, a1
    jal   steps
    move  s2, a2
    move  s3, v0
sc_loop:
    beqz  s3, sc_end
    addiu s3, s3, -1
    move  a0, s0
    move  a1, s1
    jal   F_SCRIPT
    move  a2, s2
    beq   zero, zero, sc_loop
    nop
sc_end:
    lw    ra, 0x20(sp)
    lw    s0, 0x10(sp)
    lw    s1, 0x14(sp)
    lw    s2, 0x18(sp)
    lw    s3, 0x1c(sp)
    jr    ra
    addiu sp, sp, 0x28
sfx:                                # som: o alpha nao tem o 0x3B do EX2 (o corte do Kamaitachi)
    addiu v0, zero, 0x3b
    bne   a1, v0, sf_go
    nop
    addiu a1, zero, 0xa
sf_go:
    j     F_SFX
    nop
damage:                             # a0 = quem apanha; o registro (+0x72 de quem bate) vira a vaga no PAC
    lw    v0, 0x6c(a0)
    lui   v1, %hi(REC_MAP)
    lbu   t0, 0x72(v0)
    addiu v1, v1, %lo(REC_MAP)
    addu  v1, v1, t0
    lbu   v1, 0(v1)
    j     F_DAMAGE
    sb    v1, 0x72(v0)
spark:                              # faisca do arremesso no osso a1 de a0
    sll   v0, a1, 1
    addu  v0, v0, a1
    sll   v0, v0, 6
    addu  a2, a0, v0
    addiu a2, a2, 0x244
    move  a0, zero
    j     F_FX
    move  a1, zero
gb_ball:                            # EX2 0x8017122C: a bola do Guard Break (alpha 0x80140CEC, que usa o id do dono do slot)
    addiu sp, sp, -0x18
    sw    ra, 0x14(sp)
    jal   F_POOL2
    sw    a0, 0x10(sp)
    lw    a0, 0x10(sp)
    lw    ra, 0x14(sp)
    beqz  v0, gl_end
    addiu sp, sp, 0x18
    addiu v1, zero, 1
    sb    v1, 0(v0)
    addiu v1, zero, 0x10
    sb    v1, 2(v0)
    addiu v1, zero, GB_OWNER
    sb    v1, 3(v0)
    sw    a0, 0xb8(v0)
gl_end:
    jr    ra
    nop
gb_pay:                             # EX2 0x801AB804: o Guard Break paga 50 e junta as particulas no osso da bola
    lw    v0, 0x68(a0)
    addiu v1, zero, 0xff
    lbu   v0, 0x1514(v0)
    nop
    beq   v0, v1, gp_end
    lui   v0, 0x801d
    lhu   v0, 0x39c4(v0)
    lbu   v1, 0x1515(a0)
    beqz  v0, gp_end
    sltiu v0, v1, 0x32
    beqz  v0, gp_sub
    addiu v1, v1, -0x32
    move  v1, zero
gp_sub:
    sb    v1, 0x1515(a0)
gp_end:                             # no lugar dos efeitos 0x19 e 0x2A do EX2, as do Guard Break do alpha
    addiu a0, a0, GB_MATRIX
    j     F_PART
    addiu a1, zero, 0x1c
super_fx:                           # EX2 0x8017ED14 (cena do nivel 3): o clarao dos supers, que debita os 50 finais
    lhu   a1, 0x70(a0)
    addiu a0, zero, 8
    andi  a1, a1, 1
    move  a2, zero
effect:                             # a0 = tipo, a1 = +3, a2 = matriz do osso ou 0. So os tipos que o alpha tem
    addiu v0, zero, 8
    beq   a0, v0, ef_go
    nop
    bnez  a0, ef_none
    nop
ef_go:
    addiu sp, sp, -0x20
    sw    ra, 0x1c(sp)
    sw    a0, 0x10(sp)
    sw    a1, 0x14(sp)
    jal   F_EFFECT
    sw    a2, 0x18(sp)
    lw    a0, 0x10(sp)
    lw    a1, 0x14(sp)
    lw    a2, 0x18(sp)
    lw    ra, 0x1c(sp)
    beqz  v0, ef_end
    addiu sp, sp, 0x20
    addiu v1, zero, 1
    sb    v1, 0(v0)
    sb    a0, 2(v0)
    sb    a1, 3(v0)
    sh    zero, 8(v0)
    sh    zero, 0xa(v0)
    addiu v1, zero, 7
    beqz  a2, ef_end
    sh    v1, 0x3a(v0)
    lhu   v1, 0x14(a2)
    lhu   a0, 0x18(a2)
    lhu   a1, 0x1c(a2)
    sh    v1, 0x3a(v0)
    sh    a0, 0x3e(v0)
    sh    a1, 0x42(v0)
ef_end:
    jr    ra
    nop
ef_none:
    jr    ra
    move  v0, zero
"""


class RecipeError(ValueError):
    pass


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def load_files(S):
    ex2_pac = C.read_disc(C.DISC_E, X.pac_path(S.EX2_ID))
    slot_pac = C.read_disc(C.DISC_A, f"PL/P{S.SLOT:02X}.PAC")
    return {"ex2_ovl": C.read_disc(C.DISC_E, f"OVL/PL{S.EX2_ID:02X}_1.OVL"), "ex2_pac": ex2_pac, "slot_pac": slot_pac,
            "ovl": tuple(C.read_disc(C.DISC_A, f"OVL{d}/PL{S.SLOT:02X}_{n}.OVL") for d, n in (("", 1), ("2", 2))),
            "exe_e": C.read_disc(C.DISC_E, C.EXE_E) if getattr(S, "EXE_UNITS", ()) else None,
            "common": C.read_disc(C.DISC_E, C.COMMON_BANK), "exe_a": C.read_disc(C.DISC_A, C.EXE_A)}


def served_sources(S, files):
    """{id servido no PAC: animacao do EX2 que o conversor diz mostrar nele} (Ex2Pac.ex2_of). Duas animacoes do EX2 com o
    mesmo registro (0x304 e 0x305) dividem um id so, e o conversor guarda a do mapa."""
    key = (S.EX2_ID, S.SLOT)
    mapping = A.MAPPINGS[key]
    _s0, _poses, _redirects, info = A.build_bank(files["slot_pac"], files["ex2_pac"], mapping, A.SPLITS.get(key),
                                                 A.EXTRA_ALIASES[key], files["common"], A.EXTRA_ALIASES_LAST.get(key, ()))
    out = {int(s, 16): int(c, 16) for c, s in info["servido"].items()}
    out.update({int(i, 16): int(e, 16) for i, e in info["extras"].items()})
    out.update({slot: ex2 for slot, ex2 in mapping.items() if slot >= 0x300})
    return out


def moves_inputs(S, files):
    """({id de animacao do EX2: id servido no PAC}, {registro do EX2: vaga})."""
    key = (S.EX2_ID, S.SLOT)
    mapping = A.MAPPINGS[key]
    _s0, _poses, redirects, info = A.build_bank(files["slot_pac"], files["ex2_pac"], mapping, A.SPLITS.get(key),
                                                A.EXTRA_ALIASES[key], files["common"], A.EXTRA_ALIASES_LAST.get(key, ()))
    _s6, _s7, hit = H.build_hits(files["slot_pac"], files["ex2_pac"], mapping, info, redirects, H.rules_for(*key))
    served = {int(k, 16): int(v, 16) for k, v in info["servido"].items()}
    extras = {int(v, 16): int(k, 16) for k, v in info["extras"].items()}
    ids = {}
    for a in X.decode_anims(files["ex2_pac"]):
        c = a["id"] if a["same"] is None else a["same"]
        ids[a["id"]] = extras.get(a["id"], served[c])
    return ids, hit["registros_arremesso"]


class Recipe:
    """Palavras de um lado: {nome: (endereco, palavras)} e as trocas guardadas."""

    def __init__(self, S, side, files, ids, recs):
        self.S = S
        self.side, self.d = side, SIDE_DELTA * side
        self.ids, self.recs, self.ovl = ids, recs, files["ex2_ovl"]
        self.slot_ovl, self.exe = files["ovl"][0], files["exe_e"]
        self._build()

    def _place(self, name, size):
        for r in self.free:
            if r[1] - r[0] >= size:
                at = r[0]
                r[0] += size + (-size % 4)
                self.where[name] = at
                return at
        raise RecipeError(f"{name}: sem espaco para {size} bytes (livres: {[r[1] - r[0] for r in self.free]})")

    def _build(self):
        S = self.S
        self.free = [[a + self.d, b + self.d] for a, b in S.REGIONS]
        self.where, self.blocks, self.logs = {}, {}, {}
        later = ["REC_MAP", "ANIM_MAP", "COMMAND_ROWS", *S.symbols(self.d), *S.TABS, *(f"tab_{a:08X}" for a in S.TABLES), *(u.name for u in (*S.UNITS, *getattr(S, "EXE_UNITS", ())))]
        dummy = {**EXE, **{k: 0x80040000 for k in later}, **S.ASM_CONSTS, "F_ADV_LO": 1}
        local_words, _ = SP.asm(S.ASM, 0x80040000, dummy)
        local_at = self._place("locais", 4 * len(local_words))
        exe_units = getattr(S, "EXE_UNITS", ())
        for u in sorted((*S.UNITS, *exe_units), key=lambda u: u.start - u.end):
            self._place(u.name, u.end - u.start)
        tables = {}
        for start, (size, kind, unit) in S.TABLES.items():
            tables[start] = {"size": size, "dest": self._place(f"tab_{start:08X}", size), "code": kind == "code", "unit": unit}
            if kind == "code":
                n = size // 4
                tables[start]["targets"] = [u32(self.ovl, start - EX2_BASE + 4 * k) for k in range(n)]
        for name, t in S.TABS.items():
            self._place(name, 2 * len(t))
        nrec = max(S.HIT_RECORDS) + 1
        self._place("REC_MAP", nrec)
        if S.ANIM_MAP:
            self._place("ANIM_MAP", 2 * (max(self.ids) - 0x2FF))
        self._place("COMMAND_ROWS", 12 * (len(S.COMMANDS) + 1))
        syms = {**EXE, **S.ASM_CONSTS, **self.where,
                **{k: self.where[v] if isinstance(v, str) else v for k, v in S.symbols(self.d).items()}, "F_ADV_LO": 1}
        words, labels = SP.asm(S.ASM, local_at, syms)
        self.labels = labels
        self.blocks["locais"] = (local_at, words)
        calls = {k: v if v in (None, T.ZERO) or isinstance(v, int) else EXE.get(v) or labels.get(v) or self.where[v] for k, v in S.CALLS.items()}
        tr = getattr(S, "TRANSLATOR", T.Translator)(self.ovl, EX2_BASE, calls, tables, S.GLOBALS, {i: i for i in range(0x300, 0x400)} if S.ANIM_MAP else self.ids,
                          S.EXTRA_FIELDS, S.OVERRIDES)
        for u in S.UNITS:
            tr.log = []
            self.blocks[u.name] = (self.where[u.name], tr.translate(u, self.where[u.name]))
            self.logs[u.name] = tr.log
        if exe_units:
            local = {k: self.where.get(v, v) for k, v in S.EXE_CALLS.items()}
            tr = T.Translator(self.exe[0x800:], 0x80130000, local, {}, {}, {}, overrides=S.EXE_OVERRIDES)
            for u in exe_units:
                self.blocks[u.name] = (self.where[u.name], tr.translate(u, self.where[u.name]))
        for start, (size, kind, _unit) in S.TABLES.items():
            raw = bytearray(self.ovl[start - EX2_BASE:start - EX2_BASE + size])
            if kind == "code":
                raw = bytearray(b"".join(struct.pack("<I", self._code(t)) for t in tables[start]["targets"]))
                for k, name in S.TABLE_LOCALS.get(start, {}).items():     # entradas que passam antes por uma rotina local
                    struct.pack_into("<I", raw, 4 * k, labels[name])
            elif kind == "anim" and not S.ANIM_MAP:
                for o in range(0, size, 2):
                    i = struct.unpack_from("<H", raw, o)[0]
                    struct.pack_into("<H", raw, o, self.ids[i] if i >= 0x300 else i)
            elif kind == "cmd":
                for a, t in S.COMMAND_TYPES(self.side).items():
                    struct.pack_into("<H", raw, a - start, t)
            elif kind == "chain":                            # cadeias: {quadro, botoes, chao/ar, animacao, quadro inicial, estado}
                for o in range(6, size, 12):
                    i = struct.unpack_from("<H", raw, o)[0]
                    struct.pack_into("<H", raw, o, self.ids[i] if i >= 0x300 else i)
            self._data(f"tab_{start:08X}", raw)
        for name, t in S.TABS.items():
            self._data(name, struct.pack(f"<{len(t)}H", *t))
        self._data("REC_MAP", bytes(self.recs.get(k, 0) for k in range(nrec)))
        rows = b"".join(struct.pack("<IBBHBBBB", self.where[tab], state, perm, ctr, bar, gain, bits, zero - 0x1300 if zero >= 0x1300 else zero)
                        for state, ctr, tab, perm, bar, gain, bits, zero in S.COMMANDS)
        self._data("COMMAND_ROWS", rows + bytes(12))
        d = self.d
        if S.ANIM_MAP:
            self._data("ANIM_MAP", b"".join(struct.pack("<H", self.ids.get(i, 0x300)) for i in range(0x300, max(self.ids) + 1)))
        self.used = set(self.ids) if S.ANIM_MAP else {int(w.split()[1], 16) for log in self.logs.values() for _p, w in log if w.startswith("animacao")}
        self.used |= {i for a, (size, kind, _u) in S.TABLES.items() if kind in ("anim", "chain")
                      for o in (range(0, size, 2) if kind == "anim" else range(6, size, 12))
                      for i in struct.unpack_from("<H", self.ovl, a - EX2_BASE + o) if i >= 0x300}
        self.motion = [(S.MOTION + d + 4 * k, u32(self.ovl, S.MOTION_EX2 - EX2_BASE + 4 * k),
                        u32(self.slot_ovl, S.MOTION - OVL_BASE[0] + 4 * k)) for k in range(MOTION_WORDS)]
        self.motion = [m for m in self.motion if m[1] != m[2]]
        self.patches = [(a + d, new, old + d if 0x80000000 <= old < 0xFFFFFFFF else old) for a, new, old in S.patches(self.where, labels)]

    def _data(self, name, raw):
        raw = bytes(raw) + bytes(-len(raw) % 4)
        self.blocks[name] = (self.where[name], list(struct.unpack(f"<{len(raw) // 4}I", raw)))

    def _code(self, t):
        for u in self.S.UNITS:
            if u.start <= t < u.end:
                return self.where[u.name] + t - u.start
        if t == 0:
            return 0
        raise RecipeError(f"ponteiro 0x{t:08X} fora das rotinas traduzidas")

    def runs(self):
        """[(endereco, palavras)] em ordem, juntando blocos vizinhos."""
        out = []
        for at, words in sorted(self.blocks.values()):
            if out and out[-1][0] + 4 * len(out[-1][1]) == at:
                out[-1][1].extend(words)
            else:
                out.append((at, list(words)))
        return out


def build(S, files):
    ids, recs = moves_inputs(S, files)
    return [Recipe(S, s, files, ids, recs) for s in (0, 1)], ids, recs


def check(S, files):
    problems = []
    recipes, _ids, _recs = build(S, files)
    for r in recipes:
        ovl, base = files["ovl"][r.side], OVL_BASE[r.side]
        for addr, _new, old in r.patches + r.motion:
            if u32(ovl, addr - base) != old:
                problems.append(f"lado {r.side + 1}: 0x{addr:08X} nao tem 0x{old:08X}")
        spans = sorted((at, at + 4 * len(w)) for at, w in r.blocks.values())
        for (a, b), (c, _d) in zip(spans, spans[1:]):
            if b > c:
                problems.append(f"lado {r.side + 1}: blocos sobrepostos em 0x{c:08X}")
        for a, b in spans:
            if not any(x + r.d <= a and b <= y + r.d for x, y in S.REGIONS):
                problems.append(f"lado {r.side + 1}: bloco 0x{a:08X} fora das areas livres")
    a, b = recipes
    for name in a.blocks:                    # os dois lados so diferem pelos enderecos do overlay
        if b.blocks[name][0] != a.blocks[name][0] + SIDE_DELTA or len(b.blocks[name][1]) != len(a.blocks[name][1]):
            problems.append(f"{name}: lados diferentes")
    return problems


def emit_header(S, files):
    p, up, cap = S.PREFIX, S.PREFIX.upper(), S.PREFIX.capitalize()
    guard = f"{S.NAME.upper()}_MOVES_RECIPE_H"
    recipes, ids, recs = build(S, files)
    out = [f"/* Gerado por tools/{S.NAME}_moves_recipe.py: nao editar. */", f"/* {S.TITLE} */",
           f"#ifndef {guard}", f"#define {guard}", "", "#include <stdint.h>", "",
           f"typedef struct {{ uint32_t addr, value, old; }} {cap}Patch;",
           f"typedef struct {{ uint32_t addr, words; const uint32_t* data; }} {cap}Run;",
           f"typedef struct {{ uint16_t ex2, id; }} {cap}Anim;", ""]
    out.append("/* Ids que o codigo cita: o plugin so grava se o PAC convertido os serve do mesmo jeito. */")
    shown = served_sources(S, files)
    pairs = [f"{{0x{shown[i]:X}u, 0x{i:X}u}}" for i in sorted({i for e, i in ids.items() if e in recipes[0].used})]
    out.append(f"static const {cap}Anim {p}_anims[{len(pairs)}] = {{")
    out += ["    " + ", ".join(pairs[k:k + 6]) + "," for k in range(0, len(pairs), 6)] + ["};", ""]
    nrec = max(S.HIT_RECORDS) + 1
    out.append(f"static const uint8_t {p}_records[{nrec}] = {{{', '.join(str(recs.get(k, 0)) for k in range(nrec))}}};")
    out += S.DEFINES
    out.append("")
    for r in recipes:
        n = r.side + 1
        runs = r.runs()
        for k, (at, words) in enumerate(runs):
            out.append(f"static const uint32_t {p}_run{n}_{k}[{len(words)}] = {{   /* 0x{at:08X} */")
            out += ["    " + ", ".join(f"0x{w:08X}u" for w in words[j:j + 8]) + "," for j in range(0, len(words), 8)]
            out.append("};")
        out.append(f"static const {cap}Run {p}_runs_side{n}[{len(runs)}] = {{")
        out += [f"    {{0x{at:08X}u, {len(w)}u, {p}_run{n}_{k}}}," for k, (at, w) in enumerate(runs)] + ["};"]
        out.append(f"static const {cap}Patch {p}_patches_side{n}[{len(r.patches)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{v:08X}u, 0x{o:08X}u}}," for a, v, o in r.patches] + ["};"]
        out.append(f"static const {cap}Patch {p}_motion_side{n}[{len(r.motion)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{v:08X}u, 0x{o:08X}u}}," for a, v, o in r.motion] + ["};", ""]
    out.append(f"#ifdef {up}_BLOCKS   /* so para tools/xc_variant_images.py: {{endereco, palavras, 1 = codigo}} */")
    for r in recipes:
        code = {"locais"} | {u.name for u in (*S.UNITS, *getattr(S, "EXE_UNITS", ()))}
        rows = [(at, len(w), int(name in code)) for name, (at, w) in sorted(r.blocks.items(), key=lambda kv: kv[1][0])]
        out.append(f"static const uint32_t {p}_blocks_side{r.side + 1}[{len(rows)}][3] = {{")
        out += [f"    {{0x{at:08X}u, {n}u, {c}u}}," for at, n, c in rows] + ["};"]
    out.append("#endif")
    out.append("#endif")
    return "\n".join(out) + "\n"


def main(S, argv=None):
    ap = argparse.ArgumentParser(description=S.__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=("check", "header", "list"))
    ap.add_argument("out", nargs="?", type=Path, default=S.HEADER_PATH)
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    files = load_files(S)
    if args.mode == "list":
        (r, _), _ids, _recs = build(S, files)
        for name, (at, words) in sorted(r.blocks.items(), key=lambda kv: kv[1][0]):
            print(f"0x{at:08X} {4 * len(words):5} {name}")
        print("livres:", [hex(b - a) for a, b in r.free])
        for name, log in r.logs.items():
            for p, what in log:
                print(f"  {name} 0x{p:08X}: {what}")
        return 0
    problems = check(S, files)
    for p in problems:
        print("PROBLEMA:", p)
    if args.mode == "header" and not problems:
        text = emit_header(S, files)
        args.out.write_text(text, encoding="utf-8", newline="\n")
        print(f"gravado {args.out} ({len(text)} bytes, crc {zlib.crc32(text.encode()):08X})")
    if not problems:
        print("receita conferida: OK")
    return 1 if problems else 0


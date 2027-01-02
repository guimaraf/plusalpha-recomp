"""Receita dos golpes do Kairi: cada rotina do EX2 e a traduzida rodam no simulador MIPS com o mesmo estado sorteado; as
chamadas, os campos dos dois lutadores, os globais e os objetos tem de sair iguais, descontados o mapa de campos e as trocas
manuais (OVERRIDES), cada uma citada abaixo. Os campos comparados saem da propria analise de fluxo do tradutor. Tambem confere
a decisao dos comandos, as magias (ball_in, aura_in, make_in), o cabecalho em dia e a textura de kairi_model.c. Precisa dos
discos. Ficam fora do diferencial as rotinas que so desenham pelo GTE (FAR_GTE)."""
import random
import re
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "model_view2")]

import test_hayate_moves_recipe as HT  # noqa: E402  (simulador com as cargas desalinhadas e constantes)

try:
    import ex2_formats as X
    import ex2_patch as P
    import ex2_translate as T
    import kairi_moves_recipe as R
    HAVE = R.M.C.DISC_A.is_file() and R.M.C.DISC_E.is_file()
except Exception:                                            # pragma: no cover
    HAVE = False

EX2_F, EX2_STEP, ALPHA_F, ALPHA_STEP, OBJ = HT.EX2_F, HT.EX2_STEP, HT.ALPHA_F, HT.ALPHA_STEP, HT.OBJ
SELF = 0x80320000                                            # o objeto da magia testada, no mesmo lugar nos dois
ROW = 0x80330000                                             # a linha de parametros dele ({velocidade, duracao, registro, raio})
FAR_GTE = ("trail", "ball_sphere", "aura_draw")              # RTPS e MVMVA com outros vetores: o simulador nao tem
MODEL_C = HERE.parents[1] / "extra_mods" / "extra_characters" / "kairi" / "kairi_model.c"
NARGS = {**HT.NARGS, "F_PIVOT": 2, "F_SPIN": 4, "F_HANDS": 3, "F_BEHIND": 1, "F_MASH": 3, "F_RAND": 0, "F_FX": 3, "F_BALL": 4,
         "F_MATCH": 4, "F_SLOT": 1, "F_LAND": 1, "perm": 3, "three": 2, "dive": 1, "mouryo": 1, "make_in": 2, "ball_make": 2,
         "trail": 2, "ball_sphere": 2, "aura_draw": 1, "SETFT4": 1, "SETSEMI": 2}
ANIM_ARG = ("F_ANIM", "F_SETANIM", "F_SETANIM2", "F_ANIMAT")
# globais comparados: {EX2: alpha}; os da luta e os da camera que a receita liga
STATE_GLOBALS = [0x801E6670 + k for k in range(0, 0x78)] + [0x801E5FBA, 0x801E5FBB] + [0x801E64E0 + k for k in (0, 7, 0x4E, 0x52, 0x56, 0x58)] + [
    0x801E6542, 0x801F4F03]                                  # o tempo da camera e a trava dela, no balao (throw_p)
# globais que as trocas manuais fixam: o EX2 e posto no mesmo valor que o alpha assume
FIXED = {0x801E17E6: (2, 0),            # combo Excel / modo de partida
         0x801EEAB0: (1, 0),            # o mesmo (byte 9 = treino do EX2)
         0x801E7992: (1, 0)}            # camera (0x80031844)
ACCESS = {0x20: 1, 0x24: 1, 0x28: 1, 0x21: 2, 0x25: 2, 0x29: 2, 0x23: 4, 0x2B: 4, 0x22: 4, 0x26: 4, 0x2A: 4, 0x2E: 4}


def object_field(off, aura):
    """Campo do objeto do EX2 -> alpha (P.OBJ_FIELDS; a area de desenho comeca em 0xD8 no EX2 e 0xB4 no alpha)."""
    if aura and off == 0xC2:
        return R.AURA_RADIUS                                 # troca "raio da aura": 16 bits
    if off >= P.OBJ_AREA_E:
        return off - P.OBJ_AREA_E + P.OBJ_AREA
    return P.OBJ_FIELDS.get(off, off)


@unittest.skipUnless(HAVE, "precisa dos discos")
class Moves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = R.M.load_files(R)
        (cls.r1, cls.r2), cls.ids, cls.recs = R.M.build(R, cls.files)
        cls.ex2_image = {R.EX2_BASE + k: b for k, b in enumerate(cls.files["ex2_ovl"])}
        cls.images = [cls.image(cls.r1), cls.image(cls.r2)]
        cls.units = {u.name: u for u in R.UNITS}
        cls.anims = {a["id"]: a for a in X.decode_anims(cls.files["ex2_pac"])}
        cls.shown = R.M.served_sources(R, cls.files)         # {id no alpha: animacao do EX2 que o PAC convertido mostra nele}
        cls.access = {u.name: cls.accesses(u) for u in R.UNITS}

    @staticmethod
    def image(rec):
        img = {}
        for at, words in rec.blocks.values():
            for k, b in enumerate(struct.pack(f"<{len(words)}I", *words)):
                img[at + k] = b
        return img

    @classmethod
    def accesses(cls, unit):
        """{"F" ou "O": {(campo do EX2, tamanho)}} das cargas e gravacoes da rotina, sem as instrucoes trocadas a mao."""
        tables = {a: {"code": True, "unit": u, "targets": [R.u32(cls.files["ex2_ovl"], a - R.EX2_BASE + 4 * k) for k in range(s // 4)]}
                  for a, (s, kind, u) in R.TABLES.items() if kind == "code"}
        tr = P.Translator(cls.files["ex2_ovl"], R.EX2_BASE, {}, tables, {}, {})
        unit.jump_targets = [a for t in tables.values() if t["unit"] == unit.name for a in t["targets"]]
        states, out = tr._flow(unit), {"F": set(), "O": set()}
        for p in range(unit.start, unit.end, 4):
            w = tr.word(p)
            op, rs, im = w >> 26, w >> 21 & 31, w & 0xFFFF
            kind = states.get(p, {}).get(rs)
            if op in ACCESS and kind in out and p not in R.OVERRIDES and im < 0x8000:
                off, size = im & ~3 if op in (0x22, 0x26, 0x2A, 0x2E) else im, ACCESS[op]
                if off == 0x70:                              # no alpha a meia palavra de cima e o campo +0x74 do EX2
                    size = min(size, 2)
                out[kind].add((off, size))
        return out

    def anim(self, i, alpha):
        """A animacao do EX2 (sem os apelidos de registro igual) que o id pedido mostra em cada lado."""
        if not 0x300 <= i < 0x400:
            return i
        if alpha:
            if i not in self.shown:
                return "sem animacao", i
            i = self.shown[i]
        if i not in self.anims:
            return "fora", i
        while self.anims[i]["same"] is not None:
            i = self.anims[i]["same"]
        return "anim", i

    # ------------------------------------------------------------------------------------------------- estado sorteado
    def value(self, rnd, off, size, name=""):
        v = rnd.getrandbits(8 * size)
        if off in (5, 6):
            v = rnd.randrange(12)
        elif off == 7:
            v = rnd.choice([0, 1, v])
        elif off == 0x1DA:
            v = rnd.choice(sorted(self.ids))
        elif off == 0x1E0:
            v = rnd.choice([rnd.randrange(0, 0x70), rnd.randrange(0, 0x20), 5, 0xB, 0x18, 0x1E, 0x2E])
        elif off == 0x17AF:                                   # indice das tabelas de despacho
            v = rnd.randrange({"specials": 12, "throws": 4}.get(name, 21))
        elif off == 0x1790 and size == 4:                     # as marcas que o mergulho pede
            v = rnd.choice([0x40000000, 0x40000000, v])
        elif off in (0x16F8, 0x1710):                         # forca guardada pelo comando: soma no id e na linha
            v = rnd.randrange(3)
        elif off == 0x17B0:
            v = rnd.randrange(4)
        elif off == 0x17AB:
            v = rnd.choice([0, 1, 3])
        elif off == 0x17AA:
            v = rnd.choice([0, 0x12, 0x13, 0x16, 0x1D, v])
        elif off == 0x17AD:
            v = rnd.choice([0, 49, 50, 149, 150, v])
        elif off in (0x76, 0x77):
            v = rnd.randrange(4)
        elif off in (8, 0xA, 0xC):
            v = rnd.choice([0, 1, 2, 3, 0x10])
        elif off in (0x14, 0x2C):
            v = rnd.choice([rnd.randrange(-0x400, 0x80) << 16, v]) & 0xFFFFFFFF
        elif off == 0x16:
            v = rnd.choice([0, 0xFF00, 0xFF80, 0xFF7F, 0xFE00, v])
        elif size == 4 and off >= 0x15C0:                     # contadores e marcas de golpe
            v = rnd.choice([0, 1, 2, 3, 5, 7, 0x10, 0x20, 0x40, 0xFFFFFFFF])
        return v

    def fighters(self, rnd, name):
        fields = sorted(self.access[name]["F"] | {(0x70, 2), (0x1DA, 2)}, key=lambda a: (-a[1], a[0]))
        state = {(who, off, size): self.value(rnd, off, size, name) for who in (0, 1) for off, size in fields}
        same = [i for i, a in sorted(self.ids.items()) if i == a]
        for who in (0, 1):
            state[who, 0x70, 2] = rnd.getrandbits(8) | rnd.choice([0, 0x4000])
        state[1, 0x1DA, 2] = rnd.choice(same)                # s11 copia a do adversario como numero
        return fields, state

    def table_name(self, rec, a, alpha):
        """Ponteiro para uma tabela do overlay, pelo endereco no EX2."""
        for start, (size, _kind, _unit) in R.TABLES.items():
            at = rec.where[f"tab_{start:08X}"] if alpha else start
            if at <= a < at + size:
                return "tabela", start + a - at
        return None

    def run_side(self, rec, name, alpha, seed, fields, state, objstate=None, params=None):
        """Roda a rotina `name` de um dos lados e devolve (chamadas, lutadores, globais, objetos e resposta)."""
        rnd = random.Random(seed)
        unit, side = self.units[name], rec.side
        aura = name.startswith("aura")
        sim = HT.Sim()
        base, step = (ALPHA_F, ALPHA_STEP) if alpha else (EX2_F, EX2_STEP)
        me, opp = base + step * side, base + step * (1 - side)
        fld = (lambda o: T.field(o, R.EXTRA_FIELDS)) if alpha else (lambda o: o)
        ofld = (lambda o: object_field(o, aura)) if alpha else (lambda o: o)
        glob = (lambda a: R.GLOBALS[a] if a in R.GLOBALS else a) if alpha else (lambda a: a)
        sim.mem.update(self.images[side] if alpha else self.ex2_image)
        for (who, off, size), v in state.items():
            if off == 0x1DA and alpha:
                v = self.ids[v]
            sim.poke((me, opp)[who] + fld(off), size, v)
        for a, b in ((me, opp), (opp, me)):
            sim.poke(a + 0x68, 4, b)
            sim.poke(a + 2, 1, 0 if alpha else R.EX2_ID)
        for a in STATE_GLOBALS + [0x801E5E52, 0x801F5494]:
            v = rnd.choice([0, 0, 1, 3, 5, rnd.getrandbits(8)])
            if a in (0x801E5E52, 0x801F5494):                # pausa e congelamento: quase sempre soltos
                v = 0 if rnd.random() < 0.9 else 0x20
            sim.poke(glob(a), 1, v)
        for a, (size, v) in FIXED.items():
            if not alpha:
                sim.poke(a, size, v)
        if not alpha and name.startswith("decide"):
            sim.poke(me + 0x17E6, 2, 0)
        sim.poke(glob(0x801E66E4), 1, rnd.randrange(8))
        scratch = [rnd.getrandbits(16) for _ in range(8)]
        for k, v in enumerate(scratch):
            sim.poke(0x1F800000 + 4 * k, 4, v)

        ids_of = {}
        if objstate is not None:
            for (off, size), v in objstate.items():
                sim.poke(SELF + ofld(off), 1 if alpha and off in P.OBJ_BYTES and not (aura and off == 0xC2) else size, v)
            sim.poke(SELF + ofld(0x70), 2, objstate.get((0x70, 2), 0) & ~1 | side)
            sim.poke(SELF + ofld(0x68), 4, opp)
            sim.poke(SELF + ofld(0xB4), 4, me)
            sim.poke(SELF + ofld(0xB8), 4, ROW)
            for k, v in enumerate(params):
                sim.poke(ROW + k, 1, v)
            for bone in (0x834, 0xB94):                        # as maos do dono (GTE): 9 rotacoes e a posicao
                at = me + fld(bone)
                for k in range(9):
                    sim.poke(at + 2 * k, 2, rnd.randrange(-4096, 4097))
                for k in range(3):
                    sim.poke(at + 0x14 + 4 * k, 4, rnd.randrange(-1000, 1000))
            for off in rnd.sample(range(0xF60, 0xF70), 8):     # contas da area de desenho
                sim.poke(SELF + ofld(P.OBJ_AREA_E) + off, 1, rnd.getrandbits(8))
            if name == "aura_touch":                           # o que acertou: uma vaga de bola do outro lado, ou outra coisa
                k = rnd.randrange(3)
                slot = (0x801DF158 + 0x2188 * (side ^ 1) if alpha else 0x801EECA8 + 0x21B0 * (side ^ 1))
                at = slot + (0x10C4 if alpha else 0x10D8) * k if k < 2 else 0x80340000
                ids_of[at] = ("vaga", k)
                sim.poke(SELF + ofld(0x6C), 4, at)
                sim.poke(at + 0x70, 4, side ^ 1)
                sim.poke(at + (0x10C1 if alpha else 0xC4), 1, rnd.choice([0x10, 0x11, 0, 1]))

        log, count = [], [0]
        rev = {v: k for k, v in R.GLOBALS.items()}
        answers = [rnd.choice([0, 1, 1, rnd.getrandbits(16)]) for _ in range(64)]
        strength = [rnd.randrange(4) for _ in range(64)]

        def normal(a):
            """Um ponteiro ou valor escrito do mesmo jeito dos dois lados."""
            a &= 0xFFFFFFFF
            if a in ids_of:
                return ids_of[a]
            if me <= a < me + step:
                off = a - me
                return "eu", off if alpha or not off else T.field(off, R.EXTRA_FIELDS)
            if opp <= a < opp + step:
                off = a - opp
                return "outro", off if alpha or not off else T.field(off, R.EXTRA_FIELDS)
            if SELF <= a < SELF + 0x1100:
                off = a - SELF
                return "magia", off if alpha or not off else object_field(off, aura)
            tab = self.table_name(rec, a, alpha)
            if tab:
                return tab
            if alpha and a in rev:
                return rev[a]
            return a

        def stub(label):
            def run(s):
                args = [s.r[4 + k] & 0xFFFFFFFF for k in range(NARGS.get(label, 1))]
                if label == "F_BALL" and not alpha:            # trocas "tipo do objeto"
                    args[2] = {0x1D: 0, 0x1E: 2, 0x1F: 4}[args[2]]
                if label == "F_VOICE":
                    self.assertEqual(args[0], 0 if alpha else R.EX2_ID, f"{name}: id do lutador na voz")
                out = [normal(a) for a in args]
                if label in ANIM_ARG:
                    out[1] = self.anim(args[1], alpha)
                k = count[0]
                count[0] += 1
                if label == "F_MATCH":
                    out.append(s.rd(s.r[29] + 0x10, 4))
                    s.poke(s.r[7], 1, strength[k % 64])
                log.append((label, tuple(out)))
                if label in ("effect", "F_EFFECT"):
                    return OBJ + 0x200 * k if answers[k % 64] else 0
                return answers[k % 64] * 0x111 if label in ("F_SIN", "F_COS") else answers[k % 64]
            return run

        reverse = {v: k for k, v in P.EXE.items()}
        calls = {**R.CALLS, **{u.start: R.CALLS.get(u.start, u.name) for u in R.UNITS}}
        entry = rec.where[name] if alpha else unit.start
        for ex2, to in calls.items():
            if ex2 == unit.start:
                continue
            label = reverse.get(to, f"x{to:08X}") if isinstance(to, int) else to
            if alpha:
                if to is None or to == T.ZERO:
                    continue
                at = to if isinstance(to, int) else R.EXE.get(to) or rec.labels.get(to) or rec.where[to]
                if at != entry:
                    sim.stubs[at] = stub(label)
            else:
                sim.stubs[ex2] = (lambda s: s.r[2]) if to is None else (lambda s: 0) if to == T.ZERO else stub(label)
        watch = []
        if alpha:                                            # o vetor de pontos de acerto do motor nao pode ser gravado
            real = sim.st

            def st(a, n, v):
                for f in (me, opp):
                    if f + 0x1370 <= (a & 0xFFFFFFFF) + n - 1 and (a & 0xFFFFFFFF) < f + 0x1394:
                        watch.append(hex((a & 0xFFFFFFFF) - f))
                real(a, n, v)
            sim.st = st
        sim.r[16:24] = [0x55AA0000 + k for k in range(8)]
        args = (SELF if objstate is not None else me,)
        if name == "ball_make":                              # a1 = a area dos poligonos, como em ball_start
            args = (SELF, SELF + ofld(308))
        sim.call(entry, args)
        self.assertEqual(sim.r[16:24], [0x55AA0000 + k for k in range(8)], f"{name}: registradores salvos")
        self.assertEqual(sim.r[29], 0x801FF000, f"{name}: pilha")
        self.assertEqual(watch, [], f"{name}: gravacao em +0x1370..+0x1393")

        final = {}
        for who, b in (("eu", me), ("outro", opp)):
            for off, size in fields:
                if off in (0x1718, 0x17E6):
                    continue                                 # trocas "o nivel 3 so uma vez por round" (nao existe no alpha) e combo Excel
                v = sim.rd(b + fld(off), size)
                if off == 0x1DA or (off == 0x1638 and name == "s11"):
                    final[who, hex(off), size] = self.anim(v, alpha)
                    continue
                final[who, hex(off), size] = normal(v) if size == 4 else v
        final_g = {hex(a): sim.rb(glob(a)) for a in STATE_GLOBALS}
        objects = {a - OBJ: v for a, v in sim.mem.items() if OBJ <= a < OBJ + 0x10000}
        if name == "throw_kyouja":
            del final_g[hex(0x801E6542)]                     # troca "camera" em 0x800323C8
            # trocas "objeto do EX2": o efeito ganha +0xAA, +0xAE e +0xB2 so la
            objects = {a: v for a, v in objects.items() if a % 0x200 not in (0xAA, 0xAB, 0xAE, 0xAF, 0xB2, 0xB3)}
        mine = {}
        if objstate is not None:
            for off, size in sorted(self.access[name]["O"]):
                if off in (0x68, 0x6C, 0xB4, 0xB8) or off >= P.OBJ_AREA_E:
                    continue
                if 0xC6 <= off <= 0xCD:
                    continue                                 # trocas "segunda esfera": a aura do alpha so tem uma
                n = 1 if alpha and off in P.OBJ_BYTES and not (aura and off == 0xC2) else size
                v = sim.rd(SELF + ofld(off), n)
                if off == 0xC4:
                    v &= 0xFF                                # marcas em 8 bits no alpha (o bit 0x100 nao e lido)
                if off == 0xC2 and not aura:
                    v &= 0xFFFF
                mine[hex(off)] = normal(v) if n == 4 else v
            area = SELF + ofld(P.OBJ_AREA_E)
            for a, v in sim.mem.items():
                if area <= a < area + 0xF78:
                    mine["area", a - area] = v
            self.texture(name, alpha, side, mine)
        return log, final, final_g, objects, mine

    def texture(self, name, alpha, side, mine):
        """As trocas de textura (folha de efeitos dele): confere o valor de cada lado e tira da comparacao."""
        def take(at, ex2, new, size=1):
            got = sum(mine.pop(("area", at + k), 0) << 8 * k for k in range(size))
            self.assertEqual(got, new if alpha else ex2, f"{name} {'alpha' if alpha else 'EX2'}: textura em +0x{at:X}")

        page = ((side * 64 + 512) & 0x3FF) >> 6 | 0x20
        if name == "ball_make":                              # "pagina (832, 0), aditiva" nos 48 poligonos e na copia
            for k in range(96):
                take(92 + 40 * k + 0x22, 0x3C, 0x2D, 2)       # a1 = area + 92
        if name == "ball_start":                             # "v = lado * 128", pagina e paleta; area +0x34 e a copia
            take(8, 128, 128 * side, 2)
            for at in (0, 40):
                take(at + 0x1A, (side * 2 + 499) << 6 | 0x11, R._clut(1) + (side * 128 << 6), 2)
                take(at + 0x22, page, 0x2D, 2)
        if name == "aura_start":
            for k in range(96):
                take(40 * k + 0x2A, page, 0x2D, 2)
                for d in (0x21, 0x29, 0x31, 0x39):           # os quatro v: -0x80 no lado 1
                    v = mine.pop(("area", 40 * k + d), None)
                    self.assertIsNotNone(v, f"aura_start: v do poligono {k}")
                    mine["area", 40 * k + d, "v"] = v if alpha else (v - 0x80 + 0x80 * side) & 0xFF

    def check_unit(self, rec, name, rnd, rounds):
        seen = set()
        for k in range(rounds):
            seed = rnd.getrandbits(32)
            r = random.Random(seed ^ 0x5A5A)
            fields, state = self.fighters(r, name)
            objstate = params = None
            if self.units[name].args.get(4) == "O":
                objstate, params = self.object_state(r, name)
                if r.random() < 0.8:                             # o dono ainda no golpe: a magia segue voando
                    anim = r.choice([i for i, x in sorted(self.ids.items()) if i == x])
                    state[0, 0x17AA, 1], state[0, 0x1DA, 2], objstate[0xBC, 2] = 0x13, anim, anim
                    state[0, 0x1638, 4] = r.choice([0, 1, 2, 3])
                    fields = sorted(set(fields) | {(0x17AA, 1), (0x1638, 4)}, key=lambda a: (-a[1], a[0]))
                    state.setdefault((1, 0x17AA, 1), 0)
            a, b = (self.run_side(rec, name, alpha, seed, fields, dict(state), objstate, params) for alpha in (False, True))
            tag = f"{name} lado {rec.side + 1} #{k} (semente {seed})"
            if name == "normals":                                # barra cheia: la o som 0x2A dele, aqui o comum (0x2A no alpha e agua)
                self.assertNotIn(0x2A, [c[1][1] for c in b[0] if c[0] == "sfx"], tag)
                a[0][:] = [(n, (c[0], 0xA)) if n == "sfx" and c[1] == 0x2A else (n, c) for n, c in a[0]]
            if name == "throw_kyouja":                           # so o EX2 apaga o fundo (0x801E6698) e esconde os dois (bit 0 de +1)
                for key in [q for q in a[1] if q[1] == "0x1" and a[1][q] != b[1].get(q)]:
                    self.assertEqual(a[1][key], b[1][key] | 1, tag)
                    a[1][key] = b[1][key]
                for out in (a[2], b[2]):
                    out.pop("0x801e6698", None)
                    out.pop("0x801e6699", None)
            for what, x, y in zip(("chamadas", "lutadores", "globais", "efeitos", "magia"), a, b):
                if x != y:
                    if isinstance(x, dict):
                        diff = {key: (x.get(key), y.get(key)) for key in sorted(set(x) | set(y), key=str) if x.get(key) != y.get(key)}
                        self.fail(f"{tag}: {what} (EX2, alpha): {dict(list(diff.items())[:12])}")
                    self.assertEqual(x, y, f"{tag}: {what}")
            seen.update(n for n, _ in a[0])
            seen.add("gravou" if a[4] or a[3] else "nada")
        return seen

    def object_state(self, rnd, name):
        aura = name.startswith("aura")
        out = {}
        for off, size in sorted(self.access[name]["O"] | {(0x3, 1), (0x4, 1), (0x6, 1), (0xBF, 1), (0xC2, 2), (0xC4, 2)}):
            if off >= P.OBJ_AREA_E or off in (0x68, 0x6C, 0xB4, 0xB8):
                continue
            v = rnd.getrandbits(8 * size)
            if off == 3:                                      # linha da magia (0 ou 1) e a marca 0x80 da aura
                v = rnd.randrange(2) | rnd.choice([0, 0x80])
            elif off in (4, 5):
                v = rnd.randrange(9 if off == 4 else 2)
            elif off == 6:
                v = rnd.randrange(4)
            elif off == 7:
                v = rnd.choice([0, 1])
            elif off == 0xBF:
                v = rnd.randrange(4)
            elif off in (0xA, 0xC, 0xE) and size == 2:
                v = rnd.choice([0, 1, 2, 3, 4, v])
            elif off == 0xC2:
                v = rnd.randrange(0x400) if aura else rnd.randrange(32, 185)        # bola: 16..184 no jogo, cabe em 8 bits
            elif off == 0xC4:
                v = rnd.getrandbits(8)
            out[off, size] = v
        params = list(struct.pack("<IHBB", rnd.choice([0xC00, 0x1800, 0x2400, 0xE00, 0x480]), rnd.choice([8, 0x80, 0xC]),
                                  rnd.choice([0, 1, 6, 0xD]), rnd.choice([0x20, 0x60])))
        return out, params

    # ------------------------------------------------------------------------------------------------- diferencial
    FIGHTERS = tuple(u.name for u in R.UNITS if u.args.get(4) != "O") if HAVE else ()
    OBJECTS = tuple(u.name for u in R.UNITS if u.args.get(4) == "O" and u.name not in FAR_GTE) if HAVE else ()

    def compare(self, names, rounds, seed):
        for rec, n in ((self.r1, rounds), (self.r2, max(8, rounds // 10))):
            for name in names:
                with self.subTest(rotina=name, lado=rec.side + 1):
                    seen = self.check_unit(rec, name, random.Random(f"{seed}{name}{rec.side}"), n)
                    self.assertTrue(seen - {"nada"} or name in ("ball_over", "aura_over"), name)

    def test_normals(self):
        self.compare([n for n in self.FIGHTERS if n == "normals" or n.startswith("n_")], 80, 1)

    def test_decision_routine(self):
        self.compare(["decide_ex2"], 500, 2)

    def test_specials(self):
        self.compare(["specials", "shinki", "maryu", "guard_break", "dive", "mouryo", "shinki_kai"], 120, 3)

    def test_supers(self):
        self.compare(["sairou", "kyouja", "garyu", "shouki", "maku", "s11"], 120, 4)

    def test_throws(self):
        self.compare(["throws", "throw_p", "throw_k", "throw_kyouja", "throw_4"], 120, 5)

    def test_punch_throw_releases_the_camera(self):
        """No comeco do chute do balao o tempo da camera (+2 do bloco) vira 1, a nao ser com a trava dela ou na fase 6 da partida."""
        for rec in (self.r1, self.r2):
            rnd, wrote, kept = random.Random(f"camera{rec.side}"), 0, 0
            for _ in range(60):
                seed = rnd.getrandbits(32)
                fields, state = self.fighters(random.Random(seed), "throw_p")
                state[0, 5, 1], state[0, 0x1640, 4], state[0, 0x1634, 4], state[0, 0x1638, 4] = 2, 1, 0, 0    # ultimo giro, tempo esgotado
                ex2, alpha = (self.run_side(rec, "throw_p", side, seed, fields, dict(state)) for side in (False, True))
                self.assertEqual(ex2[:3], alpha[:3], f"lado {rec.side + 1}, semente {seed}")
                if alpha[2]["0x801f4f03"] == 0 and alpha[2]["0x801e6671"] != 6:
                    self.assertEqual(alpha[2]["0x801e6542"], 1)
                    wrote += 1
                else:
                    kept += 1
            self.assertGreater(min(wrote, kept), 5)

    def test_balls(self):
        self.compare([n for n in self.OBJECTS if not n.startswith("aura")], 80, 6)

    def test_level_3_aura(self):
        self.compare([n for n in self.OBJECTS if n.startswith("aura")], 80, 7)

    def test_every_unit_is_compared(self):
        self.assertEqual({u.name for u in R.UNITS}, set(self.FIGHTERS) | set(self.OBJECTS) | set(FAR_GTE))
        self.assertEqual(len(self.FIGHTERS), len([u for u in R.UNITS if u.start < 0x80036348]))

    def test_the_fields_stay_apart_and_out_of_the_hit_points_vector(self):
        """Dois campos do EX2 nao podem cair no mesmo byte do alpha, nem passar do lutador, nem cair em +0x1370..+0x1393, nem um
        campo comum cair nos ossos: um contador em +0x1334 virava malha do osso 22 e o desenho apagava a BIOS em RAM."""
        owner = {}
        for name in self.FIGHTERS:
            for off, size in self.access[name]["F"]:
                if off in (0x1718, 0x17E6):
                    continue
                at = T.field(off, R.EXTRA_FIELDS)
                self.assertLess(at + size - 1, P.FIGHTER_BYTES, f"{name}: +0x{off:X}")
                self.assertFalse(at < 0x1394 and at + size > 0x1370, f"{name}: +0x{off:X} -> +0x{at:X}")
                if off >= 0x204 + 0xD8 * 23:                                # depois dos ossos no EX2, depois dos ossos no alpha
                    self.assertGreaterEqual(at, T.BONES_END, f"{name}: +0x{off:X} -> +0x{at:X} e um osso")
                for k in range(size):
                    was = owner.setdefault(at + k, (off + k, name))
                    self.assertEqual(was[0], off + k, f"{name}: +0x{off:X} e {was} no mesmo byte +0x{at + k:X}")
        for field in (R.READER_D, R.READER_13, R.READER_E):
            self.assertFalse(set(range(field, field + 4)) & set(owner), f"ponteiro de leitor em +0x{field:X} sobre um campo")
            self.assertFalse(0x1370 <= field < 0x1394)

    def test_the_command_counters_are_out_of_the_bones(self):
        """Sem a escolha em EXTRA_FIELDS o tradutor recusa os tres campos, para qualquer lutador."""
        for off in (0x15C8, 0x15CC, 0x15D0):
            self.assertGreaterEqual(T.field(off, R.EXTRA_FIELDS), T.BONES_END)
            for k in range(4):
                with self.assertRaises(T.TranslateError):
                    T.field(off + k)
        for off in range(0x15D4, 0x15EC):
            self.assertGreaterEqual(T.field(off), T.BONES_END)

    # ------------------------------------------------------------------------------------------------- decisao
    def decide(self, match=(), side=0, **fields):
        """Roda `decide` com o combinador respondendo aos comandos `match` (enderecos no EX2); o resto e o codigo da receita."""
        rec, sim = (self.r1, self.r2)[side], HT.Sim()
        sim.mem.update(self.images[side])
        f, opp = ALPHA_F + ALPHA_STEP * side, ALPHA_F + ALPHA_STEP * (1 - side)
        sim.poke(f + 0x68, 4, opp)
        sim.poke(f + 0x70, 4, side)
        sim.poke(0x801D39C4, 2, fields.pop("enche", 1))
        sim.poke(0x801D39B9, 1, 4)                                          # em luta: fora dela os tres socos nao valem
        for off, v in fields.items():
            sim.poke(f + int(off[1:], 16), 2 if off in ("x1500", "x1502", "x1504", "x16", "x70") else 1, v)
        out, tab = {}, rec.where["tab_8002C15C"]

        def matcher(s):
            a = 0x8002C15C + s.r[6] - tab
            out.setdefault("lidos", []).append((a, s.rd(s.r[29] + 0x10, 4)))
            if a in match:
                s.poke(s.r[7], 1, 2)
                return 1
            return 0

        sim.stubs[R.EXE["F_MATCH"]] = matcher
        sim.stubs[rec.labels["perm"]] = lambda s: out.update(limite=s.r[5], pedido=s.r[6]) or 1
        sim.stubs[P.EXE["F_SLOT"]] = lambda s: 1
        sim.stubs[R.EXE["F_SETMODE"]] = lambda s: out.update(modo=s.r[5]) or 0
        writes, real = [], sim.st
        sim.st = lambda a, n, v: (writes.append((a - f, n)) if f <= a < f + ALPHA_STEP else None, real(a, n, v))[1]
        sim.call(rec.labels["decide"], (f,))
        self.assertFalse([w for w in writes if w[0] < 0x1394 and w[0] + w[1] > 0x1370], "gravacao em +0x1370..+0x1393")
        out.update(estado=sim.rb(f + 0x1517), forca=sim.rb(f + 0x1518), barra=sim.rb(f + 0x1515), leitores=tuple(
            sim.rd(f + a, 4) for a in (R.READER_D, R.READER_13, R.READER_E)))
        return out

    def test_decide_installs_the_readers(self):
        for side, rec in enumerate((self.r1, self.r2)):
            got = self.decide(side=side)
            self.assertEqual(got["leitores"], (rec.where["reader_d"], rec.where["reader_13"], rec.where["reader_e"]))
            self.assertNotIn("modo", got)

    def test_the_command_types_point_at_the_readers(self):
        raw = self.files["ex2_ovl"][0x8002C15C - R.EX2_BASE:][:0xD0]
        for side, rec in enumerate((self.r1, self.r2)):
            image = self.images[side]
            new = bytes(image[rec.where["tab_8002C15C"] + k] for k in range(0xD0))
            want = bytearray(raw)
            for a, field in R.NEW_READERS.items():
                struct.pack_into("<H", want, a - 0x8002C15C, (ALPHA_F + ALPHA_STEP * side + field - P.READERS) // 4)
            self.assertEqual(new, bytes(want), side)

    def test_the_decision_follows_the_ex2_rules(self):
        level3, qcf2p, triple, low = 0x8002C1E8, 0x8002C1B0, 0x980, dict(x1500=0x800)
        for side in (0, 1):
            got = self.decide((level3,), side, x1515=150, x1500=triple)
            self.assertEqual((got["modo"], got["estado"], got["pedido"], got["limite"]), (0x13, 9, 9, 0x11))
            self.assertNotEqual(self.decide((level3,), side, x1515=149, x1500=triple).get("modo"), 0x13)
            self.assertNotEqual(self.decide((level3,), side, x1515=150, **low).get("modo"), 0x13)
            self.assertEqual(self.decide((level3, qcf2p), side, x1515=150, **low)["estado"], 6, "um soco: o super de 50")
            self.assertEqual(self.decide((level3, qcf2p), side, x1515=149, x1500=triple)["estado"], 6)
        self.assertEqual(self.decide((qcf2p,), x1515=50)["estado"], 6)
        self.assertNotIn("modo", self.decide((qcf2p,), x1515=49))
        self.assertNotIn("modo", self.decide((qcf2p,), x1515=50, x1513=3), "no ar")
        for tab, state in ((0x8002C19C, 5), (0x8002C1D4, 8)):
            air = dict(x1515=50, x1513=3, x16=0xFF00)
            got = self.decide((tab,), **air)
            self.assertEqual((got["modo"], got["estado"]), (0x13, state))
            self.assertNotIn("modo", self.decide((tab,), x1515=49, x1513=3, x16=0xFF00))
            self.assertNotIn("modo", self.decide((tab,), x1515=50), "no chao")
        self.assertEqual(self.decide((0x8002C1C4,), x1515=150)["estado"], 7)
        self.assertNotIn("modo", self.decide((0x8002C1C4,), x1515=149))
        # teleportes: 623+PPP, 421+PPP, 623+KKK, 421+KKK = estado 10, com o caso em +0x1518 (+0x17B0 do EX2: 0 a 3)
        for case, tab in enumerate((0x8002C1FC, 0x8002C208, 0x8002C214, 0x8002C220)):
            got = self.decide((tab,))
            self.assertEqual((got["modo"], got["estado"], got["forca"], got["limite"]), (0x13, 10, case, 6), hex(tab))
            self.assertNotIn("modo", self.decide((tab,), x1513=3), "no ar")

    def test_the_order_and_the_priority_of_the_commands(self):
        ground = [0x8002C1C4, 0x8002C1E8, 0x8002C1B0, 0x8002C1FC, 0x8002C208, 0x8002C214, 0x8002C220, 0x8002C180]
        states = [7, 9, 6, 10, 10, 10, 10]
        for k in range(len(states)):
            got = self.decide(tuple(ground[k:]), x1515=150, x1500=0x980)
            self.assertEqual(got["estado"], states[k], hex(ground[k]))
        read = [a for a, _state in self.decide(x1515=150)["lidos"]]
        self.assertEqual(read, [0x8002C1C4, 0x8002C1E8, 0x8002C1B0, 0x8002C1FC, 0x8002C208, 0x8002C214, 0x8002C220, 0x8002C180,
                                0x8002C18C, 0x8002C194, 0x8002C1D4, 0x8002C19C, 0x8002C168, 0x8002C15C, 0x8002C174])
        self.assertEqual(self.decide((0x8002C168, 0x8002C15C, 0x8002C174), x1515=150)["estado"], 1, "623+P antes do 236+P")
        self.assertEqual(self.decide((0x8002C15C, 0x8002C174), x1515=150)["estado"], 0)

    def test_the_aura_frees_a_ball_it_meets(self):
        """aura_touch contra uma magia do outro lado: no alpha o estado 6 a libera (o 7 do EX2 nao existe nas tabelas dele)."""
        for side, rec in enumerate((self.r1, self.r2)):
            for slot, marks, want in ((0, 0x11, 6), (1, 0x11, 6), (0, 1, 1), (None, 0x11, 1)):
                sim = HT.Sim()
                sim.mem.update(self.images[side])
                aura, other = 0x801DF158 + 0x2188 * side, 1 - side
                ball = 0x801DF158 + 0x2188 * other + 0x10C4 * slot if slot is not None else ALPHA_F + ALPHA_STEP * other
                sim.poke(aura + 0x6C, 4, ball)
                sim.poke(ball + 0x70, 4, other)
                sim.poke(ball + 4, 1, 1)
                sim.poke(ball + 0x10C1, 1, marks)
                sim.stubs[rec.where["aura_blow"]] = lambda s: 0
                sim.stubs[rec.where["aura_fly"]] = lambda s: 0
                sim.stubs[R.EXE["F_EFFECT"]] = lambda s: 0
                sim.call(rec.where["aura_touch"], (aura,))
                self.assertEqual(sim.rb(ball + 4), want, (side, slot, marks))

    def test_the_supers_wait_for_a_slow_hand(self):
        """214214 + soco com `quadros` por direcao, no leitor do tipo 0x0D: sai ate SUPER_STEP quadros por direcao."""
        entry, table = self.r1.where["reader_d"], self.r1.where["tab_8002C15C"] + 0x8002C1B0 - 0x8002C15C
        exe = self.files["exe_a"]
        base = R.u32(exe, 0x18)
        for frames, want in ((3, 1), (9, 1), (14, 1), (R.SUPER_STEP + 3, 0)):
            sim, state, before, got = HT.Sim(), ALPHA_F + 0x1348, [0, 0], 0
            sim.mem.update(self.images[0])
            sim.load(0x80158194, exe[0x800 + 0x80158194 - base:0x800 + 0x80159330 - base])
            keys = [d for d in (0x4000, 0xC000, 0x8000, 0x4000, 0xC000, 0x8000) for _ in range(frames)] + [0x8080] * 3
            sim.poke(state, 1, 6)
            for now in keys:
                for off, v in ((0x1500, now), (0x1502, before[0]), (0x1504, before[1]), (0x1506, now & ~before[0])):
                    sim.poke(ALPHA_F + off, 2, v)
                got |= bool(sim.call(entry, (ALPHA_F, state, table)) or sim.r[2] & 0xFFFF)
                before = [now, before[0]]
            self.assertEqual(got, bool(want), frames)

    def test_perm_the_super_limit_from_a_special_and_from_a_normal_that_hit(self):
        entry = self.r1.labels["perm"]
        for a1, mode, other, want in ((0x11, 0x13, 0, 0xF), (0x11, 0x13, 0x1C, 0xF), (0x11, 0x12, 0, 0x11), (6, 0x13, 0, 6),
                                      (0x11, 0, 0, 0x11), (0x11, 0x12, 0x1C, R.SUPER_LIMIT_HIT), (6, 0x12, 0x1C, 6)):   # 0x1C: sente o golpe
            sim = HT.Sim()
            sim.mem.update(self.images[0])
            for k, w in enumerate((0x03E00008, 0x00051021)):                # jr ra; v0 = a1
                sim.poke(R.EXE["F_PERM"] + 4 * k, 4, w)
            sim.poke(ALPHA_F + 0x1512, 1, mode)
            sim.poke(ALPHA_F + 0x68, 4, ALPHA_F + ALPHA_STEP)
            sim.poke(ALPHA_F + ALPHA_STEP + 0x1512, 1, other)
            sim.call(entry, (ALPHA_F, a1, 9))
            self.assertEqual(sim.r[2], want, (a1, mode, other))

    def three(self, seed, cpu, match, rounds):
        """[(EX2, alpha, caso)] de `three` (ASM) contra a funcao 0x801A4E88 do executavel do EX2."""
        exe = self.files["exe_e"]
        base = R.u32(exe, 0x18)
        rnd, out = random.Random(seed), []
        for k in range(rounds):
            mask = rnd.choice([0x980, 0x640])
            read = [rnd.choice([mask, 0, mask & rnd.getrandbits(16), rnd.getrandbits(16)]) for _ in range(3)]
            flags, mode = rnd.choice(cpu), rnd.choice(match)
            ex2 = HT.Sim()
            ex2.load(0x801A4E88, exe[0x800 + 0x801A4E88 - base:0x800 + 0x801A4EF4 - base])
            ex2.poke(EX2_F + 0x70, 4, flags)
            ex2.poke(0x801E6671, 1, mode)
            for off, v in zip((0x1798, 0x179A, 0x179C), read):
                ex2.poke(EX2_F + off, 2, v)
            ex2.call(0x801A4E88, (EX2_F, mask))
            sim = HT.Sim()
            sim.mem.update(self.images[0])
            sim.poke(ALPHA_F + 0x70, 4, flags)
            sim.poke(0x801D39B9, 1, mode)
            for off, v in zip((0x1500, 0x1502, 0x1504), read):
                sim.poke(ALPHA_F + off, 2, v)
            sim.call(self.r1.labels["three"], (ALPHA_F, mask))
            out.append((bool(ex2.r[2]), bool(sim.r[2]), f"#{k}: +0x70 {flags}, fase {mode}, mascara {mask:X}, {read}",
                        read[0] & mask == mask))
        return out

    def test_three_is_the_ex2_function_plus_the_held_rule(self):
        """Pessoa jogando (fases 4..6): o `three` do alpha e o do EX2 (os tres apertados em ate tres leituras) ou os tres seguros
        agora, a regra do Tiger Storm que o ASM declara."""
        for ex2, alpha, case, held in self.three(8, (0,), (4, 5, 6), 600):
            self.assertEqual(alpha, ex2 or held, case)

    def test_three_keeps_the_ex2_shortcuts(self):
        """EX2 0x801A4E88..0x801A4EBC, antes de olhar os botoes: com o bit 2 de +0x70 (computador) a resposta e sempre sim; fora
        das fases 4..6 (0x801E6671) e sempre nao."""
        for name, args in (("computador", (9, (2,), (4, 5, 6))), ("fora da luta", (10, (0,), (0, 1, 2, 3, 7)))):
            with self.subTest(name):
                for ex2, alpha, case, _held in self.three(*args, 100):
                    self.assertEqual(alpha, ex2, case)

    # ------------------------------------------------------------------------------------------------- magias
    def test_ball_in_and_aura_in_give_the_ex2_parameters(self):
        rows = [struct.pack("<4H", *R.TABS["BALL_PARAM"][4 * k:4 * k + 4]) for k in range(6)]
        for side, rec in enumerate((self.r1, self.r2)):
            table = rec.where["BALL_PARAM"]
            self.assertEqual(bytes(self.images[side][table + k] for k in range(48)), b"".join(rows))
            for label, target, first in (("ball_in", "ball", 0), ("aura_in", "aura", 4)):
                for index in range(4 if target == "ball" else 2):
                    for stage in (0, 1):
                        sim, seen = HT.Sim(), []
                        sim.mem.update(self.images[side])
                        sim.poke(SELF + 0x10BF, 1, index)
                        sim.poke(SELF + 4, 1, stage)
                        sim.poke(SELF + 3, 1, 0x81)
                        sim.poke(SELF + R.AURA_RADIUS, 2, 0x140)
                        code = rec.where[target]
                        sim.poke(code, 4, 0x03E00008)                      # jr ra; nop
                        sim.poke(code + 4, 4, 0)
                        for a in (code,):
                            sim.stubs[a] = lambda s: seen.append(s.r[4]) or 0
                        sim.call(rec.labels[label], (SELF,))
                        row = first + index
                        self.assertEqual(sim.rd(SELF + 0x10B8, 4), table + 8 * row, (label, index))
                        self.assertEqual(sim.rd(SELF + 3, 1), 0 if stage == 0 else 0x81, "o byte 3 so no primeiro quadro")
                        if target == "aura":
                            self.assertEqual(sim.rd(SELF + 0x10C0, 1), 0xFF)
        for radius, want in ((0, 0), (0x80, 0x80), (0xFF, 0xFF), (0x100, 0xFF), (0x7FFF, 0xFF)):
            sim = HT.Sim()
            sim.mem.update(self.images[0])
            sim.poke(self.r1.where["aura"], 4, 0x03E00008)
            sim.poke(self.r1.where["aura"] + 4, 4, 0)
            sim.poke(SELF + R.AURA_RADIUS, 2, radius)
            sim.call(self.r1.labels["aura_in"], (SELF,))
            self.assertEqual(sim.rd(SELF + 0x10C0, 1), want, radius)

    def test_the_balls_entry_points(self):
        for rec in (self.r1, self.r2):
            d = R.M.SIDE_DELTA * rec.side
            got = {a: v for a, v, _old in rec.patches}
            balls = [got[0x8004303C + d + 4 * k] for k in range(5)]
            self.assertEqual(balls, [rec.labels["ball_in"], 2, rec.labels["ball_in"], 4, rec.labels["aura_in"]])
            self.assertEqual(got[R.OBJECT + d], rec.labels["screen_in"])

    def test_he_takes_damage_like_akuma(self):
        """A tabela que alivia o dano sofrido passa da dele para a do Akuma, a do disco."""
        for rec, n in ((self.r1, 1), (self.r2, 2)):
            d = R.M.SIDE_DELTA * rec.side
            base = 0x80043000 + d
            akuma, kairi = (R.C.read_disc(R.C.DISC_A, f"OVL{'' if n == 1 else 2}/PL{i}_{n}.OVL") for i in ("10", "00"))
            self.assertEqual(R.u32(kairi, 0x34), R.DEFENSE + d)
            at = R.u32(akuma, 0x34) - base
            got = {a: (v, old) for a, v, old in rec.patches}
            for k in range(0, 32, 4):
                self.assertEqual(got[R.DEFENSE + d + k], (R.u32(akuma, at + k), R.u32(kairi, R.DEFENSE + d - base + k)))

    def test_no_return_uses_ra_right_after_loading_it(self):
        """No R3000A o `jr ra` logo depois do `lw ra` ainda le o valor antigo."""
        for rec in (self.r1, self.r2):
            for name, (at, words) in rec.blocks.items():
                bad = [hex(at + 4 * k) for k in range(len(words) - 1) if words[k] >> 16 == 0x8FBF and words[k + 1] == 0x03E00008]
                self.assertEqual(bad, [], name)

    def test_the_kyouja_screen(self):
        """`screen_in`: apaga e devolve a tela uma vez so, e desenha os seis kanjis dentro do objeto do lutador (0x514 bytes)."""
        obj, fighter, ot, step = 0x801D2040, SELF, 0x80180000, {}
        for side, rec in enumerate((self.r1, self.r2)):
            sim, calls, drawn = HT.Sim(), [], []
            sim.mem.update(self.images[side])
            sim.stubs[0x8010EF64] = lambda s: calls.append("liga") or 0
            for k, word in enumerate((0x24020055, 0x03E00008, 0)):   # a que desliga e chamada com j: devolve 0x55
                sim.poke(0x8010EFE0 + 4 * k, 4, word)
            sim.stubs[P.EXE["ADDPRIM"]] = lambda s: drawn.append((s.r[4], s.r[5])) or 0
            sim.poke(obj + 0x10, 4, fighter)
            sim.poke(fighter + 0x70, 1, side)
            sim.poke(0x801D78F8, 4, ot)

            def tick(frame, mode=0x19, sub=2, phase=1):
                drawn.clear()
                sim.poke(0x801D7974, 4, frame & 1)
                for at, size, value in ((0x1512, 1, mode), (0x1517, 1, sub), (5, 1, phase), (0x139C, 4, R.KYOUJA_FRAMES - frame)):
                    sim.poke(fighter + at, size, value)
                sim.r[2] = 0
                sim.call(rec.labels["screen_in"], (obj,))
                if sim.r[2] == 0x55:
                    calls.append("desliga")
                return list(drawn)

            for mode, sub, phase in ((0x13, 2, 1), (0x19, 1, 1), (0x19, 2, 0)):
                self.assertEqual((tick(20, mode, sub, phase), calls), ([], []))
            for frame in range(-1, R.KYOUJA_FRAMES + 1):
                got = tick(frame)
                self.assertEqual(calls, ["liga"])
                back = 0xF0 if frame == 0x36 else 0
                for env in (0x801EFE7D, 0x801F0F55):
                    self.assertEqual([sim.rb(env + k) for k in range(3)], [back, 0, 0])
                if frame < 0x31:
                    self.assertEqual(len(got), min(6, max(0, (frame - 4) // 4)), frame)
                for entry, packet in got:
                    self.assertEqual(entry, ot + 0x80)
                    self.assertTrue(obj + 0x20 <= packet and packet + 0x28 <= obj + 0x514)
                    uv = [sim.rd(packet + c, 2) for c in (0x0C, 0x14, 0x1C, 0x24)]
                    self.assertEqual([w - uv[0] for w in uv], [0, 0x1F, 0x1F00, 0x1F1F])
                    self.assertIn((uv[0] & 0xFF, (uv[0] >> 8) - 128 * side), {(u, v) for _a, u, v in R.KANJI})
                    self.assertEqual(sim.rd(packet + 0x0E, 2), (96 + 17 + 128 * side) << 6 | 832 >> 4)
                step[side, frame] = len(got)
            self.assertEqual((tick(R.KYOUJA_FRAMES, phase=2), tick(0, 0, 0, 0), calls), ([], [], ["liga", "desliga"]))
        self.assertEqual(max(step.values()), 6)

    def test_make_in_puts_the_96_polygons_on_the_tile(self):
        for side, rec in enumerate((self.r1, self.r2)):
            sim = HT.Sim()
            sim.mem.update(self.images[side])
            area = SELF + 308
            sim.stubs[P.EXE["SETFT4"]] = sim.stubs[P.EXE["SETSEMI"]] = lambda s: 0
            sim.poke(SELF + 0x70, 1, side)
            sim.call(rec.labels["make_in"], (SELF, area))
            us, vs = set(), set()
            for k in range(96):
                for c in (0x0C, 0x14, 0x1C, 0x24):
                    u, v = sim.rb(area + 12 + 40 * k + c), sim.rb(area + 12 + 40 * k + c + 1)
                    us.add(u)
                    vs.add((v - 0x80 * side) & 0xFF)
            self.assertEqual((min(us), max(us), min(vs), max(vs)), (0xE0, 0xFF, 0, 0x1F), side)
            self.assertEqual((sim.r[29], sim.rd(area + 12 + 40 * 96 + 0x0C, 2)), (0x801FF000, 0), "so os 96")

    # ------------------------------------------------------------------------------------------------- cabecalho e textura
    def test_the_header_is_up_to_date(self):
        self.assertEqual(R.M.check(R, self.files), [])
        self.assertEqual(R.HEADER_PATH.read_text(encoding="utf-8"), R.M.emit_header(R, self.files))

    def test_the_texture_matches_the_model(self):
        """A folha de efeitos de kairi_model.c (KA_*): as 32 paletas na linha 96, o azulejo da esfera em (224, 0)."""
        src = MODEL_C.read_text(encoding="utf-8")
        ka = {k: int(v, 16) for k, v in re.findall(r"#define (KA_SHEET_\w+|KA_KAO_\w+)\s+0x([0-9A-Fa-f]+)u", src)}
        self.assertEqual((ka["KA_SHEET_IMAGE"], ka["KA_SHEET_SIZE"]), (0x220, 0x220 + ka["KA_KAO_IMAGE"]))
        rows = re.search(r"for \(uint32_t r = 0; r < (\d+); \+\+r\) \{(.*?)\n    \}", src, re.S)
        self.assertEqual(int(rows.group(1)), 32)
        tile = re.search(r"image \+ 128u \* r \+ (\d+)u, common .*?, (\d+)\);", rows.group(2))
        line = re.search(r"image \+ 128u \* \((\d+)u \+ r\), kao \+ KA_KAO_PALETTES \+ 32u \* r, 32\)", rows.group(2))
        self.assertEqual((int(tile.group(1)) * 2, int(tile.group(2)) * 2), (0xE0, 32))         # 4bpp: u 0xE0..0xFF
        self.assertEqual(int(line.group(1)), R.CLUT_ROW)
        self.assertEqual((R.CLUT_X, R._clut(0)), (832, R.CLUT_ROW << 6 | 832 >> 4))
        self.assertTrue(all(R.CLUT_ROW <= R._clut(k) >> 6 < R.CLUT_ROW + 32 for k in (1, 2, 16)))
        self.assertIn("(832, 128 * side)", src)


if __name__ == "__main__":
    unittest.main()

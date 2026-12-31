"""Traduz rotinas de um overlay de lutador do EX2 Plus para o codigo do EX Plus Alpha, palavra por palavra.

Os dois jogos compartilham o motor: a estrutura do lutador, a ordem dos campos e quase todas as funcoes do executavel tem
par. A traducao preserva o numero de instrucoes (os desvios relativos nao mudam) e troca:

- o deslocamento dos campos do lutador (`field`), nas cargas e gravacoes cujo registrador base e um lutador;
- o alvo de cada `jal` (`calls`): outra funcao, `None` (chamada vazia: vira nop) ou `ZERO` (vira `move v0,zero`);
- os pares lui + deslocamento que apontam para tabelas do overlay (`tables`) ou globais do executavel (`globals_`);
- os ids de animacao pedidos por constante (`anims`).

Tudo o que nao esta em nenhuma tabela e erro (`TranslateError`), nunca um palpite. O tipo de cada registrador vem de uma
analise de fluxo simples: "F" lutador, "P" objeto de efeito, ("H", base) lui, ("C", endereco) constante."""
import struct

ZERO = "zero"
LOADS = {0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26}
STORES = {0x28, 0x29, 0x2A, 0x2B, 0x2E}
CALLER_SAVED = tuple(range(1, 16)) + (24, 25, 31)
SP = 29


class TranslateError(ValueError):
    pass


BONES_END = 0x1FC + 0xC0 * 23                                # 23 ossos por lutador, mesmo que ele tenha menos


def field(off, extra=None):
    """Campo do lutador do EX2 -> alpha. Medido alinhando as funcoes gemeas dos dois executaveis."""
    if extra and off in extra:
        return extra[off]
    if off < 0x74:
        return off
    if off in (0x74, 0x75):                                  # registro do golpe e pausa do acerto
        return off - 2
    if 0x108 <= off < 0x1DC:
        return off - 4
    if 0x1DE <= off < 0x1E2:                                 # quadro da animacao
        return off - 6
    if 0x204 <= off < 0x204 + 0xD8 * 21:                     # ossos: 0xD8 -> 0xC0 bytes; o comeco do registro e igual
        bone, rest = divmod(off - 0x204, 0xD8)
        if rest < 0xB0:
            return 0x1FC + 0xC0 * bone + rest
    if 0x15C8 <= off < 0x15D4:                               # cairia no osso 22 (BONES_END): o desenho leria o valor como malha
        raise TranslateError(f"campo +0x{off:X} cai na area dos ossos do alpha: escolha um campo livre em EXTRA_FIELDS")
    if 0x15D4 <= off < 0x15EC or 0x1608 <= off < 0x1820:
        return off - 0x298
    raise TranslateError(f"campo +0x{off:X} sem correspondencia")


def _s16(v):
    return v - 0x10000 if v & 0x8000 else v


def _join(a, b):
    """Tipo comum a dois caminhos: o mesmo, ou o mesmo lui feito em lugares diferentes (guarda todos)."""
    if a == b:
        return a
    if isinstance(a, tuple) and isinstance(b, tuple) and a[0] == b[0] == "H" and a[1] == b[1]:
        return ("H", a[1], a[2] | b[2])
    return None


def _branch_target(p, w):
    return p + 4 + (_s16(w & 0xFFFF) << 2)


class Unit:
    """Uma rotina [start, end) do overlay do EX2 (com as sub-rotinas que caem dentro dela)."""

    def __init__(self, name, start, end, args=None):
        self.name, self.start, self.end = name, start, end
        self.args = args or {4: "F"}


class Translator:
    def __init__(self, ovl, base, calls, tables, globals_, anims, extra_fields=None, overrides=None, fighter_calls=()):
        self.ovl, self.base = ovl, base
        self.calls, self.tables, self.globals = calls, tables, globals_
        self.anims, self.extra = anims, extra_fields or {}
        self.overrides = overrides or {}                     # endereco do EX2 -> palavra pronta (conferida pelo chamador)
        self.log = []                                        # (endereco, o que mudou), para revisao

    def word(self, a):
        return struct.unpack_from("<I", self.ovl, a - self.base)[0]

    # ---------------------------------------------------------------- tipos dos registradores
    def _step(self, st, p, w):
        op, rs, rt, rd = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31
        im = w & 0xFFFF
        st = dict(st)

        def put(r, v):
            if r:
                if v is None:
                    st.pop(r, None)
                else:
                    st[r] = v

        if op == 0:
            fn = w & 63
            if fn in (0x21, 0x25) and 0 in (rs, rt):
                put(rd, st.get(rs or rt))
            elif fn == 0x21 and any(isinstance(st.get(r), tuple) and st[r][0] == "C" for r in (rs, rt)):
                put(rd, ("T",))                              # tabela + indice
            elif fn not in (8, 0x18, 0x19, 0x1A, 0x1B, 0x11, 0x13):
                put(rd, None)
        elif op == 0xF:
            put(rt, ("H", im << 16, frozenset([p])))
        elif op in (9, 0xD):
            v = st.get(rs)
            if isinstance(v, tuple) and v[0] == "H":
                put(rt, ("C", (v[1] + (_s16(im) if op == 9 else im)) & 0xFFFFFFFF))
            elif v == "F" and im == 0:
                put(rt, "F")
            else:
                put(rt, None)
        elif op in LOADS:
            v = st.get(rs)
            put(rt, "F" if op == 0x23 and v == "F" and im in (0x68, 0x6C) else None)
        elif 8 <= op < 0x10:
            put(rt, None)
        return st

    def _flow(self, unit):
        """Estado antes de cada instrucao (juncao: so o que todos os caminhos concordam)."""
        states, work = {unit.start: dict(unit.args)}, [unit.start]
        extra = [a for a in unit.jump_targets] if hasattr(unit, "jump_targets") else []

        def merge(a, st):
            if not unit.start <= a < unit.end:
                return
            old = states.get(a)
            new = dict(st) if old is None else {r: j for r, v in old.items() for j in [_join(v, st.get(r))] if j is not None}
            if old is None or new != old:
                states[a] = new
                work.append(a)

        while work:
            p = work.pop()
            st, w = states[p], self.word(p)
            op = w >> 26
            jump = op in (1, 2, 3, 4, 5, 6, 7) or (op == 0 and w & 63 in (8, 9))
            if not jump:
                merge(p + 4, self._step(st, p, w))
                continue
            after = self._step(self._step(st, p, w), p + 4, self.word(p + 4))      # com o delay slot
            mid = self._step(st, p, w) if op != 3 else st
            old = states.get(p + 4, mid)
            states[p + 4] = {r: j for r, v in old.items() for j in [_join(v, mid.get(r))] if j is not None}
            if op in (1, 4, 5, 6, 7):
                merge(_branch_target(p, w), after)
                if not (op == 4 and (w >> 16 & 0x3FF) == 0):
                    merge(p + 8, after)
            elif op == 2:
                merge((p & 0xF0000000) | (w & 0x3FFFFFF) << 2, after)
            elif op == 3 or w & 63 == 9:
                kept = {r: v for r, v in after.items() if r not in CALLER_SAVED}
                merge(p + 8, kept)
            elif (w >> 21 & 31) != 31:                                               # jr v0: tabela de saltos
                for a in extra:
                    merge(a, after)
        return states

    # ---------------------------------------------------------------- traducao
    def translate(self, unit, dest):
        """Palavras da rotina para o endereco `dest`. `tables` e `calls` ja trazem enderecos do alpha."""
        jt = [t for t in self.tables.values() if t.get("code") and t.get("unit") == unit.name]
        unit.jump_targets = [a for t in jt for a in t["targets"]]
        states = self._flow(unit)
        out, hi_need = {}, {}
        for p in range(unit.start, unit.end, 4):
            w = self.word(p)
            if p in self.overrides:
                old, new, why = self.overrides[p]
                if w != old:
                    raise TranslateError(f"0x{p:08X}: 0x{w:08X}, a troca manual esperava 0x{old:08X}")
                out[p] = new
                self.log.append((p, why))
                continue
            st = states.get(p)
            op, rs, rt, im = w >> 26, w >> 21 & 31, w >> 16 & 31, w & 0xFFFF
            if st is None:                                   # inalcancavel (nop depois de jr, por exemplo)
                if w and op not in (2,):
                    raise TranslateError(f"0x{p:08X}: codigo inalcancavel 0x{w:08X}")
                st = {}
            v = st.get(rs)
            if op == 3:
                t = 0x80000000 | (w & 0x3FFFFFF) << 2
                if t not in self.calls:
                    raise TranslateError(f"0x{p:08X}: chamada 0x{t:08X} sem par")
                to = self.calls[t]
                out[p] = 0 if to is None else 0x00001021 if to == ZERO else 0x0C000000 | (to >> 2 & 0x3FFFFFF)
                if to in (None, ZERO):
                    self.log.append((p, f"chamada 0x{t:08X} -> {'vazia' if to is None else 'v0 = 0'}"))
            elif op == 2:
                t = 0x80000000 | (w & 0x3FFFFFF) << 2
                if not unit.start <= t < unit.end:
                    raise TranslateError(f"0x{p:08X}: salto para fora 0x{t:08X}")
                out[p] = 0x08000000 | (t - unit.start + dest) >> 2 & 0x3FFFFFF
            elif op in (1, 4, 5, 6, 7):
                if not unit.start <= _branch_target(p, w) < unit.end:
                    raise TranslateError(f"0x{p:08X}: desvio para fora")
                out[p] = w
            elif op == 0xF:
                out[p] = w                                   # a parte alta e acertada no fim (hi_need)
            elif op in LOADS or op in STORES or op == 9:
                new = im
                if isinstance(v, tuple) and v[0] == "H" and not (op == 9 and rs == 0):
                    a = (v[1] + _s16(im)) & 0xFFFFFFFF
                    if v[1] == 0x1F800000:
                        b = a
                    else:
                        b = self._address(p, a)
                    hi = (b >> 16) + (1 if b & 0x8000 else 0) & 0xFFFF
                    for q in v[2]:
                        if hi_need.setdefault(q, hi) != hi:
                            raise TranslateError(f"0x{q:08X}: um lui para duas partes altas")
                    new = b & 0xFFFF
                elif isinstance(v, tuple) and v[0] == "C" and _s16(im) and op != 9:
                    a = (v[1] + _s16(im)) & 0xFFFFFFFF       # campo de uma area de globais: as duas pontas andam juntas
                    if self._address(p, a) - self._address(p, v[1]) != _s16(im):
                        raise TranslateError(f"0x{p:08X}: deslocamento sobre o endereco 0x{v[1]:08X}")
                elif v == "F":
                    new = field(im, self.extra) if im < 0x8000 else im
                elif op == 9 and rs == 0 and 0x300 <= im < 0x400:
                    if im not in self.anims:
                        raise TranslateError(f"0x{p:08X}: animacao 0x{im:X} sem id servido")
                    new = self.anims[im]
                    self.log.append((p, f"animacao 0x{im:X} -> 0x{new:X}"))
                elif op != 9 and rs != SP and v is None and im >= 0x44 and im < 0x8000:
                    raise TranslateError(f"0x{p:08X}: base de tipo desconhecido (r{rs}) com +0x{im:X}")
                out[p] = (w & 0xFFFF0000) | new
            else:
                out[p] = w
        for p, hi in hi_need.items():
            if not unit.start <= p < unit.end:
                raise TranslateError(f"0x{p:08X}: lui fora da rotina")
            out[p] = (out[p] & 0xFFFF0000) | hi
        return [out[p] for p in range(unit.start, unit.end, 4)]

    def _address(self, p, a):
        for start, t in self.tables.items():
            if start <= a < start + t["size"]:
                return t["dest"] + a - start
        if a in self.globals:
            return self.globals[a]
        raise TranslateError(f"0x{p:08X}: endereco 0x{a:08X} sem par")

"""Simulador MIPS-I minimo (so o que as rotinas dos especiais do Sagat usam) para os testes de comportamento e o
diferencial EX2 x alpha de test_sagat_special_recipe.py. Sem coprocessador, multiplicacao nem excecoes; o atraso de carga
nao e simulado (o `check` da receita garante que nenhuma rotina depende dele). Chamadas `jal` para enderecos registrados
em `stubs` rodam em Python no lugar da funcao do jogo; qualquer outro alvo precisa estar na imagem de memoria."""
END = 0xFFFFFFF0


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


class Sim:
    def __init__(self):
        self.mem = {}
        self.r = [0] * 32
        self.stubs = {}
        self.events = []
        self.watch = None            # (lo, hi): lojas dentro dessa faixa viram eventos ('st', endereco, tamanho, valor)
        self.steps = 0

    # memoria
    def load(self, base, data):
        for i, b in enumerate(data):
            self.mem[base + i] = b

    def rb(self, a):
        return self.mem.get(a & 0xFFFFFFFF, 0)

    def rd(self, a, n):
        return sum(self.rb(a + i) << (8 * i) for i in range(n))

    def poke(self, a, n, v):
        for i in range(n):
            self.mem[(a + i) & 0xFFFFFFFF] = (v >> (8 * i)) & 0xFF

    def st(self, a, n, v):
        a &= 0xFFFFFFFF
        self.poke(a, n, v)
        if self.watch and self.watch[0] <= a < self.watch[1]:
            self.events.append(("st", a - self.watch[0], n, v & ((1 << (8 * n)) - 1)))

    def fetch(self, pc):
        if pc not in self.mem and (pc + 3) not in self.mem:
            raise RuntimeError(f"busca de instrucao fora da imagem: 0x{pc:08X}")
        return self.rd(pc, 4)

    # execucao
    def alu(self, pc):
        """Instrucao sem desvio."""
        w = self.fetch(pc)
        op, rs, rt, rd, sh, fn, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31, w & 63, w & 0xFFFF
        r = self.r
        if op == 0:
            a, b = r[rs], r[rt]
            if fn == 0:
                v = b << sh
            elif fn == 2:
                v = (b & 0xFFFFFFFF) >> sh
            elif fn == 3:
                v = s32(b) >> sh
            elif fn == 4:
                v = b << (a & 31)
            elif fn == 0x21:
                v = a + b
            elif fn == 0x23:
                v = a - b
            elif fn == 0x24:
                v = a & b
            elif fn == 0x25:
                v = a | b
            elif fn == 0x26:
                v = a ^ b
            elif fn == 0x27:
                v = ~(a | b)
            elif fn == 0x2A:
                v = int(s32(a) < s32(b))
            elif fn == 0x2B:
                v = int((a & 0xFFFFFFFF) < (b & 0xFFFFFFFF))
            else:
                raise RuntimeError(f"funcao R nao suportada 0x{fn:02X} em 0x{pc:08X}")
            if rd:
                r[rd] = v & 0xFFFFFFFF
            return
        if op == 9:
            v = r[rs] + s16(imm)
        elif op == 10:
            v = int(s32(r[rs]) < s16(imm))
        elif op == 11:
            v = int((r[rs] & 0xFFFFFFFF) < (s16(imm) & 0xFFFFFFFF))
        elif op == 12:
            v = r[rs] & imm
        elif op == 13:
            v = r[rs] | imm
        elif op == 14:
            v = r[rs] ^ imm
        elif op == 15:
            v = imm << 16
        elif op in (0x20, 0x21, 0x23, 0x24, 0x25):
            a = (r[rs] + s16(imm)) & 0xFFFFFFFF
            n = {0x20: 1, 0x24: 1, 0x21: 2, 0x25: 2, 0x23: 4}[op]
            v = self.rd(a, n)
            if op == 0x20:
                v = v - 0x100 if v & 0x80 else v
            if op == 0x21:
                v = s16(v)
            if rt:
                r[rt] = v & 0xFFFFFFFF
            return
        elif op in (0x28, 0x29, 0x2B):
            a = (r[rs] + s16(imm)) & 0xFFFFFFFF
            n = {0x28: 1, 0x29: 2, 0x2B: 4}[op]
            self.st(a, n, r[rt])
            return
        else:
            raise RuntimeError(f"opcode nao suportado 0x{op:02X} em 0x{pc:08X}")
        if rt:
            r[rt] = v & 0xFFFFFFFF

    def delay(self, pc):
        w = self.fetch(pc + 4)
        if (w >> 26) in (1, 2, 3, 4, 5, 6, 7) or ((w >> 26) == 0 and (w & 63) in (8, 9)):
            raise RuntimeError(f"desvio no atraso em 0x{pc + 4:08X}")
        self.alu(pc + 4)

    def step(self, pc):
        self.steps += 1
        if self.steps > 200000:
            raise RuntimeError("laco sem fim")
        w = self.fetch(pc)
        op, rs, rt, fn, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 63, w & 0xFFFF
        r = self.r
        if op == 0 and fn == 8:                       # jr
            tgt = r[rs]
            self.delay(pc)
            return tgt
        if op in (2, 3):
            tgt = (pc & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
            if op == 3:
                r[31] = pc + 8
                self.delay(pc)
                if tgt in self.stubs:
                    r[2] = self.stubs[tgt](self) & 0xFFFFFFFF
                    return pc + 8
                return tgt
            self.delay(pc)
            return tgt
        if op in (1, 4, 5, 6, 7):
            a, b = r[rs], r[rt]
            if op == 4:
                t = a == b
            elif op == 5:
                t = a != b
            elif op == 6:
                t = s32(a) <= 0
            elif op == 7:
                t = s32(a) > 0
            else:
                t = s32(a) >= 0 if rt == 1 else s32(a) < 0
            self.delay(pc)
            return pc + 4 + (s16(imm) << 2) if t else pc + 8
        self.alu(pc)
        return pc + 4

    def call(self, entry, args=(), sp=0x801FF000):
        self.r[29] = sp
        self.r[31] = END
        for i, a in enumerate(args):
            self.r[4 + i] = a
        pc = entry
        while pc != END:
            pc = self.step(pc)


class SimFull(Sim):
    """Sim com o que o handler da bola do Ryu (overlay 0x8004B154) usa alem do basico: `jalr`, multiplicacao e divisao (HI/LO)
    e o minimo do GTE: ctc2/cfc2/mtc2/mfc2, lwc2/swc2 e MVMVA com matriz de rotacao, vetor V0 e translacao (sf = 1). Sem
    excecoes (divisao por zero deixa HI/LO como estao)."""

    def __init__(self):
        super().__init__()
        self.hi = self.lo = 0
        self.cr = [0] * 32            # registradores de controle do GTE (matriz 0..4, translacao 5..7)
        self.dr = [0] * 32            # registradores de dados (VXY0 = 0, VZ0 = 1, MAC1..3 = 25..27)

    def step(self, pc):
        w = self.fetch(pc)
        if w >> 26 == 0 and w & 63 == 9:
            self.steps += 1
            tgt = self.r[(w >> 21) & 31]
            rd = (w >> 11) & 31 or 31
            self.delay(pc)
            self.r[rd] = pc + 8
            if tgt in self.stubs:
                self.r[2] = self.stubs[tgt](self) & 0xFFFFFFFF
                return pc + 8
            return tgt
        return super().step(pc)

    def alu(self, pc):
        w = self.fetch(pc)
        op, rs, rt, rd, fn = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31, w & 63
        r = self.r
        if op == 0 and fn in (0x10, 0x11, 0x12, 0x13, 0x18, 0x19, 0x1A, 0x1B):
            a, b = r[rs], r[rt]
            if fn == 0x10:
                r[rd] = self.hi & 0xFFFFFFFF
            elif fn == 0x12:
                r[rd] = self.lo & 0xFFFFFFFF
            elif fn == 0x11:
                self.hi = a
            elif fn == 0x13:
                self.lo = a
            elif fn == 0x18:
                p = s32(a) * s32(b)
                self.lo, self.hi = p & 0xFFFFFFFF, (p >> 32) & 0xFFFFFFFF
            elif fn == 0x19:
                p = (a & 0xFFFFFFFF) * (b & 0xFFFFFFFF)
                self.lo, self.hi = p & 0xFFFFFFFF, (p >> 32) & 0xFFFFFFFF
            elif fn == 0x1A and s32(b):
                q = abs(s32(a)) // abs(s32(b))
                q = q if (s32(a) < 0) == (s32(b) < 0) else -q
                self.lo, self.hi = q & 0xFFFFFFFF, (s32(a) - q * s32(b)) & 0xFFFFFFFF
            elif fn == 0x1B and (b & 0xFFFFFFFF):
                self.lo, self.hi = (a & 0xFFFFFFFF) // (b & 0xFFFFFFFF), (a & 0xFFFFFFFF) % (b & 0xFFFFFFFF)
            return
        if op == 0x12:
            self.cop2(w)
            return
        if op in (0x32, 0x3A):                        # lwc2 / swc2
            a = (r[rs] + s16(w & 0xFFFF)) & 0xFFFFFFFF
            if op == 0x32:
                self.dr[rt] = self.rd(a, 4)
            else:
                self.st(a, 4, self.dr[rt])
            return
        super().alu(pc)

    def cop2(self, w):
        rs, rt, rd = (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
        if w & (1 << 25):                              # comando
            if w & 0x3F != 0x12:
                raise RuntimeError(f"comando do GTE nao suportado 0x{w:08X}")
            sf, mx, v, cv = (w >> 19) & 1, (w >> 17) & 3, (w >> 15) & 3, (w >> 13) & 3
            if (mx, v, cv) != (0, 0, 0):
                raise RuntimeError(f"MVMVA nao suportado 0x{w:08X}")
            c = self.cr
            m = [[s16(c[0]), s16(c[0] >> 16), s16(c[1])], [s16(c[1] >> 16), s16(c[2]), s16(c[2] >> 16)],
                 [s16(c[3]), s16(c[3] >> 16), s16(c[4])]]
            vec = [s16(self.dr[0]), s16(self.dr[0] >> 16), s16(self.dr[1])]
            for i in range(3):
                acc = (s32(c[5 + i]) << 12) + sum(m[i][k] * vec[k] for k in range(3))
                self.dr[25 + i] = (acc >> (12 if sf else 0)) & 0xFFFFFFFF
            return
        if rs == 0:                                    # mfc2
            if rt:
                self.r[rt] = self.dr[rd] & 0xFFFFFFFF
        elif rs == 2:                                  # cfc2
            if rt:
                self.r[rt] = 0 if rd == 31 else self.cr[rd] & 0xFFFFFFFF
        elif rs == 4:
            self.dr[rd] = self.r[rt] & 0xFFFFFFFF
        elif rs == 6:
            self.cr[rd] = self.r[rt] & 0xFFFFFFFF
        else:
            raise RuntimeError(f"operacao do COP2 nao suportada 0x{w:08X}")

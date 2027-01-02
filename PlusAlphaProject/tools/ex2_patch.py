"""Motor comum dos patches que trazem golpes do EX2 para lutadores do proprio jogo (mod Character Patches): Pullum, Guile, Ryu e
C. Jack. A Chun-Li veio antes e tem a receita dela (chunli_patch_recipe.py), de onde sai este formato.

O que e de um lutador fica no modulo dele (`S`):
  NAME, PREFIX (do cabecalho C), HEADER, FIGHTER_ID, EX2_ID, FREE (fim do ultimo setor lido do overlay)
  ANIMS       {animacao do EX2: id no alpha}; os ids do alpha seguem o ultimo do banco dele
  ALIASES     {animacao do EX2: (id no alpha, a de ANIMS que tem o mesmo registro)}: so a entrada de colisao e propria
              (no lugar da de ANIMS, um id do proprio lutador: o registro que o jogo ja tem, quando as poses sao as mesmas)
  ROOMS       [(endereco do lado 1, bytes, confere)]: areas mortas do overlay ou do PAC para as poses que nao cabem na folga (opcional).
              Com `confere`, o plugin so escreve se a area estiver como no disco
  RECORDS     [(registro do EX2, {byte: valor})]; vao para REC_FIRST em diante; o byte 1 e o nivel de dano
  SPHERE_FIRST  vagas das esferas de ataque que as animacoes usam; BODY_FIRST, das esferas de corpo extras (se usam)
  ASM, SYMS, CONSTS {rotulo: [palavras]}, CODE_LABELS (rotinas de ASM que comecam codigo). Uma constante que e tabela do EX2 vale
              DISC, com o endereco e o tamanho em DATA: ela nao vai para o repositorio. O cabecalho leva zeros no lugar e a posicao
              no overlay do EX2, e o plugin a le do disco do jogador (com CRC)
  UNITS       [Unit], TABLES {endereco no EX2: (unidade, entradas)}, CALLS, GLOBALS, EXTRA_FIELDS, OVERRIDES, STUBS
  ENTRIES     [(endereco no overlay, rotulo, palavra original, tipo)]: "ptr" (ponteiro com um so leitor), "jal",
              "call" (uma instrucao qualquer que vira `jal`), "set" (rotulo ou valor) ou "hi"/"lo" (a metade de um endereco numa
              instrucao `lui`/`addiu`; a palavra original e dada pelo endereco que ela carregava)
  SHEET       copias do disco do EX2 para a folha de efeitos do PAC (secao 4): [(arquivo, posicao, passo, destino, passo, bytes, linhas)]
  GUEST       (id no EX2, animacoes, registros): golpe de um segundo doador (opcional). As animacoes e os registros dele sao os
              ultimos de ANIMS e de RECORDS; as rotinas e as tabelas (UNITS, DATA) sao sempre do primeiro
  STILL       animacoes novas que nao levam o corpo para a frente nem para tras (o z do quadril vira 0; opcional)
  DEFINES     {nome: valor} para o cabecalho C (opcional)
  COUNTERS    campos do lutador que os comandos novos usam (tem de estar livres no overlay)
  build_extra(sides)  opcional
  OWN         {id novo no alpha: (animacao do lutador com as mesmas poses, entrada de colisao)}: golpe sem nada do EX2. Com EX2_ID = None;
              RECORDS cita entao registros do proprio lutador, e OWN_ROOM sao bytes livres depois dos dados, para o plugin

Na folga entre o overlay e o PAC: constantes e tabelas de saltos, codigo (ASM e rotinas traduzidas), a copia do registro da 0x300
(que sai do lugar para o indice de animacoes crescer) e os dados do EX2, que o plugin le do disco do jogador (ex2_patch.c)."""
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view"), str(TOOLS_DIR / "model_view2")]
import chunli_goku_ball as GB  # noqa: E402  (instrucoes do GTE)
import ex2_anims as A  # noqa: E402
import ex2_formats as X  # noqa: E402
import ex2_hits as H  # noqa: E402
import ex2_moves_recipe as M  # noqa: E402
import ex2_to_alpha as C  # noqa: E402
import ex2_translate as T  # noqa: E402
import formats as F  # noqa: E402
import sagat_special_recipe as SP  # noqa: E402  (montador)

DISC = None                                 # CONSTS: as palavras vem do overlay do EX2, no endereco que DATA da
OVL_BASE, SIDE_DELTA, PAC_BASE = 0x80043000, 0x49A00, 0x8004E800
PLAYER, PLAYER_STEP = 0x801D4EA0, 0x1528
READERS = 0x801B30F0                        # tabela de leitores de comando do executavel: o tipo do comando e um indice dela
EX2_EXE, EX2_EXE_LOAD = "SLUS_011.05", 0x80130000
SHEET_SECTION = 4
OBJ_AREA_E, OBJ_AREA = 0xD8, 0xB4           # area de desenho de um objeto: EX2 e alpha
OBJ_FIELDS = {0x74: 0x72, 0xB4: 0x10B4, 0xB8: 0x10B8, 0xBC: 0x10BC, 0xBF: 0x10BF, 0xC2: 0x10C0, 0xC4: 0x10C1}
OBJ_BYTES = (0xC2, 0xC4)                    # raio e marcas: meia palavra no EX2, byte no alpha
SPAD = 0x1F80

# Leitor de comando do EX2 (tipo 0x0D): aceita o botao uma direcao antes e da um quadro a mais por direcao (docs/PATCHES.md).
READER = T.Unit("reader", 0x801A5E84, 0x801A6058, {4: "F", 5: "P", 6: "P"})
READER_CALLS = {0x801A63B4: 0x80158F58, 0x801A6870: 0x801592AC}
READER_TIME = {a: (0x24020009, 0x2402000B, "tempo do tipo 0x0D") for a in (0x801A5F10, 0x801A5F50, 0x801A5FC4)}

EXE = {**M.EXE, "F_SLOT": 0x80123CA8, "F_BALL": 0x8014E3C4, "ADDPRIM": 0x8010C72C, "RAND": 0x801938B0, "ROTMATRIX": 0x8019E440,
       "SETSEMI": 0x801948DC, "SETFT4": 0x80194990, "SQRT": 0x8019CA30, "NOTIFY": 0x80150318, "ATAN": 0x8019EFD0,
       "MOVE": 0x80159FD8, "SETG3": 0x80194954, "SETGT3": 0x80194968}
CALLS = {**M.CALLS, 0x8013ECEC: "F_ADV", 0x801A78B0: "F_INTEG", 0x801A7B18: "F_SCRIPT", 0x801B6B04: "F_SFX", 0x801A9ED4: "F_DAMAGE",
         0x80140B34: "F_HANDS", 0x8019AFF0: "NOTIFY", 0x8019AED4: "F_BALL", 0x801C0D58: "RAND", 0x801C55E8: "SETFT4",
         0x801C54E8: "SETSEMI", 0x801C8CE8: "ROTMATRIX", 0x801C7988: "SQRT", 0x8013576C: "ADDPRIM"}
GLOBALS = {**M.GLOBALS, **{0x801E5F24 + k: 0x801D19B4 + k for k in range(0, 0x70, 2)}, 0x801E5E52: 0x801C2E22, 0x801F5494: 0x801EBBF8,
           **{0x801E64E0 + k: 0x801D34C0 + k for k in (0, 7, 0x4E, 0x52, 0x56, 0x58)}, 0x801EB0EC: 0x801D7974, 0x801EB0D0: 0x801D78F8}


# Clarao dos supers criado direto (EX2 0x8017ED14, cena do nivel 3): a0 = lutador. Debita a ultima barra.
ASM_SUPER_FX = """
super_fx:
    addiu sp, sp, -0x18
    sw    ra, 0x14(sp)
    jal   F_EFFECT
    sw    a0, 0x10(sp)
    lw    a0, 0x10(sp)
    lw    ra, 0x14(sp)
    beqz  v0, sf_end
    addiu sp, sp, 0x18
    ori   v1, zero, 1
    sb    v1, 0(v0)
    ori   v1, zero, 8
    sb    v1, 2(v0)
    ori   v1, zero, 7
    sh    v1, 0x3a(v0)
    sh    zero, 0xa(v0)
    sh    zero, 8(v0)
    lbu   v1, 0x70(a0)
    nop
    andi  v1, v1, 1
    sb    v1, 3(v0)
sf_end:
    jr    ra
    nop
"""


def decision(moves, reader_field=None):
    """ASM da entrada 1 do overlay: os comandos novos, lidos em todos os quadros e na ordem dada, antes dos do lutador. Cada golpe:
    {"state", "ctr", "command" (rotulo), "bars" (1 ou 3), "three" (mascara dos tres botoes juntos, a regra do Tiger Storm do Sagat),
    "clear" (contadores a zerar), "check" (rotina propria: v0 = 0 recusa)}. So no chao; cancela o que os supers cancelam (0xF)."""
    out = ["decide:", "addiu sp, sp, -0x28", "sw ra, 0x24(sp)", "sw s0, 0x20(sp)", "move s0, a0"]
    if reader_field is not None:
        out += ["lui v0, %hi(reader)", "addiu v0, v0, %lo(reader)", f"sw v0, {reader_field}(s0)"]
    for n, m in enumerate(moves):
        no, ok = f"d_next{n}", f"d_ok{n}"
        bars = 0x32 * m["bars"]
        out += [f"ori v0, zero, {m['state']}", "sw v0, 0x10(sp)", "move a0, s0", f"addiu a1, s0, {m['ctr']}",
                f"lui a2, %hi({m['command']})", f"addiu a2, a2, %lo({m['command']})", "jal F_MATCH", "addiu a3, sp, 0x18",
                "andi v0, v0, 0xffff", f"beqz v0, {no}", "lbu v1, 0x1513(s0)", "ori v0, zero, 3", f"beq v1, v0, {no}",
                "lbu v0, 0x1515(s0)", "nop", f"sltiu v0, v0, {bars}", f"beqz v0, {ok}", "lui v0, 0x801d", "lhu v0, 0x7894(v0)", "nop",
                "andi v0, v0, 0x2000", f"beqz v0, {no}", "nop", f"{ok}:"]
        if m.get("three"):                                   # os tres botoes seguros, ou apertados em ate tres leituras; o computador ja decidiu
            out += ["lhu v0, 0x70(s0)", "lhu a0, 0x1500(s0)", "andi v0, v0, 2", f"bnez v0, d_go{n}", f"andi v0, a0, {m['three']}",
                    f"xori v0, v0, {m['three']}", f"beqz v0, d_go{n}", "lhu v0, 0x1504(s0)", "lhu v1, 0x1502(s0)", "nop", "xor v0, v0, v1", "xor v1, v1, a0", "or v0, v0, v1", f"andi v0, v0, {m['three']}",
                    f"xori v0, v0, {m['three']}", f"bnez v0, {no}", "nop", f"d_go{n}:"]
        if m.get("check"):
            out += [f"jal {m['check']}", "move a0, s0", f"beqz v0, {no}", "nop"]
        out += ["move a0, s0", "ori a1, zero, 0xF", "jal F_PERM", f"ori a2, zero, {m['state']}", f"beqz v0, {no}", "move a0, s0",
                "jal F_SETMODE", "ori a1, zero, 0x13", f"ori v0, zero, {m['state']}", "sb v0, 0x1517(s0)"]
        out += [f"sw zero, {c}(s0)" for c in (m["ctr"], *m.get("clear", ()))]
        out += ["lbu v0, 0x18(sp)", "b d_leave", "sb v0, 0x1518(s0)", f"{no}:"]
    out += ["jal OLD_DECIDE", "move a0, s0", "d_leave:", "lw ra, 0x24(sp)", "lw s0, 0x20(sp)", "jr ra", "addiu sp, sp, 0x28"]
    return "\n".join(out) + "\n"


def dispatch(states, label="specials"):
    """ASM da entrada 2 (ou da 3, com label="throws"): {estado: rotina}; os outros estados seguem o despacho do lutador."""
    out = [f"{label}:", "lbu v0, 0x1517(a0)"]
    for n, state in enumerate(states):
        out += [f"ori v1, zero, {state}", f"beq v0, v1, {label[0]}_state{n}", "nop"]
    out += [f"j OLD_{label.upper()}", "nop"]
    for n, routine in enumerate(states.values()):
        out += [f"{label[0]}_state{n}:", f"j {routine}", "nop"]
    return "\n".join(out) + "\n"


class RecipeError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise RecipeError(message)


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def crc(d):
    return zlib.crc32(d) & 0xFFFFFFFF


def align(n, k=4):
    return n + -n % k


Unit = T.Unit


FIGHTER_BYTES = 0x1528                      # tamanho do lutador no alpha: campos do EX2 alem dele nao existem


class Translator(T.Translator):
    """O tradutor das rotinas de lutador, com os objetos (magias): "O" objeto, "R" a area de desenho dele, e os tipos guardados na
    pilha. As instrucoes do GTE passam como sao."""

    def _step(self, st, p, w):
        op, rs, rt, rd, im = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31, w & 0xFFFF
        if op == 0x2B and rs == T.SP:
            new = dict(st)
            new.pop(("S", im), None)
            if rt in st:
                new["S", im] = st[rt]
            return new
        new = super()._step(st, p, w)
        kind = None
        if op == 0x23 and rs == T.SP:
            kind = st.get(("S", im))
        elif op == 0x23 and st.get(rs) == "O" and im in (0xB4, 0x68):
            kind = "F"
        elif op == 0x23 and st.get(rs) == "O" and im == 0xB8:
            kind = "R"
        elif op == 9 and st.get(rs) == "O":
            kind = "R" if im >= OBJ_AREA_E else "O" if im == 0 else None
        elif op == 9 and st.get(rs) == "R":
            kind = "R"
        elif op == 0 and w & 63 == 0x21 and "R" in (st.get(rs), st.get(rt)):
            kind = "R"
        elif op == 0x12 and rs in (0, 2):                    # mfc2, cfc2
            new.pop(rt, None)
            return new
        if kind is not None and (rd if op == 0 else rt):
            new[rd if op == 0 else rt] = kind
        return new

    def translate(self, unit, dest):
        self._objects(unit)
        words = super().translate(unit, dest)
        for k, w in enumerate(words):                        # `j` dentro da rotina vira desvio: um alvo de `j` seria uma raiz de codigo
            if w >> 26 == 2:                                 # nativo no meio dela, e o laco que passa por ele cairia no interpretador
                words[k] = 0x10000000 | ((w & 0x3FFFFFF) - ((dest + 4 * k + 4) >> 2 & 0x3FFFFFF)) & 0xFFFF
        return words

    def _objects(self, unit):
        """As trocas dos campos de objeto viram trocas prontas, antes da traducao comum."""
        jt = [t for t in self.tables.values() if t.get("code") and t.get("unit") == unit.name]
        unit.jump_targets = [a for t in jt for a in t["targets"]]
        states = self._flow(unit)
        for p in range(unit.start, unit.end, 4):
            w, st = self.word(p), states.get(p, {})
            op, rs, im = w >> 26, w >> 21 & 31, w & 0xFFFF
            kind = st.get(rs)
            if p in self.overrides:
                continue
            if kind == "F" and (op in T.LOADS or op in T.STORES):
                try:
                    beyond = T.field(im, self.extra) >= FIGHTER_BYTES
                except T.TranslateError as error:
                    raise T.TranslateError(f"0x{p:08X}: {error}") from None
                if beyond:
                    raise T.TranslateError(f"0x{p:08X}: campo +0x{im:X} alem do lutador do alpha")
            if op in (0x32, 0x3A) and kind in ("F", "O"):
                raise T.TranslateError(f"0x{p:08X}: GTE direto sobre um campo")
            if kind == "O" and (op in T.LOADS or op in T.STORES or op == 9) and im >= 0x74:
                if im >= OBJ_AREA_E:
                    new = im - OBJ_AREA_E + OBJ_AREA
                elif im in OBJ_FIELDS:
                    new = OBJ_FIELDS[im]
                elif 0xAC <= im <= 0xB0:
                    new = im
                else:
                    raise T.TranslateError(f"0x{p:08X}: campo de objeto +0x{im:X}")
                if im in OBJ_BYTES:
                    if op not in (0x25, 0x29):
                        raise T.TranslateError(f"0x{p:08X}: campo de objeto +0x{im:X} com outro tamanho")
                    op = {0x25: 0x24, 0x29: 0x28}[op]
                self.overrides[p] = (w, op << 26 | w & 0x03FF0000 | new, "campo de objeto")
            elif kind == "R" and (op in T.LOADS or op in T.STORES or op == 9):
                self.overrides[p] = (w, w, "area de desenho")

    def _address(self, p, a):
        return a if a >> 16 == SPAD else super()._address(p, a)


# ---------------------------------------------------------------- fontes e guardas
def load_files(S):
    i, e = S.FIGHTER_ID, S.EX2_ID
    files = {"ovl": [C.read_disc(C.DISC_A, f"OVL/PL{i:02X}_1.OVL"), C.read_disc(C.DISC_A, f"OVL2/PL{i:02X}_2.OVL")],
             "pac": C.read_disc(C.DISC_A, f"PL/P{i:02X}.PAC"), "ex2_exe": C.read_disc(C.DISC_E, EX2_EXE), "ex2_ovl": b""}
    if e is not None:
        files.update(ex2_ovl=C.read_disc(C.DISC_E, f"OVL/PL{e:02X}_1.OVL"), ex2_pac=C.read_disc(C.DISC_E, X.pac_path(e)))
    if getattr(S, "GUEST", None):
        files["guest_pac"] = C.read_disc(C.DISC_E, X.pac_path(S.GUEST[0]))
    files["sheet"] = {s[0]: C.read_disc(C.DISC_E, s[0]) for s in S.SHEET}
    return files


def new_ids(S):
    """{animacao do EX2: id no alpha}, com as que so tem entrada propria (em OWN, o id novo nos dois lugares)."""
    return {**{i: i for i in getattr(S, "OWN", {})}, **S.ANIMS, **{i: a for i, (a, _same) in getattr(S, "ALIASES", {}).items()}}


def layout(S, pac):
    so = F.sections(pac)
    bank, first = so[0], min(new_ids(S).values())
    k = first - 0x300
    rec0 = 4 * (k + 1)
    need(u32(pac, bank + 4 * k) == 0x08000000 and u32(pac, bank) == rec0, "indice de animacoes mudou")
    offs = sorted({u32(pac, bank + 4 * i) for i in range(k)})
    shared = [i for i in range(k) if u32(pac, bank + 4 * i) == rec0]            # as animacoes do registro que sai do lugar
    ids = new_ids(S)
    need(sorted(ids.values()) == list(range(first, first + len(ids))), "ids novos fora de sequencia")
    need(4 * len(ids) <= offs[1] - rec0, "o indice nao cabe no lugar do registro da 0x300")
    return {"bank": bank, "index": bank + 4 * k, "first": first, "rec0": bank + rec0, "rec0_size": offs[1] - rec0, "shared": shared,
            "sec6": so[6], "sec7": so[7], "sheet": so[SHEET_SECTION], "sheet_end": so[SHEET_SECTION + 1]}


def check_sources(S, files, at, spheres, bodies):
    pac = files["pac"]
    s6, s7 = pac[at["sec6"]:at["sec6"] + H.SEC6_SIZE], pac[at["sec7"]:]
    used = [set(), set(), set()]
    for e in H.entry_table(s7).values():
        for k in range(3):
            used[k] |= H.used_indices(e)[k]
    free = H.free_slots(s6[H.REC_OFF:H.ATK_OFF], 32, used[0], H.filler_record(s6))
    need(set(range(S.REC_FIRST, S.REC_FIRST + len(S.RECORDS))) <= set(free), "vagas de registro ocupadas")
    free = H.free_slots(s6[H.ATK_OFF:H.XBODY_OFF], 8, used[1], bytes(8))
    need(set(range(S.SPHERE_FIRST, S.SPHERE_FIRST + spheres)) <= set(free), "vagas de esfera ocupadas")
    if bodies:
        free = H.free_slots(s6[H.XBODY_OFF:H.XBODY_OFF + 0x800], 8, used[2], bytes(8))
        need(set(range(S.BODY_FIRST, S.BODY_FIRST + bodies)) <= set(free), "vagas de esfera de corpo ocupadas")
    # as de OWN podem ser sobras do jogo (id sem animacao): a palavra antiga e conferida antes da troca
    need(not any(u32(s7, 4 * i) for i in new_ids(S).values() if i not in getattr(S, "OWN", {})), "entradas de colisao ocupadas")
    for side, ovl in enumerate(files["ovl"]):
        need(align(len(ovl), 2048) == S.FREE - OVL_BASE, "tamanho do overlay mudou")
        words = struct.unpack(f"<{len(ovl) // 4}I", ovl[:len(ovl) & ~3])
        for addr, _label, old, kind in S.ENTRIES:
            if kind == "ptr":
                a = old + SIDE_DELTA * side
                jump = a >> 2 & 0x3FFFFFF
                need([k for k, w in enumerate(words) if w in (a, 0x08000000 | jump, 0x0C000000 | jump)] == [(addr - OVL_BASE) // 4],
                     f"0x{old:08X} tem outro chamador")
        need(not any(w & 0xFFFF in S.COUNTERS and w >> 26 in (9, 0x23, 0x2B) and w >> 21 & 31 for w in words), "contador em uso")
    # +0x1370..+0x1393: a posicao anterior dos pontos de acerto, que o motor regrava a cada golpe (0x801217EC); dai a +0x13BB, os
    # rascunhos dos golpes do lutador
    need(not any(0x1370 <= c < 0x13BC for c in S.COUNTERS), "contador no vetor de pontos de acerto do motor")
    for name, src, src_step, dst, dst_step, size, rows in S.SHEET:
        need(all(at["sheet"] + dst + dst_step * r + size <= at["sheet_end"] for r in range(rows)), "copia fora da folha de efeitos")
        need(not any(any(pac[at["sheet"] + dst + dst_step * r:][:size]) for r in range(rows)), "a folha de efeitos esta ocupada")
        need(len(files["sheet"][name]) >= src + src_step * (rows - 1) + size, "arquivo de textura curto")


# ---------------------------------------------------------------- codigo
def asm(src, base, syms):
    """O montador, mais as instrucoes do GTE e `%lo(rotulo)(registrador)`."""
    lines, special = [], {}
    count = 0
    for raw in src.splitlines():
        line = raw.split("#")[0].strip()
        if not line:
            continue
        if "%lo(" in line and line.endswith(")") and ")(" in line:
            head, _, tail = line.partition("%lo(")
            name, _, reg = tail.partition(")(")
            line = f"{head}{((syms[name] + 0x8000) & 0xFFFF) - 0x8000}({reg}"
        if not line.endswith(":"):
            word = None if line.partition(" ")[0] in ("mult", "mflo") else GB._special(line)
            if word is not None:
                special[count], line = word, "nop"
            count += 1
        lines.append(line)
    words, labels = SP.asm("\n".join(lines), base, syms)
    for i, word in special.items():
        words[i] = word
    return words, labels


def half(word, address, kind):
    """A palavra de um `lui` ("hi") ou `addiu` ("lo") com a metade de outro endereco."""
    return word & 0xFFFF0000 | (address + 0x8000 >> 16 if kind == "hi" else address) & 0xFFFF


def side_code(S, side, files):
    """(palavras, rotulos, endereco, posicao do codigo) de um lado."""
    d, base = SIDE_DELTA * side, S.FREE + SIDE_DELTA * side
    ovl, exe = files["ex2_ovl"], files["ex2_exe"][0x800:]
    labels, at, words = {}, base, []
    tables_at = {name: (a, size) for a, (name, size) in getattr(S, "DATA", {}).items()}
    for name, values in S.CONSTS.items():
        labels[name] = at
        if values is DISC:
            a, size = tables_at[name]
            words += struct.unpack_from(f"<{size // 4}I", ovl, a - M.EX2_BASE)
        else:
            words += list(values(side) if callable(values) else values)
        at = base + 4 * len(words)
    tables = {}
    for start, (unit, count) in S.TABLES.items():
        targets = [u32(ovl, start - M.EX2_BASE + 4 * k) for k in range(count)]
        tables[start] = {"size": 4 * count, "dest": at, "code": True, "unit": unit, "targets": targets}
        at += 4 * count
        words += [0] * count
    code = at
    olds = {f"OLD_{label.upper()}": old + d for _a, label, old, kind in S.ENTRIES if kind == "ptr"}
    syms = {**EXE, **S.SYMS, **olds, "SIDE": side, **labels, **{k: v + d for k, v in getattr(S, "OVL_SYMS", {}).items()}}
    units = list(S.UNITS) + ([READER] if getattr(S, "USE_READER", True) else [])
    first, _ = asm(S.ASM, code, {**syms, **{u.name: code for u in units}})
    where, pos = {}, code + 4 * len(first)
    for u in units:
        where[u.name] = pos
        pos += u.end - u.start
    made, asm_labels = asm(S.ASM, code, {**syms, **where})
    labels.update(asm_labels)
    labels.update(where)
    for t in tables.values():
        u = next(u for u in units if u.name == t["unit"])
        need(all(u.start <= x < u.end for x in t["targets"]), f"tabela de saltos de {u.name}")
        words[(t["dest"] - base) // 4:(t["dest"] - base) // 4 + len(t["targets"])] = [where[u.name] + x - u.start for x in t["targets"]]
    calls = {**CALLS, **{u.start: u.name for u in S.UNITS}, **S.CALLS}
    known = {**EXE, **labels, **syms}
    calls = {k: v if v in (None, T.ZERO) or isinstance(v, int) else known.get(v) for k, v in calls.items()}
    calls = {k: v for k, v in calls.items() if v is not None or {**CALLS, **S.CALLS}.get(k, 0) is None}
    data = {a: {"size": size, "dest": labels[name]} for a, (name, size) in getattr(S, "DATA", {}).items()}
    body, log = [], []
    for u in S.UNITS:
        over = {a: (old, new(known, side) if callable(new) else new, why) for a, (old, new, why) in S.OVERRIDES.items()}
        tr = Translator(ovl, M.EX2_BASE, calls, {**tables, **data}, {**GLOBALS, **S.GLOBALS}, new_ids(S) | getattr(S, "ANIM_SAME", {}),
                        {**M.EXTRA_FIELDS, **S.EXTRA_FIELDS}, over)
        body += tr.translate(T.Unit(u.name, u.start, u.end, u.args), where[u.name])
        log += tr.log
    if READER in units:
        tr = T.Translator(exe, EX2_EXE_LOAD, {**READER_CALLS, READER.start: where["reader"]}, {}, {}, {}, overrides=READER_TIME)
        body += tr.translate(READER, where["reader"])
    return words + made + body, labels, base, code, log


def reader_kind(field, side):
    """Tipo de comando que cai no ponteiro do leitor, guardado no campo `field` do lutador."""
    kind, rest = divmod(PLAYER + PLAYER_STEP * side + field - READERS, 4)
    need(rest == 0 and kind < 0x10000, "tipo do leitor fora do alcance")
    return kind


def command(field, *halves):
    """CONSTS: comando lido com o leitor do EX2: (passos, direcoes..., botoes)."""
    def make(side):
        h = [reader_kind(field, side), len(halves) - 1, *halves]
        h += [0] * (len(h) % 2)
        return struct.unpack(f"<{len(h) // 2}I", struct.pack(f"<{len(h)}H", *h))
    return make


def disc_fill(S, labels, base):
    """[(arquivo do EX2, posicao no arquivo, bytes, posicao em words)] das constantes DISC: o que o plugin le do disco."""
    tables_at = {name: (a, size) for a, (name, size) in getattr(S, "DATA", {}).items()}
    return [(f"OVL/PL{S.EX2_ID:02X}_1.OVL", tables_at[name][0] - M.EX2_BASE, tables_at[name][1], (labels[name] - base) // 4)
            for name, values in S.CONSTS.items() if values is DISC]


# ---------------------------------------------------------------- dados do EX2 (o que o plugin monta)
def still_bytes(first):
    """Onde fica o z do quadril numa pose: s16 no primeiro quadro da animacao, s8 nos outros."""
    return (4, 5) if first else (2,)


def move_data(S, files, at):
    """(dados, {id do EX2: registro}, {id do EX2: entrada}, registros, esferas, corpos, [poses de cada ROOMS]); `at`: posicao do bloco a
    partir do banco. Com GUEST, o que vem do segundo doador fica depois, em cada uma das partes."""
    guest = getattr(S, "GUEST", None)
    if S.EX2_ID is None:
        return own_data(S, files)
    if not guest:
        return donor_data(S, files, at, files["ex2_pac"], list(S.ANIMS), S.RECORDS, S.REC_FIRST, S.SPHERE_FIRST, getattr(S, "BODY_FIRST", 0))
    _id, anims, records = guest
    need(tuple(S.ANIMS)[-len(anims):] == tuple(anims) and tuple(r for r, _c in S.RECORDS)[-len(records):] == tuple(records), "GUEST nao esta no fim")
    cut = len(S.RECORDS) - len(records)
    one = donor_data(S, files, at, files["ex2_pac"], list(S.ANIMS)[:-len(anims)], S.RECORDS[:cut], S.REC_FIRST, S.SPHERE_FIRST, S.BODY_FIRST)
    two = donor_data(S, files, at + len(one[0]), files["guest_pac"], list(anims), S.RECORDS[cut:], S.REC_FIRST + cut,
                     S.SPHERE_FIRST + len(one[4][0]), S.BODY_FIRST + len(one[5][0]), own=False)
    moved = [{i: p + len(one[0]) for i, p in two[k].items()} for k in (1, 2)]
    return (one[0] + two[0], {**one[1], **moved[0]}, {**one[2], **moved[1]},
            *((list(one[k][0].items()) + list(two[k][0].items()), one[k][1] + two[k][1]) for k in (3, 4, 5)), one[6])


def own_data(S, files):
    """move_data de um golpe sem nada do EX2: as entradas de colisao de OWN e registros do proprio lutador com RECORDS mudado."""
    out, entry_at, at = bytearray(), {}, F.sections(files["pac"])[6] + H.REC_OFF
    for i, (_same, entry) in S.OWN.items():
        entry_at[i] = len(out)
        out += entry
    out += bytes(-len(out) % 4) + bytes(getattr(S, "OWN_ROOM", 0))
    recs = bytearray(b"".join(files["pac"][at + 32 * r:][:32] for r, _c in S.RECORDS))
    for k, (_r, changes) in enumerate(S.RECORDS):
        for byte, value in changes.items():
            recs[32 * k + byte] = value
    return bytes(out), {}, entry_at, ({r: S.REC_FIRST + k for k, (r, _c) in enumerate(S.RECORDS)}, bytes(recs)), ({}, b""), ({}, b""), []


RAM_MIRROR, LAST_POSE = 0x200000, 0x08000000


def pose_word(word, keyed):
    """Posicao de uma pose, contada do banco. Numa animacao com poses de duracao variavel (marca 2 do registro), o motor toma o bit 27 por
    fim (0x80117084), e uma posicao negativa o tem: a pose e lida pelo espelho da RAM, 2 MB acima."""
    return word + RAM_MIRROR & 0xFFFFFFFF if keyed and word & LAST_POSE else word


def other_form(r):
    """O mesmo giro de um osso escrito do outro jeito: os tres angulos dao a mesma matriz."""
    return [(r[0] + 0x800) & 0xFFF, (0x800 - r[1]) & 0xFFF, (r[2] + 0x800) & 0xFFF]


def turn_cost(a, b):
    """O que o EX2 compara (0x8013F280): quanto x e z andam de uma pose a outra, pelo lado mais curto."""
    return sum(abs((b[k] - a[k] + 0x800 & 0xFFF) - 0x800) for k in (0, 2))


def short_turns(rots):
    """Poses de uma animacao interpolada. Entre duas poses os motores andam cada angulo em separado. O do EX2 antes escolhe, por osso, a
    forma do giro mais perto da pose seguinte; o do alpha nao, e o osso dava a volta pelo lado errado. A escolha vem feita nas poses."""
    out = [list(rots[0])]
    for rot in rots[1:]:
        pose = []
        for k in range(0, len(rot), 3):
            was, turn = out[-1][k:k + 3], list(rot[k:k + 3])
            pose += other_form(turn) if turn_cost(was, other_form(turn)) < turn_cost(was, turn) else turn
        out.append(pose)
    return out


def donor_data(S, files, at, pac, ids, records, rec_first, sphere_first, body_first, own=True):
    """move_data de um doador so. `own`: o primeiro, o unico com ALIASES e ROOMS."""
    sec = X.split_sections(pac)
    bank, hits = sec[3][0], [pac[a:b] for a, b in (sec[0], sec[1])]
    anims, entries = {a["id"]: a for a in X.decode_anims(pac)}, H.entry_table(hits[1])
    out, anim_at, fix = bytearray(), {}, []
    still = getattr(S, "STILL", ())
    for i in ids:
        a = anims[i]
        while a["same"] is not None:
            a = anims[a["same"]]
        need(a["end"] != "jump", f"0x{i:X}: registro com salto")
        off = u32(pac, bank + 4 * (i - 0x300))
        anim_at[i] = len(out)
        out += pac[bank + off:bank + off + 8]
        keyed = pac[bank + off + 4] & 2
        frames = a["frames"]
        if keyed:
            frames = [{**f, "rot": r} for f, r in zip(frames, short_turns([f["rot"] for f in frames]))]
        for k, (dur, hands) in enumerate(A._ex2_frames(pac, bank, off)):
            need(not (i in still and a["move"]), "STILL so vale para animacao sem deslocamento proprio")
            fix.append((len(out) + 4, A.encode_pose(frames[k], k == 0, a["move"]), k == 0, i in still, keyed))
            out += struct.pack("<HBBI", dur, hands, 0, 0)
        out += struct.pack("<II", 0, 0x08000000 | {"stop": 0, "loop": 1}[a["end"]])
    rooms, r = [bytearray() for _ in (getattr(S, "ROOMS", ()) if own else ())], 0
    alpha_bank = PAC_BASE + F.sections(files["pac"])[0]
    for pos, pose, first, hold, keyed in fix:                             # as areas mortas primeiro, uma depois da outra; o resto, na folga
        while r < len(rooms) and len(rooms[r]) + len(pose) > S.ROOMS[r][1]:
            r += 1
        if r < len(rooms):
            struct.pack_into("<I", out, pos, pose_word((S.ROOMS[r][0] - alpha_bank + len(rooms[r])) & 0xFFFFFFFF, keyed))
            rooms[r] += pose
        else:
            struct.pack_into("<I", out, pos, pose_word((at + len(out)) & 0xFFFFFFFF, keyed))
            out += pose
            if hold:
                for k in still_bytes(first):
                    out[len(out) - len(pose) + k] = 0
    for b in rooms:
        b += bytes(-len(b) % 4)
    ids = [*ids, *(getattr(S, "ALIASES", ()) if own else ())]
    used = {i: H.used_indices(entries[i]) for i in ids if i in entries}
    spheres = sorted(set().union(*(u[1] for u in used.values()))) if used else []
    rec_map = {r: rec_first + k for k, (r, _b) in enumerate(records)}
    need(set().union(*(u[0] for u in used.values())) <= set(rec_map) if used else True, "registro de golpe sem vaga")
    bodies = sorted(set().union(*(u[2] for u in used.values()))) if used else []
    body_map = {b: body_first + k for k, b in enumerate(bodies)}
    sphere_map = {s: sphere_first + k for k, s in enumerate(spheres)}
    entry_at = {}
    for i in ids:
        if i in used:
            entry_at[i] = len(out)
            out += H.rewrite_header(entries[i], rec_map, sphere_map, body_map)
    out += bytes(-len(out) % 4)
    recs = bytearray(b"".join(H.translate_record(hits[0][H.REC_OFF + 32 * r:][:32]) for r in rec_map))
    for k, (_r, changes) in enumerate(records):
        for byte, value in changes.items():
            recs[32 * k + byte] = value
    return (bytes(out), anim_at, entry_at, (rec_map, bytes(recs)),
            (sphere_map, b"".join(hits[0][H.ATK_OFF + 8 * s:][:8] for s in spheres)),
            (body_map, b"".join(hits[0][H.XBODY_OFF + 8 * b:][:8] for b in bodies)), [bytes(b) for b in rooms])


def same_poses(files, ex2_id, alpha_id):
    """A animacao do EX2 tem os mesmos quadros e as mesmas poses da animacao do lutador no alpha?"""
    ex2, pac = files["ex2_pac"], files["pac"]
    bank2, bank = X.split_sections(ex2)[3][0], F.sections(pac)[0]
    anims = {a["id"]: a for a in X.decode_anims(ex2)}
    a = anims[ex2_id]
    while a["same"] is not None:
        a = anims[a["same"]]
    at = bank + u32(pac, bank + 4 * (alpha_id - 0x300)) + 8
    for k, (dur, hands) in enumerate(A._ex2_frames(ex2, bank2, u32(ex2, bank2 + 4 * (a["id"] - 0x300)))):
        pose = A.encode_pose(a["frames"][k], k == 0, a["move"])
        if pac[at + 8 * k:at + 8 * k + 4] != struct.pack("<HBB", dur, hands, 0) or pac[bank + u32(pac, at + 8 * k + 4):][:len(pose)] != pose:
            return False
    return u32(pac, at + 8 * len(a["frames"])) == 0


def build(S, files):
    at = layout(S, files["pac"])
    sides = []
    for side in (0, 1):
        d, pac = SIDE_DELTA * side, PAC_BASE + SIDE_DELTA * side
        words, labels, base, code, log = side_code(S, side, files)
        end = base + 4 * len(words)
        rec0 = align(end, 16)
        data = align(rec0 + at["rec0_size"], 16)
        bank = pac + at["bank"]
        blob, anim_at, entry_at, recs, spheres, bodies, rooms = move_data(S, files, (data - bank) & 0xFFFFFFFF)
        if side == 0:
            check_sources(S, files, at, len(spheres[0]), len(bodies[0]))
        need(data + len(blob) <= pac, f"sem espaco: passa {data + len(blob) - pac} bytes do PAC")
        index = [(pac + at["index"] + 4 * (a - at["first"]), (data + anim_at[i] - bank) & 0xFFFFFFFF) for i, a in S.ANIMS.items()]
        ids = new_ids(S)
        for i, (a, same) in getattr(S, "ALIASES", {}).items():
            if same in S.ANIMS:
                where = (data + anim_at[same] - bank) & 0xFFFFFFFF
            else:
                need(same not in [0x300 + k for k in at["shared"]] and same_poses(files, i, same), f"0x{i:X} nao e a 0x{same:X} do jogo")
                where = u32(files["pac"], at["bank"] + 4 * (same - 0x300))
            index.append((pac + at["index"] + 4 * (a - at["first"]), where))
        for i, (same, _entry) in getattr(S, "OWN", {}).items():
            need(same not in [0x300 + k for k in at["shared"]], f"0x{same:X} muda de lugar")
            index.append((pac + at["index"] + 4 * (i - at["first"]), u32(files["pac"], at["bank"] + 4 * (same - 0x300))))
        index += [(pac + at["index"] + 4 * len(ids), 0x08000000)]
        index += [(bank + 4 * k, (rec0 - bank) & 0xFFFFFFFF) for k in at["shared"]]
        index += [(pac + at["sec7"] + 4 * ids[i], (data + pos - pac - at["sec7"]) & 0xFFFFFFFF) for i, pos in entry_at.items()]
        rows = [(a, v, u32(files["pac"], a - pac)) for a, v in index]
        for addr, label, old, kind in S.ENTRIES:
            now = u32(files["ovl"][side], addr - OVL_BASE)
            if kind == "ptr":
                new, old = labels[label], old + d
            elif kind == "set":
                new = labels.get(label, label)
            elif kind in ("hi", "lo"):
                new, old = half(now, labels[label], kind), half(now, old + d, kind)
            elif kind == "call":
                new = labels[label] >> 2 & 0x3FFFFFF | 0x0C000000
            else:
                new = labels[label] >> 2 & 0x3FFFFFF | 0x0C000000
                old = (old + d if old < 0x80100000 else old) >> 2 & 0x3FFFFFF | 0x0C000000
            need(now == old, f"palavra do overlay mudou em 0x{addr:08X}")
            rows.append((addr + d, new, old))
        sides.append({"base": base, "words": words, "labels": labels, "code": code, "end_code": end, "rec0": rec0, "data": data,
                      "blob": blob, "rows": rows, "end": data + len(blob), "recs": recs, "spheres": spheres, "bodies": bodies, "rooms": rooms, "log": log,
                      "fill": disc_fill(S, labels, base)})
    need(sides[0]["blob"] == sides[1]["blob"], "os dois lados tem dados diferentes")
    return at, sides


def slots(part):
    """[(indice no EX2, vaga no alpha)] de registros, esferas ou corpos; com dois doadores um indice pode aparecer duas vezes."""
    return list(part[0].items()) if isinstance(part[0], dict) else part[0]


def guest_count(S, files, part):
    """Quantas esferas (4) ou corpos (5) sao do segundo doador."""
    _id, anims, records = S.GUEST
    return len(donor_data(S, files, 0, files["guest_pac"], list(anims), S.RECORDS[-len(records):], 0, 0, 0, own=False)[part][0])


def sheet_rows(S, files, at):
    """[(posicao no PAC, bytes)] das copias da folha de efeitos."""
    return [(at["sheet"] + dst + dst_step * r, files["sheet"][name][src + src_step * r:][:size])
            for name, src, src_step, dst, dst_step, size, rows in S.SHEET for r in range(rows)]


def room_bytes(files, address, size):
    """O que o disco tem na area, do lado 1: overlay ou PAC."""
    data, base = (files["pac"], PAC_BASE) if address >= PAC_BASE else (files["ovl"][0], OVL_BASE)
    out = data[address - base:address - base + size]
    need(address % 4 == 0 and size % 4 == 0 and len(out) == size, "area morta fora do arquivo")
    return out


def expected_ram(S, files, side, built=None):
    """{endereco: bytes} que o plugin deve deixar na RAM de um lado (referencia dos testes)."""
    at, sides = built or build(S, files)
    s, pac = sides[side], PAC_BASE + SIDE_DELTA * side
    out = {s["base"]: struct.pack(f"<{len(s['words'])}I", *s["words"]),
           s["rec0"]: files["pac"][at["rec0"]:at["rec0"] + at["rec0_size"]], s["data"]: s["blob"],
           pac + at["sec6"] + H.REC_OFF + 32 * S.REC_FIRST: s["recs"][1],
           pac + at["sec6"] + H.ATK_OFF + 8 * S.SPHERE_FIRST: s["spheres"][1],
           pac + at["sec6"] + H.XBODY_OFF + 8 * getattr(S, "BODY_FIRST", 0): s["bodies"][1]}
    out.update({a: struct.pack("<I", v) for a, v, _old in s["rows"]})
    out.update({a + SIDE_DELTA * side: b for (a, *_), b in zip(getattr(S, "ROOMS", ()), s["rooms"])})
    out.update({pac + p: b for p, b in sheet_rows(S, files, at)})
    return out


def emit_header(S, files):
    at, sides = build(S, files)
    p, one, pac = S.PREFIX, sides[0], files["pac"]
    recs, spheres, bodies = one["recs"], one["spheres"], one["bodies"]
    changes = [(k, b, v) for k, (_r, c) in enumerate(S.RECORDS) for b, v in c.items()]
    out = [f"/* Gerado por tools/{Path(S.__file__).name}: nao edite. Posicoes, CRCs e palavras; nenhum dado dos discos. */", "#pragma once",
           "", '#include "ex2_patch.h"', "", *(f"#define {k} 0x{v:X}u" for k, v in getattr(S, "DEFINES", {}).items()),
           f"static const uint16_t {p}_anims[] = {{{', '.join(f'0x{i:X}' for i in S.ANIMS) or '0'}}};",
           "/* registro ou esfera do EX2, vaga no alpha */",
           f"static const uint8_t {p}_records[][2] = {{{', '.join(f'{{{a}, {b}}}' for a, b in slots(recs))}}};",
           f"static const uint8_t {p}_spheres[][2] = {{{', '.join(f'{{{a}, {b}}}' for a, b in slots(spheres)) or '{0, 0}'}}};",
           f"static const uint8_t {p}_bodies[][2] = {{{', '.join(f'{{{a}, {b}}}' for a, b in slots(bodies)) or '{0, 0}'}}};",
           "/* registro (posicao na lista), byte, valor */",
           f"static const uint8_t {p}_changes[][3] = {{{', '.join(f'{{{a}, {b}, 0x{c:X}}}' for a, b, c in changes) or '{0, 0, 0}'}}};",
           "/* arquivo do EX2, posicao, passo, posicao no PAC, passo, bytes por linha, linhas */",
           f"static const Ex2PatchCopy {p}_sheet[] = {{"]
    rooms = getattr(S, "ROOMS", ())
    out += [f'    {{"{n}", 0x{a:X}u, {b}u, 0x{at["sheet"] + c:X}u, {d}u, {e}u, {r}u}},' for n, a, b, c, d, e, r in S.SHEET] or ["    {0}"]
    out += ["};"]
    alias = list(getattr(S, "ALIASES", {}))
    out += [f"static const uint16_t {p}_aliases[] = {{{', '.join(f'0x{i:X}' for i in alias) or '0'}}};",
            "/* area morta do lado 1: endereco, bytes, CRC do que o disco tem nela (0: nao confere) */", f"static const uint32_t {p}_rooms[][3] = {{"]
    out += [f"    {{0x{a:08X}u, {n}u, 0x{crc(room_bytes(files, a, n)) if check else 0:08X}u}}," for a, n, check in rooms] or ["    {0, 0, 0}"]
    out += ["};"]
    own = S.EX2_ID is None
    if own:
        data = one["blob"] + recs[1]
        used = len(data[:len(one["blob"])].rstrip(b"\0")) + 3 & ~3
        words = struct.unpack(f"<{used // 4}I", data[:used])
        out += ["/* golpe sem nada do EX2: as entradas de colisao (o resto dos dados e zero) e os registros, ja com as mudancas */",
                f"static const uint32_t {p}_own[] = {{{', '.join(f'0x{w:08X}u' for w in words)}}};",
                f"static const uint32_t {p}_own_hits[] = {{{', '.join(f'0x{w:08X}u' for w in struct.unpack(f'<{len(recs[1]) // 4}I', recs[1]))}}};"]
    fill = one["fill"]
    need(sides[1]["fill"] == fill, "os dois lados leem tabelas diferentes")
    if fill:
        need(sum(f[2] for f in fill) <= 256, "tabelas do disco maiores que EX2_PATCH_FILL_MAX")
        out += ["/* tabelas do EX2 lidas do disco do jogador: arquivo, posicao nele, bytes, posicao em words (zeradas aqui) */",
                f"static const Ex2PatchFill {p}_fill[] = {{"]
        out += [f'    {{"{n}", 0x{a:X}u, {size}u, {word}u}},' for n, a, size, word in fill] + ["};"]
    for n, s in enumerate(sides, 1):
        w = list(s["words"])
        for _file, _src, size, word in fill:
            w[word:word + size // 4] = [0] * (size // 4)
        out += [f"static const uint32_t {p}_words_side{n}[] = {{"]
        out += ["    " + " ".join(f"0x{v:08X}u," for v in w[k:k + 8]) for k in range(0, len(w), 8)] + ["};"]
        out += [f"/* endereco, palavra nova, palavra original; as ultimas {len(S.ENTRIES)} sao do overlay */",
                f"static const uint32_t {p}_patches_side{n}[][3] = {{"]
        out += [f"    {{0x{a:08X}u, 0x{v:08X}u, 0x{old:08X}u}}," for a, v, old in s["rows"]] + ["};"]
    sheet = b"".join(b for _p, b in sheet_rows(S, files, at))
    out += [f"static const Ex2Patch {p}_patch = {{",
            f'    .count = EX2_PATCH_COUNTERS("{S.NAME}"), .fighter = 0x{S.FIGHTER_ID:02X}, .ex2_id = 0x{S.EX2_ID or 0:02X},',
            f"    .bank = 0x{at['bank']:X}u, .rec0 = 0x{at['rec0']:X}u, .rec0_bytes = {at['rec0_size']}u, "
            f".rec0_crc = 0x{crc(pac[at['rec0']:at['rec0'] + at['rec0_size']]):08X}u,",
            f"    .records_at = 0x{at['sec6'] + H.REC_OFF + 32 * S.REC_FIRST:X}u, .spheres_at = 0x{at['sec6'] + H.ATK_OFF + 8 * S.SPHERE_FIRST:X}u, "
            f".filler = {{{', '.join(f'0x{u32(pac, at["sec6"] + H.REC_OFF + 32 * S.REC_FIRST + 4 * k):X}u' for k in range(8))}}},",
            f"    .anims = {p}_anims, .nanims = {len(S.ANIMS)}u, .records = {p}_records, .nrecords = {len(recs[0])}u, "
            f".spheres = {p}_spheres, .nspheres = {len(spheres[0])}u, .bodies = {p}_bodies, .nbodies = {len(bodies[0])}u, "
            f".bodies_at = 0x{at['sec6'] + H.XBODY_OFF + 8 * getattr(S, 'BODY_FIRST', 0):X}u, .changes = {p}_changes, .nchanges = {len(changes)}u,",
            f"    .aliases = {p}_aliases, .naliases = {len(alias)}u, .rooms = {p}_rooms, .nrooms = {len(rooms)}u,",
            f"    .sheet = {p}_sheet, .nsheet = {len(S.SHEET)}u, .sheet_crc = 0x{crc(sheet):08X}u,",
            f"    .data_bytes = {len(one['blob'])}u, .data_crc = 0x{crc(one['blob'] + b''.join(one['rooms'])):08X}u, .hits_crc = 0x{crc(recs[1] + spheres[1] + bodies[1]):08X}u,",
            *([f"    .own = {p}_own, .own_bytes = {used}u, .own_hits = {p}_own_hits,"] if own else []),
            *([f"    .still = 0x{sum(1 << k for k, i in enumerate(S.ANIMS) if i in S.STILL):X}u,"] if getattr(S, "STILL", ()) else []),
            *([f"    .guest_id = 0x{S.GUEST[0]:02X}, .guest_anims = {len(S.GUEST[1])}u, .guest_records = {len(S.GUEST[2])}u, "
               f".guest_spheres = {guest_count(S, files, 4)}u, .guest_bodies = {guest_count(S, files, 5)}u,"] if getattr(S, "GUEST", None) else []),
            *([f"    .fill = {p}_fill, .nfill = {len(fill)}u, .fill_crc = 0x"
               f"{crc(b''.join(struct.pack(f'<{size // 4}I', *one['words'][word:word + size // 4]) for _n, _a, size, word in fill)):08X}u,"] if fill else []),
            f"    .nwords = {len(one['words'])}u, .npatches = {len(one['rows'])}u, .nentries = {len(S.ENTRIES)}u,", "    .side = {"]
    out += [f"        {{0x{s['base']:08X}u, 0x{s['rec0']:08X}u, 0x{s['data']:08X}u, {p}_words_side{n}, {p}_patches_side{n}}},"
            for n, s in enumerate(sides, 1)]
    entries = [one["labels"][k] for k in (*S.CODE_LABELS, *(u.name for u in S.UNITS), *(("reader",) if getattr(S, "USE_READER", True) else ()))]
    out += ["    },", "};", "#ifdef EX2_PATCH_BLOCKS   /* so para tools/xc_variant_images.py, do lado 1: codigo, copia do registro, fim dos dados */",
            f"static const uint32_t {p}_layout[5] = {{0x{one['base']:08X}u, 0x{one['code']:08X}u, 0x{one['end_code']:08X}u, "
            f"0x{one['rec0']:08X}u, 0x{one['end']:08X}u}};",
            f"static const uint32_t {p}_entries[{len(entries)}] = {{{', '.join(f'0x{e:08X}u' for e in entries)}}};", "#endif"]
    return "\n".join(out) + "\n"


def main(S, argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("header", "check"):
        print(S.__doc__)
        return 2
    files = load_files(S)
    _at, sides = build(S, files)
    one = sides[0]
    if any(one["rooms"]):
        print("areas mortas:", ", ".join(f"{len(b)} de {n}" for (_a, n, _c), b in zip(S.ROOMS, one["rooms"])))
    print(f"folga usada: {one['end'] - S.FREE} de {PAC_BASE - S.FREE} bytes (codigo {4 * len(one['words'])}, dados {len(one['blob'])})")
    text = emit_header(S, files)
    if argv[0] == "header":
        path = Path(argv[1]) if len(argv) > 1 else S.HEADER
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"gravado: {path}")
        return 0
    need(S.HEADER.read_text(encoding="utf-8") == text, "o cabecalho gravado esta velho: rode header")
    print(f"{Path(S.__file__).stem} check: OK")
    return 0

#!/usr/bin/env python3
"""Banco de animacoes de um lutador do EX2 no slot de um lutador do alpha (referencia do plugin Extra Characters).

O banco do Sagat no formato do alpha (79 a 88 bytes por pose) nao cabe na janela do lutador. Por isso:

- A secao 0 do PAC guarda so o indice, os registros e os quadros (cabecalho de 8 bytes e 8 bytes por quadro). O u32 de
  cada quadro e um token `POSE_TOKEN | indice` numa tabela de poses que fica no plugin. O jogo so testa o bit 27 desse
  u32 (terminadores 0x0800000x), e nenhum deslocamento real de banco chega ao bit 26.
- Os quatro pontos que leem bytes de pose (0x80115A5C, 0x80115BD8, 0x80116334 e 0x801168F4, todos com o lutador em s0)
  recebem um gancho: o plugin escreve a pose do token numa area pequena do proprio PAC (`stage`) e aponta o registrador
  para ela. A pose ja vai no formato que o leitor espera: o primeiro quadro de cada registro com posicao em s16, os
  demais com diferencas em s8 (o leitor decide pelo indice de quadro, +0x1DA == -1, que so vale -1 no quadro 0).
- Indice do banco 3: os ids do slot (0x300..) recebem a animacao do lutador do EX2 que faz a mesma acao (`mapping`), ou
  continuam com a animacao do slot (golpes especiais, ate a etapa dos golpes). As animacoes do EX2 sem id do slot vao
  para ids extras depois do ultimo do slot.
- Ids de outros bancos (comuns) que o slot usa e o lutador do EX2 nao: o gancho da troca de animacao (0x8011562C e
  0x80115870) desvia o id pedido para outro (`redirects`), sem mudar o id gravado em +0x1D6, que o codigo do slot
  compara. Os saltos (0x08000002) gravam o id que o codigo do slot espera; o gancho resolve de novo.
- Animacoes que o jogo reinicia no meio (SPLITS): o registro vira dois, o primeiro salta para um id extra novo.
- Conversao de pose: os dois jogos guardam os angulos com a mesma precisao (X e Y em passos de 2, Z em passos de 4, 4096
  por volta); o EX2 so comprime (mascara de ossos e diferencas). A pose do alpha e o estado absoluto, sem perda.
"""
import struct

import ex2_formats as X
import formats as F

POSE_TOKEN = 0x04000000
STAGE_BYTES = 0x60                              # maior pose: 12 (deslocamento e posicao em s16) + 76 (ossos) = 88
INDEX_END = 0x08000000

# Sagat (EX2 16) no slot do Ryu (alpha 0C): id pedido pelo codigo do Ryu -> animacao do Sagat no EX2.
# Mesmas chaves nas gravacoes do Ryu no alpha e do Sagat no EX2 (local/model_view*/clips).
MAPPINGS = {
    (0x16, 0x0C): {
        0x32D: 0x301, 0x32C: 0x300,                             # postura (laco) e volta a postura
        0x104: 0x302, 0x105: 0x303, 0x106: 0x304, 0x107: 0x305,  # andar para a frente e para tras (e corrida)
        0x200: 0x30B, 0x319: 0x30C, 0x31A: 0x30D,               # socos em pe (perto e longe usam a mesma)
        0x201: 0x30E, 0x31B: 0x30F, 0x31C: 0x310,               # chutes em pe
        0x207: 0x206, 0x31E: 0x311,                             # soco forte e chute forte agachados
        0x20B: 0x312, 0x315: 0x313, 0x316: 0x314, 0x20E: 0x315, 0x317: 0x316,  # golpes no ar (o HP e comum)
        0x31F: 0x323, 0x320: 0x324,                             # arremesso de soco: quem arremessa, quem cai
        0x322: 0x325, 0x323: 0x328,                             # arremesso de chute
        0x324: 0x306,                                           # vitoria
        0x327: 0x307, 0x328: 0x307,                             # vitoria: a do Sagat e laco; o 0x328 e apelido do 0x327
    },
    # Hayate (EX2 1E) no slot da Hokuto (alpha 01). A Hokuto pede ids proprios (0x300..) onde o Hayate usa animacoes
    # comuns: essas ganham um registro proprio, copiado do banco comum do EX2 (ver `common` em build_bank).
    (0x1E, 0x01): {
        0x335: 0x30A, 0x334: 0x309,                             # postura (laco) e volta a postura
        0x332: 0x104, 0x333: 0x105,                             # andar para a frente (o para tras ja e o comum)
        0x31B: 0x200, 0x31C: 0x300, 0x31D: 0x301,               # socos em pe
        0x31F: 0x201, 0x320: 0x202, 0x321: 0x203,               # chutes em pe
        0x323: 0x207, 0x324: 0x209, 0x325: 0x20A,               # soco forte, chutes medio e forte agachados
        0x326: 0x303, 0x20E: 0x304, 0x327: 0x305,               # chutes no ar
        0x32E: 0x322, 0x32F: 0x323,                             # arremesso: quem arremessa, quem cai
        0x336: 0x32A, 0x337: 0x32B, 0x338: 0x328,               # vitoria: as duas poses
        # normais comuns: a rotina dele pede os ids comuns, que passam a ter os colisores dele
        **{i: i for i in (0x200, 0x201, 0x202, 0x203, 0x204, 0x205, 0x207, 0x208, 0x209, 0x20A, 0x20B, 0x20C, 0x20D)},
    },
    # Blanka (EX2 10) no slot do C. Jack (alpha 08). Normais e movimentacao: o mesmo papel. Arremesso: o do soco do
    # C. Jack (0x33F/0x340 ele, 0x342/0x343 o adversario) recebe o do Blanka. Vitoria: a rotina do C. Jack (0x80047808)
    # sorteia 0x34E (salta para 0x34F) ou 0x350 e a do Blanka (0x800325D0) sorteia 0x367 ou 0x368. 0x351/0x352 nao sao
    # citados por codigo conhecido (no desenho sao uma pose e a espera dela) e 0x346 e o fim do arremesso de chute do
    # C. Jack (o do Blanka mais proximo e o fim da mordida, 0x364).
    (0x10, 0x08): {
        0x100: 0x301,                                           # postura
        0x104: 0x302, 0x105: 0x303, 0x106: 0x304, 0x107: 0x305,  # andar para a frente e para tras
        0x200: 0x309, 0x300: 0x30A, 0x301: 0x30B,               # socos em pe
        0x201: 0x30C, 0x302: 0x30D, 0x303: 0x30E,               # chutes em pe
        0x204: 0x30F, 0x205: 0x310, 0x207: 0x311,               # socos agachados
        0x208: 0x312, 0x209: 0x313, 0x305: 0x314,               # chutes agachados
        0x20B: 0x315, 0x306: 0x316, 0x20D: 0x317, 0x307: 0x318, 0x20E: 0x319, 0x308: 0x31A,  # no ar
        0x33F: 0x35D, 0x340: 0x35E, 0x342: 0x360, 0x343: 0x361,  # arremesso
        0x34E: 0x367, 0x34F: 0x367, 0x350: 0x368,               # vitoria (0x34F e apelido: a 0x367 nao salta)
        0x351: 0x367, 0x352: 0x367,                             # pose de costas e sua espera: a vitoria do braco erguido
        0x346: 0x364,                                           # fim do outro arremesso
        0x11F: 0x306, 0x120: 0x307, 0x121: 0x308,               # puxado quando os dois se afastam demais: corre de quatro
    },
    # Kairi (EX2 00) no slot do Kairi do alpha (00): o mesmo lutador. Cada id mostra a animacao do EX2 de mesmo numero (41 das
    # 51 sao identicas nos dois jogos); as que so o EX2 tem (0x333 em diante) vao para ids extras.
    (0x00, 0x00): {i: i for i in range(0x300, 0x333)},
}

# Animacoes do EX2 que o jogo reinicia no meio: (EX2, slot) -> {animacao canonica do EX2: quadro do recomeco}.
# No EX2 (OVL/PL16_1.OVL, rotina 0x80031830) a vitoria da luta 0x307 chama, ao terminar, 0x8013DEC8(f, 0x307, 0x73); o
# 3o argumento (a2 -> s5) e o indice do quadro: a rotina acumula os quadros 0..s5 e continua dali (o cabecalho do
# registro, u16 = ultimo indice de quadro, tem de ser >= s5). O laco visivel e so a parte final. O registro servido fica
# com os quadros [0:quadro] e salta para um id extra novo (depois de todos os extras), que leva [quadro:] e o terminador
# original; o primeiro quadro dele e absoluto (posicao em s16).
SPLITS = {
    (0x16, 0x0C): {0x307: 0x73},
}


# Ids novos que so repetem o registro de uma animacao ja servida e recebem a entrada de colisao de OUTRO id do EX2
# (o Tiger Blow do Sagat tem uma entrada por forca e uma para a cambalhota, todas da mesma animacao 0x31D):
# (EX2, slot) -> ids do EX2 em ordem. Cada um ganha um id extra novo, alocado DEPOIS de todos os extras e das
# divisoes (0x359, 0x35A, 0x35B para 0x31E, 0x31F, 0x339), de modo que nada ja distribuido se desloca; o registro
# de animacao e o do dono (como os apelidos) e a entrada da secao 7 e a do id do EX2 (ex2_hits.sagat_sources).
# Os da "regra 10" (EXTRA_ALIASES_LAST: marco 2 dos supers, Tiger Raid e Tiger Cyclone) vem DEPOIS dos da regra 8 na mesma lista
# (ids novos depois de 0x35B) e ex2_hits aloca os registros e as esferas deles depois do registro do Tiger Cannon (regra 10 de
# ex2_hits): 0x32E (segunda parte do Raid, apelido da 0x32D), 0x330 e 0x331 (rodadas 1 e 2 do Cyclone) e 0x33A (final do
# Cyclone), as tres ultimas apelidos da 0x31D (o Tiger Blow, servido 0x347). Cada uma tem a entrada de colisao propria do EX2.
EXTRA_ALIASES_LAST = {
    (0x16, 0x0C): (0x32E, 0x330, 0x331, 0x33A),
}
EXTRA_ALIASES = {
    (0x16, 0x0C): (0x31E, 0x31F, 0x339) + EXTRA_ALIASES_LAST[(0x16, 0x0C)],
    # Hayate: as forcas dos golpes repetem a animacao da fraca e so mudam a entrada de colisao.
    (0x1E, 0x01): (0x305, 0x30C, 0x30D, 0x30F, 0x310, 0x313, 0x314, 0x31A, 0x31B, 0x31D, 0x31E, 0x331, 0x332, 0x334,
                   0x338, 0x339, 0x33A, 0x33B, 0x33C, 0x33D, 0x33E, 0x33F, 0x340),
    # Blanka: os ids do EX2 que repetem a animacao de outro e tem entrada de colisao propria ou papel proprio. Cinco nao
    # tem entrada embora o dono tenha (0x342..0x344 da 0x30E, 0x34B da 0x348, 0x35B da 0x321): o id extra deles fica sem.
    (0x10, 0x08): (0x31F, 0x320, 0x322, 0x323, 0x333, 0x334, 0x335, 0x336, 0x337, 0x338, 0x33C, 0x33D, 0x33E, 0x33F,
                   0x340, 0x341, 0x342, 0x343, 0x344, 0x349, 0x34B, 0x34C, 0x34F, 0x354, 0x358, 0x35B, 0x36B, 0x36C),
    # Kairi: repetem a 0x331, a 0x322, a 0x336 e a 0x337, com entrada de colisao ou papel proprio.
    (0x00, 0x00): (0x334, 0x338, 0x33C, 0x33D),
}


LAST_EX2_IDS = {e for ids in EXTRA_ALIASES_LAST.values() for e in ids}      # ids do EX2 da regra 10


class AnimError(ValueError):
    pass


def encode_angles(rot):
    """Inverso de formats.decode_angles: 19 ossos de 4 bytes."""
    out = bytearray()
    for k in range(F.ANIM_BONES):
        x, y, z = rot[3 * k] >> 1, rot[3 * k + 1] >> 1, rot[3 * k + 2] >> 2
        out += bytes([(x >> 8) << 5 | (y >> 8) << 2 | z >> 8, x & 255, y & 255, z & 255])
    return bytes(out)


def encode_pose(frame, first, move):
    fmt = ">3h" if first else ">3b"
    out = bytearray()
    try:
        if move:
            out += struct.pack(fmt, *frame["root"])
        out += struct.pack(fmt, *frame["pos"])
    except struct.error as e:
        raise AnimError(f"posicao fora do formato: {e}") from None
    return bytes(out + encode_angles(frame["rot"]))


def slot_pose_bytes(pac, bank, anim_off, frame_index, move):
    """Bytes de uma pose do slot, como estao no PAC do alpha."""
    ptr = F.u32(pac, bank + anim_off + 8 + 8 * frame_index + 4)
    size = (12 if move else 6) + 76 if frame_index == 0 else (6 if move else 3) + 76
    return pac[bank + ptr:bank + ptr + size]


class Bank:
    def __init__(self):
        self.poses, self.pose_ix = [], {}

    def pose(self, data):
        ix = self.pose_ix.get(data)
        if ix is None:
            ix = self.pose_ix[data] = len(self.poses)
            self.poses.append(data)
            if ix >= 0x10000:
                raise AnimError("poses demais")
        return POSE_TOKEN | ix

    def record(self, frames_hdr, word2, flags, frames, end, target):
        """frames: [(duracao, maos, bytes da pose)]."""
        out = bytearray(struct.pack("<HHI", frames_hdr, word2, flags))
        for dur, hands, data in frames:
            out += struct.pack("<HBBI", dur, hands, 0, self.pose(data))
        out += struct.pack("<HBBI", 0, 0, 0, {"stop": 0x08000000, "loop": 0x08000001, "jump": 0x08000002}[end])
        if end == "jump":
            out += struct.pack("<II", 0, target)
        return bytes(out)


def _raw_flags(d, rec):
    hdr, word2, flags = struct.unpack_from("<HHI", d, rec)
    return hdr, word2, flags


def _ex2_frames(d, bank, off):
    """Quadros do EX2: (duracao crua, maos) na ordem; a pose vem do decodificador."""
    rec = bank + off
    out, p = [], rec + 8
    while True:
        dur, hands, _m2, _m3, ptr = struct.unpack_from("<BBBBI", d, p)
        if ptr & 0x08000000:
            return out
        out.append((dur, hands))
        p += 8


def build_bank(slot_pac, ex2_pac, mapping, splits=None, extras=None, common=None, last=None):
    """(secao 0, poses, redirects, info). redirects: {id pedido: id servido} para ids fora do banco 3.
    splits: {animacao canonica do EX2: quadro do recomeco} (ver SPLITS).
    extras: ids do EX2 que ganham um id novo repetindo o registro de animacao do dono (ver EXTRA_ALIASES).
    last: quais dos `extras` sao da regra 10 (padrao: os do Sagat, LAST_EX2_IDS).
    common: PL2/BAS.PAC do EX2 (bancos 0 a 2). Com ele, um id do slot >= 0x300 mapeado para uma animacao comum ganha um
    registro proprio com os quadros dela (saltos para o id que o slot pede), em vez de um desvio: a consulta do numero de
    quadros, a entrada de colisao e os saltos ficam todos no id que o codigo do slot compara."""
    splits = splits or {}
    last = LAST_EX2_IDS if last is None else last
    extras = tuple(extras or ())
    slot_bank = F.sections(slot_pac)[0]
    slot_anims = F.decode_anims(slot_pac)
    ex2_sec = X.split_sections(ex2_pac)[3]
    if ex2_sec is None:
        raise AnimError("PAC do EX2 sem secao 3")
    ex2_bank = ex2_sec[0]
    ex2_anims = {a["id"]: a for a in X.decode_anims(ex2_pac)}

    common_anims = {a["id"]: a for a in X.decode_common(common)} if common else {}
    copied = {}                                    # animacao comum (canonica) do EX2 -> id do slot que leva o registro

    def canon(i):
        bank = common_anims if i < 0x300 else ex2_anims
        while bank[i]["same"] is not None:
            i = bank[i]["same"]
        return i

    slot_ids = [a["id"] for a in slot_anims]
    first_extra = slot_ids[-1] + 1
    # id do banco 3 servido para cada animacao do EX2 (canonica)
    served, alias_of = {}, {}                      # alias_of: id do slot que e apelido -> id servido (dono do registro)
    for want, src in mapping.items():
        if common and src < 0x300 and want >= 0x300:
            c = canon(src)
            if c in copied:
                alias_of[want] = copied[c]
            else:
                copied[c] = want
        if src >= 0x300 and want >= 0x300:
            c = canon(src)
            if c not in served:
                served[c] = want
            else:
                alias_of[want] = served[c]
    aliased = {canon(mapping[w]) for w in alias_of if mapping[w] >= 0x300}
    extra = first_extra
    reserved = {}                                  # id extra mantido para uma animacao com apelido: so repete o registro dono
    for i in sorted(ex2_anims):
        c = canon(i)
        if c not in served:
            served[c] = extra
            extra += 1
        elif c in aliased and c not in reserved:
            reserved[c] = extra                    # preserva os ids extras que as demais animacoes ja tinham
            extra += 1
    split_id = {}                                  # animacao dividida -> id novo da parte final, depois de todos os extras
    for c in sorted(splits):
        if c not in served or c not in ex2_anims or ex2_anims[c]["same"] is not None:
            raise AnimError(f"divisao de 0x{c:X}: animacao canonica do EX2 nao servida")
        split_id[c] = extra
        extra += 1
    extra_id = {}                                  # id novo -> id do EX2 que da a entrada de colisao; depois das divisoes
    for e in extras:
        if e not in ex2_anims or canon(e) not in served:
            raise AnimError(f"id extra 0x{e:X}: animacao do EX2 nao servida")
        extra_id[extra] = e
        extra += 1
    if extra > 0x3FF:
        raise AnimError("ids extras demais")
    # id que os saltos gravam: o que o codigo do slot pede, quando ha
    asked = {}
    for want, src in mapping.items():
        if src >= 0x300:
            asked.setdefault(canon(src), want)

    def jump_id(t):
        if t < 0x300:                              # animacao comum: o mesmo id nos dois jogos, salvo se o slot tem a copia
            return copied.get(canon(t), t) if common else t
        return asked.get(canon(t), served[canon(t)])

    redirects = {}
    for want, src in mapping.items():
        if want < 0x300:
            redirects[want] = served[canon(src)] if src >= 0x300 else src
        elif src < 0x300 and not common:
            redirects[want] = src

    bank = Bank()
    records = {}                                   # id do banco 3 -> bytes do registro
    for c in sorted(set(served)):
        a = ex2_anims[c]
        off = F.u32(ex2_pac, ex2_bank + 4 * (c - 0x300))
        off = off if off < 0x80000000 else off - 0x100000000
        hdr, word2, flags = _raw_flags(ex2_pac, ex2_bank + off)
        raw = _ex2_frames(ex2_pac, ex2_bank, off)
        if len(raw) != len(a["frames"]):
            raise AnimError(f"0x{c:X}: quadros diferentes do decodificador")
        frames = [(dur, hands, encode_pose(f, k == 0, a["move"]))
                  for k, ((dur, hands), f) in enumerate(zip(raw, a["frames"]))]
        target = 0
        if a["end"] == "jump":
            target = jump_id(a["target"])
        if c in splits:
            k = splits[c]
            if hdr != len(frames) - 1 or not 0 < k < len(frames):
                raise AnimError(f"divisao de 0x{c:X}: quadro 0x{k:X} fora de 1..0x{len(frames) - 1:X}")
            tail = list(frames[k:])
            base = [sum(a["frames"][j][key][n] for j in range(k + 1)) for key in ("root", "pos") for n in range(3)]
            moved = dict(a["frames"][k], root=base[:3], pos=base[3:])      # estado absoluto do quadro k
            tail[0] = (tail[0][0], tail[0][1], encode_pose(moved, True, a["move"]))
            records[served[c]] = bank.record(k - 1, word2, flags, frames[:k], "jump", split_id[c])
            records[split_id[c]] = bank.record(len(tail) - 1, word2, flags, tail, a["end"], target)
        else:
            records[served[c]] = bank.record(hdr, word2, flags, frames, a["end"], target)
    for c, want in sorted(copied.items()):         # animacoes comuns com registro proprio
        a = common_anims[c]
        cbank = F.u32(common, 4 * (c >> 8))
        off = F.u32(common, cbank + 4 * (c & 0xFF))
        hdr, word2, flags = _raw_flags(common, cbank + off)
        raw = _ex2_frames(common, cbank, off)
        if len(raw) != len(a["frames"]):
            raise AnimError(f"0x{c:X}: quadros diferentes do decodificador")
        frames = [(dur, hands, encode_pose(f, k == 0, a["move"]))
                  for k, ((dur, hands), f) in enumerate(zip(raw, a["frames"]))]
        target = 0
        if a["end"] == "jump":
            target = jump_id(a["target"])
        records[want] = bank.record(hdr, word2, flags, frames, a["end"], target)
    for a in slot_anims:
        i = a["id"]
        if i in records or i in alias_of or a["same"] is not None:
            continue
        off = F.u32(slot_pac, slot_bank + 4 * (i - 0x300))
        hdr, word2, flags = _raw_flags(slot_pac, slot_bank + off)
        p, raw = slot_bank + off + 8, []
        while F.u32(slot_pac, p + 4) not in F.TERMS:
            raw.append(struct.unpack_from("<HB", slot_pac, p))
            p += 8
        frames = [(dur, hands, slot_pose_bytes(slot_pac, slot_bank, off, k, a["move"]))
                  for k, (dur, hands) in enumerate(raw)]
        records[i] = bank.record(hdr, word2, flags, frames, a["end"], a["target"] or 0)

    ids = list(range(0x300, extra))
    index_bytes = 4 * (len(ids) + 1)
    body, where = bytearray(), {}
    for i in ids:
        if i in records:
            where[i] = index_bytes + len(body)
            body += records[i]
    forward = dict(alias_of)                        # id sem registro proprio -> id cujo registro ele repete
    forward.update({r: served[c] for c, r in reserved.items()})
    forward.update({i: served[canon(e)] for i, e in extra_id.items()})

    def entry(i):
        if i in where:
            return where[i]
        if i in forward:
            return entry(forward[i])
        a = next(x for x in slot_anims if x["id"] == i)    # repetida no slot: mesma entrada FINAL da original
        return entry(a["same"])

    table = [entry(i) for i in ids]
    stage = index_bytes + len(body)
    sec0 = struct.pack(f"<{len(ids)}I", *table) + struct.pack("<I", INDEX_END) + bytes(body) + bytes(STAGE_BYTES)
    info = {"ids": len(ids), "primeiro_extra": first_extra, "poses": len(bank.poses),
            "bytes_poses": sum(map(len, bank.poses)), "secao0": len(sec0), "stage": stage,
            "servido": {f"0x{c:X}": f"0x{s:X}" for c, s in sorted(served.items())},
            "copiadas": {f"0x{c:X}": f"0x{s:X}" for c, s in sorted(copied.items())},
            "apelidos": {f"0x{w:X}": f"0x{s:X}" for w, s in sorted(alias_of.items())},
            "divididos": {f"0x{c:X}": f"0x{s:X}" for c, s in sorted(split_id.items())},
            "extras": {f"0x{i:X}": f"0x{e:X}" for i, e in sorted(extra_id.items())},
            "extras_ultimos": {f"0x{i:X}": f"0x{e:X}" for i, e in sorted(extra_id.items()) if e in last}}
    return sec0, bank.poses, redirects, info


def decode_tokens(sec0, poses):
    """Volta a secao 0 com tokens para animacoes completas (para conferir)."""
    out, i = [], 0
    while True:
        off = F.u32(sec0, 4 * i)
        if off == INDEX_END:
            return out
        hdr, _w, flags = struct.unpack_from("<HHI", sec0, off)
        frames, p = [], off + 8
        while True:
            dur, hands, _x, ptr = struct.unpack_from("<HBBI", sec0, p)
            if ptr & 0x08000000:
                break
            if ptr & 0xFC000000 != POSE_TOKEN:
                raise AnimError(f"quadro sem token em 0x{0x300 + i:X}")
            frames.append((dur, hands, poses[ptr & 0xFFFF]))
            p += 8
        out.append({"id": 0x300 + i, "flags": flags, "hdr": hdr, "frames": frames, "end": ptr,
                    "target": F.u32(sec0, p + 12) if ptr == 0x08000002 else None})
        i += 1

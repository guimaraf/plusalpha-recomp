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
    },
}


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


def build_bank(slot_pac, ex2_pac, mapping):
    """(secao 0, poses, redirects, info). redirects: {id pedido: id servido} para ids fora do banco 3."""
    slot_bank = F.sections(slot_pac)[0]
    slot_anims = F.decode_anims(slot_pac)
    ex2_sec = X.split_sections(ex2_pac)[3]
    if ex2_sec is None:
        raise AnimError("PAC do EX2 sem secao 3")
    ex2_bank = ex2_sec[0]
    ex2_anims = {a["id"]: a for a in X.decode_anims(ex2_pac)}

    def canon(i):
        while ex2_anims[i]["same"] is not None:
            i = ex2_anims[i]["same"]
        return i

    slot_ids = [a["id"] for a in slot_anims]
    first_extra = slot_ids[-1] + 1
    # id do banco 3 servido para cada animacao do EX2 (canonica)
    served = {}
    for want, src in mapping.items():
        if src >= 0x300 and want >= 0x300:
            served.setdefault(canon(src), want)
    extra = first_extra
    for i in sorted(ex2_anims):
        c = canon(i)
        if c not in served:
            served[c] = extra
            extra += 1
    if extra > 0x3FF:
        raise AnimError("ids extras demais")
    # id que os saltos gravam: o que o codigo do slot pede, quando ha
    asked = {}
    for want, src in mapping.items():
        if src >= 0x300:
            asked.setdefault(canon(src), want)
    redirects = {}
    for want, src in mapping.items():
        if want < 0x300:
            redirects[want] = served[canon(src)] if src >= 0x300 else src
        elif src < 0x300:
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
            t = canon(a["target"])
            target = asked.get(t, served[t])
        records[served[c]] = bank.record(hdr, word2, flags, frames, a["end"], target)
    for a in slot_anims:
        i = a["id"]
        if i in records or a["same"] is not None:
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
    table = []
    for i in ids:
        if i in where:
            table.append(where[i])
            continue
        a = next(x for x in slot_anims if x["id"] == i)    # repetida no slot: mesma entrada da original
        table.append(where[a["same"]])
    stage = index_bytes + len(body)
    sec0 = struct.pack(f"<{len(ids)}I", *table) + struct.pack("<I", INDEX_END) + bytes(body) + bytes(STAGE_BYTES)
    info = {"ids": len(ids), "primeiro_extra": first_extra, "poses": len(bank.poses),
            "bytes_poses": sum(map(len, bank.poses)), "secao0": len(sec0), "stage": stage,
            "servido": {f"0x{c:X}": f"0x{s:X}" for c, s in sorted(served.items())}}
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

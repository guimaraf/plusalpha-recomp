#!/usr/bin/env python3
"""Colisores, registros de golpe e esferas de um lutador do EX2 no slot de um lutador do alpha (referencia do plugin
Extra Characters, fase 1 da etapa 5: golpes normais e arremessos; os especiais continuam os do slot).

Formato (igual nos dois jogos, confirmado no codigo):
- Secao 6 do alpha = secao 0 do EX2, 0x30A0 bytes: +0 20 esferas do corpo padrao (8 bytes), +0xA0 256 registros de
  golpe de 32 bytes, +0x20A0 256 esferas de ataque (8 bytes: u8 osso, u8 raio, s16 x, y, z), +0x28A0 256 esferas de
  corpo extras (8 bytes).
- Secao 7 do alpha = secao 1 do EX2: 1024 u32 (deslocamento da entrada a partir da secao, 0 = sem entrada) indexados
  pelo id completo da animacao. Entrada = 13 bytes de cabecalho e tres listas de triplas {inicio, duracao, mascara},
  cada uma terminada por 0xFF. Cabecalho[0..2] = registros de golpe, [3..8] = esferas de ataque, [9..12] = esferas de
  corpo extras (0xFF = nenhum). Lista A: bits 0..5 da mascara escolhem cabecalho[3 + i], bits 6..7 o registro
  cabecalho[mascara >> 6]. Lista B: bits 0..3 escolhem cabecalho[9 + i]. Lista C: grupos do corpo (copiada como esta).
- O jogo procura a entrada pelo id gravado em +0x1D6, que e o que o codigo do slot pede (o gancho de animacao troca a
  animacao sem trocar esse id).

Regras da conversao:
1. Secao 6 mesclada, preservando o slot: base = a do slot; so os 0xA0 bytes iniciais (esferas do corpo) vem do EX2.
   Os indices do slot nao mudam (a bola do Hadou-Ken usa os registros 0x1A..0x1C por indice fixo no EXE).
2. Livres: registro livre = igual ao registro de preenchimento (o que mais se repete na tabela do slot) e que nenhuma
   entrada do slot referencia; esfera livre = 8 bytes zero e nao referenciada.
3. Cada indice do EX2 referenciado pelas entradas novas (regra 5) recebe um slot livre, em ordem crescente de indice
   do EX2, por tipo, no primeiro livre crescente. Sem deduplicar. Faltou slot: erro.
4. Registro copiado: b0 (reacao) em {0x1C, 0x1D} ou > 0x52 vira 0x08 (a do Hadou-Ken; o alpha so tem ate 0x52). b1
   (nivel de dano) 0x00..0x1F fica; b1 >= 0x20 (linhas que so o EX2 tem) vira a linha 0x00..0x17 do alpha com menor
   soma de |dano EX2 - dano alpha| nos 32 ranks (empate: menor indice): B1_MAP, calculado das duas tabelas de dano
   (linhas de 34 bytes: u16 atordoamento + 32 u8) e conferido nos testes.
5. Secao 7 nova, id por id: id cuja animacao exibida e do EX2 (mapeamento com origem >= 0x300, dono do registro ou
   apelido de outro id; ou, nos ids de bancos comuns, quando o desvio leva a uma animacao do EX2; ou id de banco comum
   mapeado para uma animacao comum que o EX2 tem na secao 7, ex.: 0x207 -> 0x206) -> entrada do EX2
   da origem, com o cabecalho reescrito; sem entrada la, o id fica sem entrada. Ids extras do banco 3 -> entrada do EX2
   do id canonico, se existir. O resto -> entrada do slot. Entradas de bytes iguais compartilham o deslocamento;
   tabela de 0x1000 bytes e depois as entradas, em ordem crescente de id, sem alinhamento (como a do slot).
6. A secao 8 continua a do slot. O conversor e generico: o que e do Sagat esta so em ex2_anims.MAPPINGS.
7. Registros dos arremessos (THROW_RECORDS: 0, 1, 2 e 0x11, citados por indice pelo codigo de
   sagat_throw_recipe.py e por nenhuma entrada da secao 7): recebem os proximos slots livres, em ordem crescente,
   depois dos alocados na regra 3 (os indices anteriores nao mudam). Mesma traducao da regra 4, com antes a reacao
   0x56 (so o arremesso de soco do EX2 a usa) trocada pela 0x45 do alpha, cuja partida e vazia (THROW_REACTIONS).
   O resultado vai em info["registros_arremesso"] ({indice do EX2: slot}).
8. Entradas dos ids extras de ex2_anims.EXTRA_ALIASES (o Tiger Blow por forca e a cambalhota: EX2 0x31E, 0x31F e
   0x339; nao os de EXTRA_ALIASES_LAST, regra 10): seus registros e esferas novos recebem os proximos slots livres, em
   ordem crescente, DEPOIS de tudo o que as regras 3, 6 e as entradas de animacoes comuns ja receberam (nenhum indice
   distribuido muda).
9. Registros do Tiger Cannon (CANNON_RECORDS: so o 9, porque o Ground Tiger Cannon foi retirado do Sagat). Sao
   citados por indice pela linha da bola de sagat_super_recipe.py; o objeto 0x21 do EX2 os usa e nenhuma entrada da
   secao 7 os referencia. Recebem os proximos
   slots livres, em ordem crescente, DEPOIS de tudo o que as regras 3, 6, 7, 8 e as animacoes comuns ja alocaram (nenhum
   indice distribuido muda). Mesma traducao da regra 4. O resultado vai em info["registros_cannon"] ({indice do EX2: slot}).
10. Entradas dos ids extras de ex2_anims.EXTRA_ALIASES_LAST (marco 2 dos supers: o fim do Tiger Raid, EX2 0x32E, e as
   rodadas e o final do Tiger Cyclone, EX2 0x330, 0x331 e 0x33A): seus registros e esferas novos recebem os proximos slots
   livres, em ordem crescente, DEPOIS de tudo o que as regras 3, 6, 7, 8, 9 e as animacoes comuns ja alocaram (inclusive o
   registro do Tiger Cannon: nenhum indice distribuido muda). Mesma traducao da regra 4; o que uma entrada dessas cita e
   que ja tem slot (de outra entrada) mantem o slot. Sem resultado proprio: os indices vao nas entradas da secao 7.
11. Velocidade de lancamento (marco 2, 1a rodada do Tiger Cyclone): registro do EX2 com rec[3] >> 4 == 1 (nibble alto
   "hi") e o bit 0x800 do halfword em rec+0xC DESLIGADO vira rec[3] = 0xA0 | (rec[3] & 0xF) e liga o bit 0x800 (ex.:
   rec[3] 0x19 -> 0xA9, flags 0x6015 -> 0x6815). A rotina de velocidade do EX2 (0x801AF634) usa hi como indice de uma
   tabela em que o 1 vale 42; a do alpha (0x8015FD78, tabela 0x801B5298) e linear e o 1 daria 27 (o adversario sobe
   pouco, cai deitado e a rodada seguinte erra). Com o bit 0x800 ligado o alpha nao soma o deslocamento por defensor
   (0x801B5150), e o indice 10 vale 48, o mais proximo do 42 que a tabela oferece. No Sagat so os registros 0x46 e 0x47
   (0x6015 e 0x6005) casam; a regra roda em toda traducao de registro (regras 4, 7, 8, 9, 10).
12. Tiger Storm, 2o chute (STORM_K2_RECORDS: EX2 0x4C e, na variante 0x333, 0x4F; reacao 0x58 do EX2, que o alpha nao tem):
   depois das regras 4 e 11, reacao 0x0E, b3 = 0x40 | (b3 & 0xF), b5 = 8 (vertical pura) e o bit 0x800 de rec+0xC ligado (sem
   subtrair a classe do defensor). O nibble alto 4 e o indice da tabela de ar do alpha (0x801B5298) cujo valor, 0x1F0000 = 31,0
   px/quadro, e o vy que a reacao 0x58 do EX2 grava (0x1F0000). Nao reproduz o teleporte para y = -544 nem o giro (anim. 0x337)
   da reacao 0x58. Os chutes 1 (0x4B/0x4E, reacao 0x0A, b3 0x96, b5 6; o b3 muda depois na regra 14) e 3 (0x4D/0x50, reacao 0x0E, b3 0xF6, b5 8) saem so
   com as regras 4 e 11 (as tabelas de chao sao identicas e a de ar tem o mesmo valor por indice; 0x96 e 0xF6 nao casam com a
   regra 11). Espelhada em ex2_fighter.c.
15. Tiger Storm, voo da bola (FLIGHT_SLOTS/FLIGHT_RECORDS): os slots 29..34 recebem o 0x0C do EX2 (cinco vezes) e o 0x0D, com o b1 do slot.
13. Tiger Storm, bola na mao (HOLD_RECORDS: o 0x0B do EX2, o registro que o objeto final do EX2 usa enquanto segura o adversario:
   reacao 0x0E, flags 0x3815). Citado por indice pelo codigo do Storm (sagat_super_recipe.py, HOLD_REC) e por nenhuma entrada da
   secao 7. Recebe DOIS slots livres consecutivos (o primeiro par livre em ordem crescente, depois de tudo o que as regras 3, 6, 7, 8,
   9 e 10 ja alocaram: nenhum indice distribuido muda), com o mesmo registro traduzido nos dois: o objeto tipo 6 do alpha soma 1 a
   +0x72 ao fim de cada pausa de acerto e o codigo do Storm regrava o indice a cada quadro, mas o segundo slot cobre um acerto no mesmo
   quadro da soma. Mesma traducao da regra 4 (e da 11), sem ajuste de forca: o motor de reacao do alpha e o do EX2 (0x8015F970 =
   0x801AF1AC, tabelas de velocidade com os mesmos valores), entao o mesmo registro deve segurar o adversario do mesmo jeito. O
   resultado vai em info["registros_segurar"] ({indice do EX2: primeiro slot do par}). Espelhada em ex2_fighter.c.
14. Tiger Storm, 1o chute (STORM_K1_RECORDS: EX2 0x4B e, na variante 0x333, 0x4E; reacao 0x0A, b3 0x96): so a DISTANCIA horizontal. Com o
   defensor em pe a reacao 0x0A empurra pelo chao com a velocidade tab[b3 & 0xF] (tabela 0x801B5258 do alpha: 16, 18, 20, ... px/quadro)
   e atrito de 2,25 px/quadro: o nibble 6 do EX2 (29 px/quadro) leva o adversario ~200 unidades para longe (teste ao vivo de 2026-12-17:
   de x = 2437 a 2638), e os chutes 2 e 3 (verticais) o deixam ~200 a frente da mao do Sagat, que a bola nao alcanca. Aqui o nibble baixo
   de b3 vira 0 (indice 0: 16 px/quadro, ~65 unidades: 16 + 13,75 + 11,5 + ... ate zerar); o nibble alto (9, lancamento no ar), a reacao,
   b5 e os flags ficam como o EX2. Depois das regras 4 e 11; espelhada em ex2_fighter.c.
"""
import struct

import ex2_formats as X
import formats as F

SEC6_SIZE = 0x30A0
BODY_OFF, REC_OFF, ATK_OFF, XBODY_OFF = 0, 0xA0, 0x20A0, 0x28A0
N_SLOTS = 256
REC_SIZE, SPHERE_SIZE = 32, 8
TABLE_BYTES = 0x1000
NONE = 0xFF

HOOK_REACTION = 0x08                              # reacao do Hadou-Ken
MAX_REACTION = 0x52                               # a maior que o alpha tem
NEW_REACTIONS = (0x1C, 0x1D)                      # do EX2, fora do alpha (alem das > 0x52)

# Registros que o codigo dos arremessos do Sagat (sagat_throw_recipe.py) cita por indice (+0x72 do arremessador):
# 0 = arremesso de soco, 1 = primeira joelhada, 2 = joelhadas, 0x11 = ultima joelhada. Mesmo sem estar em nenhuma
# entrada da secao 7, ganham slots livres (depois dos alocados para as entradas, em ordem crescente).
THROW_RECORDS = (0, 1, 2, 0x11)
# Registro que a bola do Tiger Cannon (9, alto) cita por indice (+0x72 da bola, byte 6
# da linha de parametros): o objeto 0x21 do EX2 os usa; ganham slots livres depois de tudo (regra 9).
CANNON_RECORDS = (9,)
# Reacao do EX2 que so o arremesso de soco usa (0x56: cai e desliza, a partida dela ajusta a velocidade) -> reacao
# do alpha cuja partida e vazia (0x45, a do arremesso do Ryu); a velocidade passa a ser ajustada pelo codigo do soco.
THROW_REACTIONS = {0x56: 0x45}
# Tiger Storm (EX2 estado 9, animacoes 0x332 e 0x333): os tres chutes sao os registros 0x4B/0x4C/0x4D (K1/K2/K3) e, na variante
# 0x333 (adversario ja em combo), 0x4E/0x4F/0x50 (so mudam o dano, b1). Reacoes e b3 do EX2: K1 0x0A/0x96, K2 0x58/0xF6, K3
# 0x0E/0xF6; b5 (angulo de subida = b5 << 7) 6, 7 e 8. As tabelas de chao (b3 & 0xF, 0x801D8140 do EX2 = 0x801B5258 do alpha) sao
# identicas nos dois jogos, e a de ar tem o mesmo valor por indice (hi - classe do defensor; 0xF = 68/64/60/56): K1 e K3 saem
# como o EX2 (regras 4 e 11, sem tratamento proprio). So o K2 muda: a reacao 0x58 do EX2 (que grava vy = 0x1F0000 = 31 px/quadro
# para cima e teleporta o defensor para y = -544, e roda a animacao 0x337) nao existe no alpha. No lugar: reacao 0x0E (a do K3),
# b5 = 8 (vertical pura) e b3 = 0x40 | (b3 & 0xF) com o bit 0x800 de rec+0xC LIGADO (nao subtrai a classe do defensor, como a regra
# 11): indice 4 da tabela de ar 0x801B5298 = 0x1F0000 = 31,0 px/quadro, o mesmo vy da reacao 0x58. O teleporte e o giro por
# roteiro ficam de fora (nao implementados).
# Tiger Storm, bola na mao (regra 13): o registro 0x0B do EX2 (o objeto final o usa enquanto segura; o 0x0C e o 0x0D sao o voo e o fim).
HOLD_RECORDS = (0x0B,)
# Tiger Storm, voo da bola (regra 15): o projetil tipo 6 usa seis registros seguidos do slot, um por acerto (29..34, os do Shinku-Hado do
# Ryu; so as animacoes 0x307 e 0x313 dele, que o Sagat nao usa, tambem os citam). Recebem os do EX2: o 0x0C nos cinco primeiros (reacao 0x0E: leva o adversario junto, e o bit 0x1000
# das flags o acerta em qualquer altura do lancamento) e o 0x0D no ultimo (reacao 0x15: arremessa longe). O dano (b1) continua o do slot.
FLIGHT_SLOTS = (29, 30, 31, 32, 33, 34)
FLIGHT_RECORDS = (0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0D)
STORM_RECORDS = (0x4B, 0x4C, 0x4D, 0x4E, 0x4F, 0x50)
STORM_K2_RECORDS = (0x4C, 0x4F)
STORM_K2_REACTION, STORM_K2_HI, STORM_K2_B5 = 0x0E, 0x4, 0x08
# Tiger Storm, 1o chute (regra 14): o nibble baixo de b3 (indice da tabela de empurrao de chao 0x801B5258 do alpha) vira 0 = 16 px/quadro
STORM_K1_RECORDS = (0x4B, 0x4E)
STORM_K1_LO = 0x0



class Rules:
    """O que e proprio de um par (lutador do EX2, slot): os registros que o codigo dos golpes cita por indice e os ajustes.

    throw: regra 7 (com `throw_reactions`); cannon: regra 9; hold: regras 13 e 15; k2 e k1: regras 12 e 14.
    own: o lutador troca todos os golpes do slot; as secoes 6 e 7 sao as dele (build_own_hits), sem alocar vagas."""

    def __init__(self, throw=(), throw_reactions=None, cannon=(), hold=(), k2=(), k1=(), own=False, levels=None):
        self.own, self.levels = own, levels or {}
        self.throw, self.throw_reactions, self.cannon = throw, throw_reactions or {}, cannon
        self.hold, self.k2, self.k1 = hold, k2, k1


HAYATE_RECORDS = (0, 1, 2, 3)                     # registros que o codigo dos arremessos do Hayate cita por indice
BLANKA_RECORDS = tuple(range(0x14))              # idem, Blanka: os que a secao 7 dele nao cita
KAIRI_RECORDS = tuple(range(0x14))               # idem, Kairi: arremessos, magias e o nivel 3
KAIRI_LEVELS = {6: 1, 7: 0}                       # aura do nivel 3 (32 acertos): 114 de 200 em vez de 171; o teto e 65%


def rules_for(ex2_id, slot_id):
    if (ex2_id, slot_id) == (0x16, 0x0C):
        return Rules(THROW_RECORDS, THROW_REACTIONS, CANNON_RECORDS, HOLD_RECORDS, STORM_K2_RECORDS, STORM_K1_RECORDS)
    if (ex2_id, slot_id) == (0x1E, 0x01):
        return Rules(HAYATE_RECORDS, own=True)
    if (ex2_id, slot_id) == (0x10, 0x08):
        return Rules(BLANKA_RECORDS, own=True)
    if (ex2_id, slot_id) == (0x00, 0x00):
        return Rules(KAIRI_RECORDS, own=True, levels=KAIRI_LEVELS)
    raise HitError(f"sem regras de golpe para 0x{ex2_id:02X} no slot 0x{slot_id:02X}")


# EX2 b1 0x20..0x3F -> linha da tabela de dano do alpha (menor soma de |diferenca| nos 32 ranks)
DMG_ROW = 34
DMG_ALPHA = (0x801B53D0, 0x80101000, 0x18)        # endereco, carga do EXE, linhas
DMG_EX2 = (0x801D83E8, 0x80130000)
EXE_HEADER = 0x800
B1_MAP = {
    0x20: 0x00, 0x21: 0x01, 0x22: 0x01, 0x23: 0x01, 0x24: 0x02, 0x25: 0x02, 0x26: 0x03, 0x27: 0x03,
    0x28: 0x03, 0x29: 0x03, 0x2A: 0x04, 0x2B: 0x04, 0x2C: 0x04, 0x2D: 0x04, 0x2E: 0x05, 0x2F: 0x05,
    0x30: 0x06, 0x31: 0x06, 0x32: 0x00, 0x33: 0x09, 0x34: 0x0A, 0x35: 0x0C, 0x36: 0x0D, 0x37: 0x0E,
    0x38: 0x11, 0x39: 0x12, 0x3A: 0x14, 0x3B: 0x15, 0x3C: 0x16, 0x3D: 0x17, 0x3E: 0x17, 0x3F: 0x17,
}
B1_TOP = 0x44                                     # 0x40 a 0x44 (build_own_hits: so o nivel 3 do Kairi): a linha mais forte do alpha


class HitError(ValueError):
    pass


def compute_b1_map(exe_a, exe_e):
    """Recalcula B1_MAP a partir dos dois EXEs (para conferir a constante)."""
    def rows(exe, load, base, count):
        o = base - load + EXE_HEADER
        return [exe[o + DMG_ROW * i + 2:o + DMG_ROW * (i + 1)] for i in range(count)]

    alpha = rows(exe_a, DMG_ALPHA[1], DMG_ALPHA[0], DMG_ALPHA[2])
    ex2 = rows(exe_e, DMG_EX2[1], DMG_EX2[0], 0x40)
    out = {}
    for b1 in range(0x20, 0x40):
        best = min(range(len(alpha)), key=lambda a: (sum(abs(x - y) for x, y in zip(ex2[b1], alpha[a])), a))
        out[b1] = best
    return out


def translate_record(rec, reactions=None, storm_k2=False, storm_k1=False):
    """Registro de golpe do EX2 -> alpha (regra 4). `reactions` troca antes a reacao (registros dos arremessos); `storm_k2` aplica
    a regra 12 (o segundo chute do Tiger Storm, STORM_K2_RECORDS); `storm_k1` aplica a regra 14 (o primeiro, STORM_K1_RECORDS)."""
    r = bytearray(rec)
    if (r[3] >> 4) == 1 and not (r[0xC] | (r[0xD] << 8)) & 0x800:      # regra 11
        r[3] = 0xA0 | (r[3] & 0x0F)
        r[0xD] |= 0x08
    if reactions and r[0] in reactions:
        r[0] = reactions[r[0]]
    if r[0] in NEW_REACTIONS or r[0] > MAX_REACTION:
        r[0] = HOOK_REACTION
    if r[1] >= 0x20:
        if r[1] not in B1_MAP:
            raise HitError(f"nivel de dano 0x{r[1]:02X} fora de 0x00..0x3F")
        r[1] = B1_MAP[r[1]]
    if storm_k2:                                                       # regra 12
        r[0] = STORM_K2_REACTION
        r[3] = (STORM_K2_HI << 4) | (r[3] & 0x0F)
        r[5] = STORM_K2_B5
        r[0xD] |= 0x08
    if storm_k1:                                                       # regra 14
        r[3] = (r[3] & 0xF0) | STORM_K1_LO
    return bytes(r)


def entry_length(s7, off):
    """Tamanho de uma entrada da secao 7: 13 bytes de cabecalho e tres listas terminadas por 0xFF."""
    p = off + 13
    for _ in range(3):
        while s7[p] != NONE:
            p += 3
        p += 1
    return p - off


def entry_table(s7):
    t = struct.unpack_from("<1024I", s7)
    return {i: s7[o:o + entry_length(s7, o)] for i, o in enumerate(t) if o}


def used_indices(entry):
    """({registros}, {esferas de ataque}, {esferas de corpo extras}) citados no cabecalho de uma entrada."""
    h = entry[:13]
    return ({x for x in h[0:3] if x != NONE}, {x for x in h[3:9] if x != NONE}, {x for x in h[9:13] if x != NONE})


def free_slots(table, size, used, free_bytes):
    """Indices livres (em ordem): conteudo igual a `free_bytes` e fora de `used`."""
    return [i for i in range(N_SLOTS) if i not in used and table[i * size:(i + 1) * size] == free_bytes]


def filler_record(sec6):
    """Registro de preenchimento: o que mais se repete (empate: o de menor indice)."""
    recs = [sec6[REC_OFF + REC_SIZE * i:REC_OFF + REC_SIZE * (i + 1)] for i in range(N_SLOTS)]
    count = {}
    for r in recs:
        count[r] = count.get(r, 0) + 1
    return max(recs, key=lambda r: (count[r], -recs.index(r)))


def allocate(needed, free, what):
    """{indice do EX2: indice livre do slot}, em ordem crescente de ambos."""
    if len(needed) > len(free):
        raise HitError(f"{what}: {len(needed)} indices do EX2 para {len(free)} livres")
    return dict(zip(sorted(needed), free))


def rewrite_header(entry, rec_map, atk_map, body_map):
    h = bytearray(entry[:13])
    for k in range(13):
        if h[k] == NONE:
            continue
        h[k] = (rec_map if k < 3 else atk_map if k < 9 else body_map)[h[k]]
    return bytes(h) + entry[13:]


def sagat_sources(ex2_pac, mapping, served, redirects, first_extra, extras=None, copied=False):
    """{id do slot ou extra: id da animacao do EX2 cuja entrada ele recebe}, so onde a animacao exibida e do EX2.
    extras: {id extra novo: id do EX2} (ex2_anims.EXTRA_ALIASES; o registro de animacao e o do dono)."""
    ex2_anims = {a["id"]: a for a in X.decode_anims(ex2_pac)}

    def canon(i):
        while ex2_anims[i]["same"] is not None:
            i = ex2_anims[i]["same"]
        return i

    ex2_sec7 = X.split_sections(ex2_pac)[1]
    common = entry_table(ex2_pac[ex2_sec7[0]:ex2_sec7[1]]) if ex2_sec7 else {}
    out = {}
    for want, src in mapping.items():
        if src < 0x300:
            # id do slot que mostra uma animacao comum (as do alpha e as do EX2 tem os mesmos registros de quadro):
            # entrada do EX2 dessa animacao, se ele a tem; senao fica a do slot
            # (`copied`: o id do slot >= 0x300 leva uma copia do registro comum, e portanto a entrada do EX2 dela)
            if (want < 0x300 or copied) and src in common:
                out[want] = src
            continue
        if want >= 0x300:
            out[want] = src                                   # dono do registro ou apelido: a mesma entrada do EX2
        elif redirects.get(want, 0) >= 0x300:
            out[want] = src
    for c, sid in served.items():
        if sid >= first_extra:
            out[sid] = c
    out.update(extras or {})
    return out


def build_own_hits(slot_pac, ex2_pac, mapping, anim_info, redirects, rules):
    """(secao 6, secao 7, info) de um lutador que nao usa nenhum golpe do slot: os 256 registros (traduzidos pela regra 4 e
    11) e as esferas do EX2 nos mesmos indices. Secao 7: cada id do banco 3 leva a entrada da animacao do EX2 que mostra
    (nenhuma, se a animacao ainda e a do slot); cada id comum, a entrada do EX2 do mesmo id, ou da animacao para onde o
    desvio leva. Os indices citados por numero pelo codigo dele valem como estao."""
    ex2 = X.split_sections(ex2_pac)
    e6, e7 = ex2_pac[ex2[0][0]:ex2[0][1]], ex2_pac[ex2[1][0]:ex2[1][1]]
    if len(e6) != SEC6_SIZE:
        raise HitError(f"secao 0 do EX2 com 0x{len(e6):X} bytes")
    entries = entry_table(e7)
    served = {int(k, 16): int(v, 16) for k, v in anim_info["servido"].items()}
    extras = {int(k, 16): int(v, 16) for k, v in anim_info.get("extras", {}).items()}
    sources = {i: i for i in range(0x300)}
    sources.update(sagat_sources(ex2_pac, mapping, served, redirects, anim_info["primeiro_extra"], extras, True))
    sec6 = bytearray(e6)
    for i in range(N_SLOTS):
        o = REC_OFF + REC_SIZE * i
        sec6[o + 1] = rules.levels.get(i, sec6[o + 1])
        if 0x40 <= sec6[o + 1] <= B1_TOP:
            sec6[o + 1] = 0x3F
        sec6[o:o + REC_SIZE] = translate_record(sec6[o:o + REC_SIZE], rules.throw_reactions if i in rules.throw else None)
    table, body, where = [0] * 0x400, bytearray(), {}
    for i in sorted(sources):
        entry = entries.get(sources[i])
        if entry is None:
            continue
        off = where.get(entry)
        if off is None:
            off = where[entry] = TABLE_BYTES + len(body)
            body += entry
        table[i] = off
    info = {"registros": N_SLOTS, "registros_arremesso": {r: r for r in rules.throw}, "secao7": TABLE_BYTES + len(body),
            "ids_do_ex2": [i for i, o in enumerate(table) if o]}
    return bytes(sec6), struct.pack("<1024I", *table) + bytes(body), info


def build_hits(slot_pac, ex2_pac, mapping, anim_info, redirects, rules=None):
    """(secao 6, secao 7, info): dados de golpe do EX2 sobre os do slot. `anim_info` e `redirects` vem de
    ex2_anims.build_bank."""
    rules = rules or rules_for(0x16, 0x0C)
    if rules.own:
        return build_own_hits(slot_pac, ex2_pac, mapping, anim_info, redirects, rules)
    so = F.sections(slot_pac)
    s6, s7 = slot_pac[so[6]:so[7]], slot_pac[so[7]:so[8]]
    ex2 = X.split_sections(ex2_pac)
    if ex2[0] is None or ex2[1] is None:
        raise HitError("PAC do EX2 sem secoes 0 e 1")
    e6, e7 = ex2_pac[ex2[0][0]:ex2[0][1]], ex2_pac[ex2[1][0]:ex2[1][1]]
    if len(s6) != SEC6_SIZE or len(e6) != SEC6_SIZE:
        raise HitError(f"secao de dados de golpe com 0x{len(s6):X} e 0x{len(e6):X} bytes (esperado 0x{SEC6_SIZE:X})")
    slot_entries, ex2_entries = entry_table(s7), entry_table(e7)
    served = {int(k, 16): int(v, 16) for k, v in anim_info["servido"].items()}
    extras = {int(k, 16): int(v, 16) for k, v in anim_info.get("extras", {}).items()}
    last = {int(k, 16) for k in anim_info.get("extras_ultimos", {})}        # ids da regra 10
    sources = sagat_sources(ex2_pac, mapping, served, redirects, anim_info["primeiro_extra"], extras, bool(anim_info.get("copiadas")))
    chosen = {i: ex2_entries[src] for i, src in sources.items() if src in ex2_entries}
    # entradas de animacoes comuns (id do slot < 0x300 -> animacao comum do EX2): seus registros e esferas novos
    # recebem indices livres DEPOIS de tudo o mais, para que nenhum indice ja distribuido (nem os registros de
    # arremesso que o codigo novo cita por numero) mude de lugar
    common = {i for i in chosen if sources[i] < 0x300}
    late = {i for i in chosen if i in extras and i not in last}    # entradas dos ids extras novos (regra 8)
    final_ids = {i for i in chosen if i in last}                    # regra 10: depois do registro do Cannon

    used_r, used_a, used_b = set(), set(), set()
    for e in slot_entries.values():
        r, a, b = used_indices(e)
        used_r |= r
        used_a |= a
        used_b |= b
    need_r, need_a, need_b = set(), set(), set()
    more_r, more_a, more_b = set(), set(), set()
    late_r, late_a, late_b = set(), set(), set()
    fin_r, fin_a, fin_b = set(), set(), set()
    for i, e in chosen.items():
        r, a, b = used_indices(e)
        if i in final_ids:
            fin_r |= r
            fin_a |= a
            fin_b |= b
        elif i in common:
            more_r |= r
            more_a |= a
            more_b |= b
        elif i in late:
            late_r |= r
            late_a |= a
            late_b |= b
        else:
            need_r |= r
            need_a |= a
            need_b |= b
    fill = filler_record(s6)
    zero = bytes(SPHERE_SIZE)
    rec_t, atk_t, body_t = s6[REC_OFF:ATK_OFF], s6[ATK_OFF:XBODY_OFF], s6[XBODY_OFF:]
    free_r = free_slots(rec_t, REC_SIZE, used_r, fill)
    rec_map = allocate(need_r, free_r, "registros de golpe")
    taken = set(rec_map.values())
    throw_extra = allocate(set(rules.throw) - set(rec_map), [i for i in free_r if i not in taken],
                           "registros dos arremessos")
    throw_map = {t: rec_map.get(t, throw_extra.get(t)) for t in rules.throw}
    free_a, free_b = free_slots(atk_t, SPHERE_SIZE, used_a, zero), free_slots(body_t, SPHERE_SIZE, used_b, zero)
    atk_map = allocate(need_a, free_a, "esferas de ataque")
    body_map = allocate(need_b, free_b, "esferas de corpo extras")
    for known, more, free, what in ((rec_map, more_r - set(throw_extra), free_r, "registros de golpe"),
                                    (atk_map, more_a, free_a, "esferas de ataque"),
                                    (body_map, more_b, free_b, "esferas de corpo extras")):
        busy = set(known.values()) | (set(throw_extra.values()) if known is rec_map else set())
        known.update(allocate(more - set(known), [i for i in free if i not in busy], what))
    for known, more, free, what in ((rec_map, late_r - set(throw_extra), free_r, "registros de golpe"),
                                    (atk_map, late_a, free_a, "esferas de ataque"),
                                    (body_map, late_b, free_b, "esferas de corpo extras")):
        busy = set(known.values()) | (set(throw_extra.values()) if known is rec_map else set())
        known.update(allocate(more - set(known), [i for i in free if i not in busy], what))

    # registros do Cannon (regra 9): so se nenhuma entrada ou arremesso ja os recebeu; os proximos slots livres, depois de tudo
    busy = set(rec_map.values()) | set(throw_extra.values())
    cannon_extra = allocate(set(rules.cannon) - set(rec_map) - set(throw_extra),
                            [i for i in free_r if i not in busy], "registros do Cannon")
    cannon_map = {c: rec_map.get(c, throw_extra.get(c, cannon_extra.get(c))) for c in rules.cannon}

    # regra 10: os ultimos de todos (depois do Cannon); o que ja tem slot (de outra entrada) o mantem
    clash = fin_r & (set(throw_extra) | set(cannon_extra)) - set(rec_map)
    if clash:
        raise HitError(f"registros {sorted(clash)} da regra 10 ja sao de arremesso ou do Cannon")
    for known, more, free, what in ((rec_map, fin_r, free_r, "registros de golpe"),
                                    (atk_map, fin_a, free_a, "esferas de ataque"),
                                    (body_map, fin_b, free_b, "esferas de corpo extras")):
        busy = set(known.values())
        if known is rec_map:
            busy |= set(throw_extra.values()) | set(cannon_extra.values())
        known.update(allocate(more - set(known), [i for i in free if i not in busy], what))

    # regra 13: os registros de segurar do Storm, depois de tudo (inclusive os da regra 10): cada um num par de slots livres consecutivos
    busy = set(rec_map.values()) | set(throw_extra.values()) | set(cannon_extra.values())
    avail = [i for i in free_r if i not in busy]
    hold_map = {}
    for h in rules.hold:
        first = next((a for a, b in zip(avail, avail[1:]) if b == a + 1), None)
        if first is None:
            raise HitError("registros de segurar: sem dois slots livres consecutivos")
        hold_map[h] = first
        avail = [i for i in avail if i not in (first, first + 1)]

    sec6 = bytearray(s6)
    sec6[BODY_OFF:REC_OFF] = e6[BODY_OFF:REC_OFF]
    b1_used = {}
    levels = [s6[REC_OFF + REC_SIZE * i + 1] for i in range(N_SLOTS)]     # nivel de dano de antes da traducao (sagat_damage.h)
    for src, dst in sorted({**rec_map, **throw_extra, **cannon_extra}.items()):
        rec = e6[REC_OFF + REC_SIZE * src:REC_OFF + REC_SIZE * (src + 1)]
        sec6[REC_OFF + REC_SIZE * dst:REC_OFF + REC_SIZE * (dst + 1)] = \
            translate_record(rec, rules.throw_reactions if src in rules.throw else None, src in rules.k2,
                             src in rules.k1)
        levels[dst] = rec[1]
        if rec[1] >= 0x20:
            b1_used[rec[1]] = B1_MAP[rec[1]]
    for src, first in sorted(hold_map.items()):                           # regra 13: o mesmo registro nos dois slots do par
        rec = e6[REC_OFF + REC_SIZE * src:REC_OFF + REC_SIZE * (src + 1)]
        for dst in (first, first + 1):
            sec6[REC_OFF + REC_SIZE * dst:REC_OFF + REC_SIZE * (dst + 1)] = translate_record(rec)
            levels[dst] = rec[1]
        if rec[1] >= 0x20:
            b1_used[rec[1]] = B1_MAP[rec[1]]
    if rules.hold:                                                        # regra 15: os seis do voo, com o dano que o slot ja tinha
        given = set(rec_map.values()) | set(throw_extra.values()) | set(cannon_extra.values()) | {i + k for i in hold_map.values() for k in (0, 1)}
        if given & set(FLIGHT_SLOTS):
            raise HitError(f"regra 15: slots {sorted(given & set(FLIGHT_SLOTS))} do voo ja distribuidos")
        for src, dst in zip(FLIGHT_RECORDS, FLIGHT_SLOTS):
            o = REC_OFF + REC_SIZE * dst
            rec = bytearray(translate_record(e6[REC_OFF + REC_SIZE * src:REC_OFF + REC_SIZE * (src + 1)]))
            rec[1] = s6[o + 1]
            levels[dst] = e6[REC_OFF + REC_SIZE * src + 1]
            sec6[o:o + REC_SIZE] = rec
    for src, dst in atk_map.items():
        sec6[ATK_OFF + SPHERE_SIZE * dst:ATK_OFF + SPHERE_SIZE * (dst + 1)] = \
            e6[ATK_OFF + SPHERE_SIZE * src:ATK_OFF + SPHERE_SIZE * (src + 1)]
    for src, dst in body_map.items():
        sec6[XBODY_OFF + SPHERE_SIZE * dst:XBODY_OFF + SPHERE_SIZE * (dst + 1)] = \
            e6[XBODY_OFF + SPHERE_SIZE * src:XBODY_OFF + SPHERE_SIZE * (src + 1)]

    final = {}
    for i in range(0x400):
        if i in sources:
            if i in chosen:
                final[i] = rewrite_header(chosen[i], rec_map, atk_map, body_map)
        elif i in slot_entries:
            final[i] = slot_entries[i]
            if 0x200 <= i < 0x300 and i in ex2_entries:                   # mesmo golpe com o registro do slot: o dano e o do EX2
                for a, b in zip(slot_entries[i][:3], ex2_entries[i][:3]):
                    if a != NONE and b != NONE:
                        levels[a] = e6[REC_OFF + REC_SIZE * b + 1]
    table, body, where = [0] * 0x400, bytearray(), {}
    for i in sorted(final):
        off = where.get(final[i])
        if off is None:
            off = where[final[i]] = TABLE_BYTES + len(body)
            body += final[i]
        table[i] = off
    sec7 = struct.pack("<1024I", *table) + bytes(body)
    info = {
        "registros": len(rec_map), "esferas_ataque": len(atk_map), "esferas_corpo": len(body_map),
        "mapa_registros": dict(rec_map), "registros_arremesso": throw_map, "registros_cannon": cannon_map, "registros_segurar": hold_map, "mapa_esferas_ataque": dict(atk_map), "mapa_esferas_corpo": dict(body_map),
        "ids_do_ex2": sorted(chosen), "ids_do_ex2_sem_entrada": sorted(set(sources) - set(chosen)),
        "ids_extras": sorted(i for i in chosen if i >= anim_info["primeiro_extra"]),
        "niveis_dano": levels, "b1_usado": dict(sorted(b1_used.items())), "secao7": len(sec7),
        "reacoes_trocadas": sum(1 for s in {**rec_map, **throw_extra}
                                if e6[REC_OFF + REC_SIZE * s] in NEW_REACTIONS
                                or e6[REC_OFF + REC_SIZE * s] > MAX_REACTION),
    }
    return bytes(sec6), sec7, info

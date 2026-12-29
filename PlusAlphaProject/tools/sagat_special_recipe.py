#!/usr/bin/env python3
"""Receita dos golpes especiais do Sagat (Tiger Shot, Ground Tiger Shot, Tiger Blow, Tiger Crush, Tiger Fake) no slot do
Ryu do EX Plus Alpha.

O Sagat importado do EX2 Plus (docs/IMPORTAR_LUTADOR_EX2.md) ja tem as animacoes e os colisores dos especiais (ids
extras do banco 3). Esta receita traz os comandos e a logica por quadro, traduzidos instrucao por instrucao do overlay
do EX2 (`OVL/PL16_1.OVL`: Shot 0x8002EE80, Blow 0x8002F0EC, Crush 0x8002F40C, Fake 0x80030C64) para o MIPS do alpha, e
grava tudo na area livre do overlay do Ryu, depois do bloco dos arremessos (sagat_throw_recipe.py). O lado 2 soma
0x49A00 a todo endereco do overlay (as chamadas ao executavel nao mudam). Os supers e o contra-ataque continuam os do Ryu.

Comandos (Sagat; o Ryu do outro lado nao muda):
  236+P Tiger Shot (estado 0)  236+K Ground Tiger Shot (estado 4)  623+P Tiger Blow (estado 1)
  623+K Tiger Crush (estado 3) 421+P Tiger Fake (estado 9)

Como a decisao do comando e ligada (so dados, mais um involucro):
  - A entrada 1 do overlay (+0x1524 -> 0x80043004, chamada todo quadro, por lutador) passa a apontar para `decide`: ela
    chama a rotina original do Ryu (0x80044A60, nativa e intacta: supers, contra-ataque, Hadouken, Shoryuken e
    Tatsumaki) e, depois, testa dois blocos novos: 236+K (contador +0x1364, estado 4) e 421+P (contador +0x1368, estado 9).
    Se um super disparar, o modo vira 0x13 e a permissao (0x8015D718) nega os blocos novos.
  - O Hadouken (236+P, estado 0), o Shoryuken (623+P, estado 1) e o Tatsumaki (estado 3) do Ryu continuam decidindo; a
    tabela de comando do Tatsumaki ganha a sequencia 623 (vira 623+K) e a do "estado 8" (EX, atras da bandeira
    0x801E9603) e neutralizada (mascara de botoes 0, que nunca casa).
  - A tabela de despacho dos estados do modo 0x13 (0x800433C4) troca as entradas 0, 1, 3, 4 e 9 pelos manipuladores
    novos. O estado 0 e o 4 passam por `thunk_hi` e `thunk_lo`, que gravam no rascunho se o tiro e alto ou baixo.
  - Nada e gravado sem a guarda por palavra original (ou ja nova, para ser idempotente); as palavras de despacho e a
    entrada 1 vao POR ULTIMO.

A bola do Tiger Shot e o objeto do Hadouken (tipo 0): logo depois de 0x8014E3C4 o ponteiro de parametros do objeto
(+0x10B8) passa a uma linha propria do bloco (velocidade 224/320/384, registro 0x1A..0x1C do Ryu). A altura da COLISAO
(alta -408, baixa -245, relativas ao y do dono) sai do halfword 0x80044654 do overlay do lado (lido pela bola no
lancamento). O DESENHO fica na altura do punho do Sagat: desenho = y da bola + deslocamento +0xAE (0x8014E4C4..0x8014E4F4,
dentro do tique da bola), com +0xAE = DRAW_HIGH (+41) ou DRAW_LOW (+15): as maos a -367 e -230 no quadro de soltura (quadro
0xC da 0x317/0x31A do EX2); o mesmo calculo da o punho do Ryu a -304 no quadro de soltura do Hadouken (0xB), que e a altura
do desenho da bola dele; `check` refaz a conta.
Ordem do quadro (0x8010B75C: os dois lutadores, 0x8010B77C: 0x8012CB5C -> bolas em 0x8012CBC4): o dono corre primeiro, a bola
depois, no mesmo quadro. O handler da bola (0x8004B154 -> 0x8004B528, estados 0 e 1) fazia, sozinho, tres coisas que
tiravam a bola da altura: na ESPERA (+0x13A0 do dono = 0) regrava a cada tique o y como a media do GTE dos dois ossos das
maos (0x8004B774..0x8004B798, "peito", muda a cada quadro) e desenha com +0xAE = 0; no tique do LANCAMENTO grava
+0xAE = -u16 (0x8004B5F0) e desenha na hora, no y do dono - 0x130 (-304) antes de o dono regravar +0xAE; depois voa reto. O
dono nao consegue corrigir isso por fora (a bola recalcula e desenha dentro do mesmo tique, depois dele). Por isso duas
trocas de UMA palavra cada, so no overlay do lado do Sagat (guardadas, `nop`): a gravacao do y da espera
(0x8004B798) e a de +0xAE do lancamento (0x8004B5F0). A bola do Sagat nasce com +0xAE = DRAW_* e y = y do dono - 0x130 + u16
(o mesmo y que o lancamento regrava), de modo que desenha no punho desde o primeiro tique ate o fim; o x e o z da espera
continuam seguindo as maos. So o Tiger Shot cria bolas do tipo 0 no lado do Sagat (o outro criador de bolas do overlay, 0x80046520, usa o tipo 6).

Sempuu-Kyaku (->+MK) do Ryu: o Sagat nao tem esse golpe. O normal do modo 0x12 (entrada 0, 0x80044664) troca o estado 4
(chute medio em pe) pelo 0x12 quando a frente esta apertada (0x800446A4..0x800446B0). So por dados, no lado do Sagat, o
estado 0x12 vira copia do 4: rotina (0x800432AC), id de animacao (0x800432D4: 0x31B) e linha de quadros (0x80043320).
->+MK sai o chute medio normal; nada mais le o estado 0x12 do modo 0x12.

Mapa das chamadas (EX2 -> alpha; `check` compara a forma de cada par nos dois executaveis), alem das dos arremessos:
  0x8013DC94 -> 0x80115574 (troca de animacao)    0x8013DEC8 -> 0x801157A4 (continua no quadro)
  0x801A7C64 -> 0x8015A180 (vira)                 0x801A8CF4 -> 0x8015AFEC (posicao inicial)
  0x801A80CC -> 0x8015A428 (vira para o adversario) 0x801ABCB4 -> 0x8015D368 (teste de pouso)
  0x8019AED4 -> 0x8014E3C4 (cria o objeto da bola)
  0x800319E0 (overlay do EX2, 18 instrucoes: roteiro vertical do Crush) -> `vscript`, sub-rotina local.
Campos do lutador: os da regiao de estado tem deslocamento fixo 0x298 (+0x17AB -> +0x1513, +0x17B0 -> +0x1518, ...);
o resto (+0x1D9 -> +0x1D5, +0x1E0 -> +0x1DA, +0x17B2/+0x17B4 -> +0x151A/+0x151C) esta em ASM com o EX2 ao lado.
Rascunho: bloco absoluto na area nova (SCRATCH), NUNCA em +0x1370..+0x13BC (vetor do motor); o Tiger Shot usa
+0x139C/+0x13A0 do lutador como o Hadouken do Ryu (a bola le +0x13A0 do dono).

O que NAO foi traduzido (decidido):
  - som +0x801B6B04(f, 0x2A) do Shot (nao ha equivalente conhecido) e escala de tempo +0x15C2 (e sempre 100 nos especiais);
  - vozes: usam os indices do Ryu (Hado 0xB, Shoryu 0xC, Tatsumaki 7); o Fake usa o do Hado;
  - +0x17B2/+0x17B4 (9 no Blow do EX2): grava a constante do Shoryu do alpha (0x0E);
  - ganho de barra "como o Ryu": o bloco do Ground ganha +3 (como o Hado); o Fake nao ganha.

Uso:
  python sagat_special_recipe.py check            confere a receita contra os discos (alpha e EX2)
  python sagat_special_recipe.py header [saida.h] gera sagat_special_recipe.h
  python sagat_special_recipe.py list             imprime a posicao e o tamanho de cada rotina
"""
import argparse
import re
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR), str(TOOLS_DIR / "model_view2")]

import evil_sakura_recipe as ES  # noqa: E402  (Mem)
import formats as F  # noqa: E402  (esqueleto e animacoes do alpha)
import sagat_throw_recipe as TR  # noqa: E402  (chamadas do executavel, verificacoes comuns, bloco dos arremessos)

OVL_BASE, PAC_BASE, SIDE_DELTA = TR.OVL_BASE, TR.PAC_BASE, TR.SIDE_DELTA
AREA = 0x8004CED0                          # logo depois do bloco dos arremessos (0x8004C800..0x8004CECC), alinhado em 16
AREA_END = PAC_BASE[0]                     # 0x8004E800: o PAC do lutador comeca ai
SG_OVL_READ = 0x9800                       # o jogo le o overlay do Ryu por setores inteiros

# --- Overlay do Ryu: palavras que a receita troca ou confere (lado 1; ponteiros de overlay somam SIDE_DELTA no lado 2) ---
ENTRY1 = 0x80043004                        # entrada 1 (decisao): 0x80044A60
RYU_DECIDE = 0x80044A60
RYU_DECIDE_FIRST = 0x27BDFFD0              # addiu sp,sp,-0x30
DISPATCH = 0x800433C4                      # tabela por +0x1517 (16 palavras)
DISPATCH_OLD = {0: 0x80045480, 1: 0x8004572C, 3: 0x80045B64, 4: 0x80045480, 9: 0x8004703C}
TATSU_TABLE = 0x800431B4                   # 214+K do Tatsumaki: {0x0000, 3, 0x4000, 0xC000, 0x8000, 0x0640}
TATSU_NEW = {0x800431B8: (0x40002000, 0xC0004000), 0x800431BC: (0x06406000, 0x06408000)}   # 623+K
STATE8_TABLE = 0x800431F4                  # tabela do "estado 8" (EX): {0, 1, 0xF000, 0x0980}
STATE8_NEW = (0x800431F8, 0x0000F000, 0x0980F000)   # mascara 0: nunca casa
HADO_TABLE = (0x80043190, (0x00030000, 0x60004000, 0x09802000))      # 236+P (intacto)
SHORYU_TABLE = (0x8004319C, (0x00030000, 0x40002000, 0x09806000))    # 623+P (intacto)
HEIGHT_HW = 0x80044654                     # halfword da altura da bola (+0x16 = y - 0x130 + u16; +0xAE = -u16)
# Sempuu-Kyaku do Ryu: no modo 0x12, estado 4 + frente -> estado 0x12. O estado 0x12 vira copia do 4 (so dados)
SEMPU_STATE, NORMAL_MK_STATE = 0x12, 4
HANDLER_TABLE = 0x80043264                 # rotina por estado do modo 0x12 (ponteiros de overlay)
ANIM_TABLE = 0x800432B0                    # id de animacao por estado (halfwords)
ROW_TABLE = 0x800432D8                     # 4 bytes por estado: {quadro inicial, quadro final, quadro do gatilho, argumento}
SEMPU_HANDLER = HANDLER_TABLE + 4 * SEMPU_STATE        # 0x800432AC: 0x800449B8 -> 0x800447F8
SEMPU_ANIM = ANIM_TABLE + 2 * SEMPU_STATE              # 0x800432D4: 0x318 -> 0x31B (palavra: o halfword alto e 0)
SEMPU_ROW = ROW_TABLE + 4 * SEMPU_STATE                # 0x80043320: 0x0A0C2400 -> 0x0A040000
SEMPU_OLD = (0x800449B8, 0x00000318, 0x0A0C2400)       # rotina do Sempuu-Kyaku, anim 0x318, linha {0,0x24,0xC,0xA}
SEMPU_NEW = (0x800447F8, 0x0000031B, 0x0A040000)       # as do estado 4: rotina comum, anim 0x31B, linha {0,0,4,0xA}
# palavras do codigo do modo 0x12 que fazem a troca (conferidas, nunca gravadas): ori v0,zero,4 / ori v0,zero,0x12 / sb
SEMPU_CODE = ((0x800446A4, 0x34020004), (0x800446AC, 0x34020012), (0x800446B0, 0xA2021517))
# Rasteira forte (agachado+HK, animacao 0x31E): o estado 11 do modo 0x12 (rotina generica 0x800447F8; so o estado 11 serve a
# 0x31E na tabela de animacoes) e cancelavel em especial/super no Ryu porque a permissao (0x8015D718) libera enquanto
# `(+0x1521 & 0x7F) <= limite` (6 nos especiais, 0xF nos supers), e o contador (zerado ao iniciar o normal em 0x8015D6F0,
# +1 por tique em 0x80153430 so fora do hitstop e parado em 0x7F) fica em 6 quando o chute acerta. O Sagat nao cancela: a
# entrada 11 da tabela de rotinas aponta para `crhk`, que satura o contador (|= 0x7F) enquanto a animacao e a 0x31E e segue
# para a rotina generica (a0 intacto). Fora da 0x31E ela e so um salto.
CRHK_STATE, CRHK_ANIM = 11, 0x31E
CRHK_ENTRY = HANDLER_TABLE + 4 * CRHK_STATE            # 0x80043290: 0x800447F8 (a generica)
GENERIC_HANDLER = SEMPU_NEW[0]                         # 0x800447F8
LAUNCH = 0x8004B5D8                        # lancamento da bola: lui a1 ; lhu a1,lo(a1) ; ... ; sh v1,0xae(s1)
# O handler do tipo 0 (0x8004B154 -> 0x8004B528, chamado todo quadro do estado 0/1) recalcula o y da bola na ESPERA
# (antes de +0x13A0 do dono) como a media dos dois ossos das maos (GTE; "peito") e, no lancamento, grava +0xAE = -u16 e
# desenha logo em seguida: desenho = y do dono - 0x130 nesse quadro. As duas trocas abaixo (uma palavra cada, no lado do
# Sagat) viram `nop` as duas gravacoes; o dono grava +0xAE e o y uma vez, ao criar a bola (ASM_SHOT, `sh_born`).
HOLD_Y_STORE = 0x8004B798                  # sh v0,0x16(s1): y da espera (media dos ossos)
LAUNCH_AE_STORE = 0x8004B5F0               # sh v1,0xae(s1): +0xAE = -u16 no lancamento
HOLD_Y_OLD, LAUNCH_AE_OLD = 0xA6220016, 0xA62300AE
BALL_FN = (0x8004B528, 0x8004B8C8)         # rotina do estado 0/1 da bola (a unica que grava +0x16 e +0xAE dela)
RELEASE_TABLE = 0x80043414                 # quadros de soltura do Hadouken: {0x17, 0x18, 0x19}
BALL_ROWS_EXE = 0x801B2820                 # linhas do objeto tipo 0 (velocidade, 0x60, registro, 0x20) no executavel
NEW_STATES = {"thunk_hi": 0, "blow": 1, "crush": 3, "thunk_lo": 4, "fake": 9}

# --- Chamadas ao executavel do alpha (alem das de TR) -------------------------------------------------------------
F_ANIM, F_ANIMAT, F_TURN, F_POS = 0x80115574, 0x801157A4, 0x8015A180, 0x8015AFEC
F_FACE, F_LAND2, F_NEWOBJ = 0x8015A428, 0x8015D368, 0x8014E3C4
F_MATCH, F_PERM, F_SETMODE, F_SLOT = 0x8015830C, 0x8015D718, 0x8015E12C, 0x80123CA8
F_ADV, F_VEL, F_ZERO = TR.F_ADV, TR.F_VEL, TR.F_ZERO
F_INTEG, F_CLAMP, F_SCRIPT = TR.F_INTEG, TR.F_CLAMP, TR.F_SCRIPT
F_POSTURE, F_VOICE = TR.F_POSTURE, TR.F_VOICE
F_LAND = F_LAND2                           # a mesma rotina de pouso nas duas traducoes
# (alpha, EX2, semelhanca minima) conferida por `check`; as de TR.CALL_PAIRS ja sao conferidas pelos arremessos
CALL_PAIRS = (
    (F_ANIM, 0x8013DC94, 0.7), (F_ANIMAT, 0x8013DEC8, 0.5), (F_TURN, 0x801A7C64, 0.35), (F_POS, 0x801A8CF4, 0.9),
    (F_FACE, 0x801A80CC, 0.9), (F_LAND2, 0x801ABCB4, 0.5), (F_NEWOBJ, 0x8019AED4, 0.5), (F_MATCH, 0x801A4EF4, 0.8),
    (F_PERM, 0x801AC0C8, 0.4), (F_SETMODE, 0x801AD180, 0.9),
)
EXE_TARGETS = {v for k, v in globals().items() if k.startswith("F_") and isinstance(v, int)} | TR.EXE_TARGETS

# --- Posicoes no overlay do EX2 (0x8002C000) ------------------------------------------------------------------------
EX2_OVL_BASE = TR.EX2_OVL_BASE
EX2_SHOT, EX2_BLOW, EX2_CRUSH, EX2_FAKE, EX2_VSCRIPT = 0x8002EE80, 0x8002F0EC, 0x8002F40C, 0x80030C64, 0x800319E0
EX2_ENDS = {EX2_SHOT: 0x8002F0EC, EX2_BLOW: 0x8002F40C, EX2_CRUSH: 0x8002F688, EX2_FAKE: 0x80030D7C,
            EX2_VSCRIPT: 0x80031A28}

# --- Tabelas (numeros copiados dos roteiros do EX2; `check` compara cada uma com o disco) ---------------------------
LINES_SHOT = ((224, 0x60, 0x1A, 0x20), (320, 0x60, 0x1B, 0x20), (384, 0x60, 0x1C, 0x20))   # tipo 0, linha de cada forca
ROW_BLOW = ((320, 28, 0x1D0000, 0x20000), (336, 28, 0x250000, 0x20000), (352, 28, 0x2D0000, 0x20000))   # 0x8002C2C4
ROW_CRUSH = ((400, 35, 0, 0), (432, 35, 0, 0), (464, 35, 0, 0))                                        # 0x8002C2F4
SLIDE_BLOW = ((5, 576), (11, 152), (99, 0))                                                          # 0x8002C1F4
X_CRUSH = ((0, 0), (1, 1392), (2, 1440), (3, 1680), (99, 0))                                           # 0x8002C200
Y_CRUSH = ((0, 0), (1, 0x5A0000), (2, 0x5A0000), (3, 0x5A0000), (6, 0x50000), (11, 0), (15, -0x24000), (18, -0x40000),
           (21, -0x5F0000), (99, 0))                                                                   # 0x8002C214, 10 pares
REL_FRAME = (0x17, 0x18, 0x19)                                                                         # 0x8002C430
PAUSE = (0, 1, 2)                                                                                      # 0x8002C448
CMD_236K = (0x00030000, 0x60004000, 0x06402000)                                                        # 0x8002C080
CMD_421P = (0x00030000, 0x40008000, 0x0980C000)                                                        # 0x8002C108
EX2_TABLES = (("ROW_BLOW", 0x8002C2C4, "rows", ROW_BLOW), ("ROW_CRUSH", 0x8002C2F4, "rows", ROW_CRUSH),
              ("SLIDE_BLOW", 0x8002C1F4, "pairs16", SLIDE_BLOW), ("X_CRUSH", 0x8002C200, "pairs16", X_CRUSH),
              ("Y_CRUSH", 0x8002C214, "pairs32", Y_CRUSH), ("REL_FRAME", 0x8002C430, "bytes", REL_FRAME),
              ("PAUSE", 0x8002C448, "bytes", PAUSE), ("CMD_236K", 0x8002C080, "words", CMD_236K),
              ("CMD_421P", 0x8002C108, "words", CMD_421P))

# Ids de animacao e registros que o PAC convertido precisa ter servido (conferidos pelo plugin antes de gravar)
SPECIAL_EX2_ANIMS = (("ANIM_SHOT_HI", 0x317), ("ANIM_SHOT_LO", 0x31A), ("ANIM_BLOW_L", 0x31D), ("ANIM_CRUSH", 0x320),
                     ("ANIM_FAKE", 0x338))
SPECIAL_EX2_EXTRAS = (("ANIM_BLOW_M", 0x31E), ("ANIM_BLOW_H", 0x31F), ("ANIM_BLOW_S", 0x339))
SPECIAL_EX2_RECS = (0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x52, 0x53, 0x54)   # registros so das entradas dos ids extras
SPECIAL_ANIM_ORDER = tuple(n for n, _ in SPECIAL_EX2_ANIMS) + tuple(n for n, _ in SPECIAL_EX2_EXTRAS)

# Indices de voz do Sagat nas linhas do EX2 (EX2 0x801B6488(id, lado, indice, 0) em 0x8002F00C Tiger Shot e Ground Tiger Shot = 4,
# 0x8002F1EC Tiger Blow = 0, 0x8002F510 Tiger Crush = 2, 0x80030D40 Tiger Fake = 0xE); o plugin troca as linhas do Ryu pelas dele.
VOICES = {"VOICE_SHOT": 4, "VOICE_BLOW": 0, "VOICE_CRUSH": 2, "VOICE_FAKE": 0xE}
BALL_HEIGHT = {"HEIGHT_HIGH": -104, "HEIGHT_LOW": 59}                                   # u16 de 0x80044654 (ver o doc)
# Colisao da bola = y do dono - 0x130 + u16: -408 (alta) e -245 (baixa). Desenho = colisao + +0xAE; o dono grava +0xAE ao
# criar a bola (e a cada tique dos subestados 3 e 4) para por o desenho no punho: -367 - (-408) = 41 e -230 - (-245) = 15
# (ver `fist_heights`); a bola nao regrava +0xAE nem o y da espera (trocas HOLD_Y_STORE e LAUNCH_AE_STORE)
DRAW_OFFSET = {"DRAW_HIGH": 41, "DRAW_LOW": 15}
# Esfera de choque bola x bola do EX2 (objeto 0x20/0x21: centro +0xCE/+0xD0/+0xD2, raio +0xD4; +0xD0 = y do corpo + 0x20 nas
# variantes altas, = y nas baixas; +0xD4 = 0x30 no Shot e 0x50 no Cannon). No alpha as duas colisoes leem o mesmo y (+0x16), entao
# o dono grava dois bytes por objeto na folga de alinhamento do stride (+0x10C2 = dy, s8; +0x10C3 = raio; 0 = sem esfera propria)
# e o plugin troca y e raio so durante a colisao bola x bola (sagat_ball_shock.h)
SHOCK = {"SHOCK_DY_HIGH": 0x20, "SHOCK_R_SHOT": 0x30, "SHOCK_R_CANNON": 0x50}
COLLISION_Y = {"DRAW_HIGH": -304 + BALL_HEIGHT["HEIGHT_HIGH"], "DRAW_LOW": -304 + BALL_HEIGHT["HEIGHT_LOW"]}
FIST_BONES = (7, 11)                       # ossos das maos (HANDS de ex2_formats); no Ryu a bola fica na altura do osso 7
RELEASE_FRAME = {"ryu": 0xB, "sagat": 0xC}   # quadro em que o dono liga +0x13A0 (soltura): o desenho vem dessa pose
RYU_BALL_DRAW_Y = -304                     # y do desenho da bola do Hadouken: y do dono - 0x130

# --- Layout do bloco (relativo a base; lado 2 +SIDE_DELTA) -------------------------------------------------------------
OFF = {"LINES_SHOT": 0x000, "ROW_BLOW": 0x018, "ROW_CRUSH": 0x048, "SLIDE_BLOW": 0x078, "X_CRUSH": 0x084,
       "Y_CRUSH": 0x098, "REL_FRAME": 0x0E8, "PAUSE": 0x0EC, "BLOW_ID": 0x0F0, "CMD_236K": 0x0F8, "CMD_421P": 0x104,
       "SCRATCH": 0x120}
DATA_BYTES = 0x140
# rascunho: SC_A/SC_B indices dos roteiros (EX2 +0x1634/+0x1638), SC_ANIM id da animacao (+0x16F4), SC_FLAG baixo/alto
# no Shot e contador de pausa no Crush (+0x16F8), SC_BALL ponteiro da bola do Shot (novo)
SCRATCH_FIELDS = {"SC_A": 0x00, "SC_B": 0x04, "SC_ANIM": 0x08, "SC_FLAG": 0x0C, "SC_BALL": 0x10}
SCRATCH_BYTES = 0x20
VECTOR_RANGE = TR.VECTOR_RANGE
ALLOWED_VECTOR = {"shot": (0x139C, 0x13A0)}   # o Tiger Shot usa +0x139C/+0x13A0 como o Hadouken do Ryu

# ordem das rotinas no bloco de codigo
ROUTINES = ("decide", "ball_slot", "vscript", "thunk_hi", "thunk_lo", "shot", "blow", "crush", "fake", "crhk")
LOCAL_JAL = {"ball_slot", "vscript"}


# --- Montador MIPS (o de evil_sakura_recipe.asm, com os desvios por registrador e negu) ------------------------------------
REGS = ES.REGS
_I_OPS = {"addiu": 9, "slti": 10, "sltiu": 11, "andi": 12, "ori": 13, "xori": 14}
_MEM_OPS = {"lb": 0x20, "lh": 0x21, "lw": 0x23, "lbu": 0x24, "lhu": 0x25, "sb": 0x28, "sh": 0x29, "sw": 0x2B}
_R_OPS = {"addu": 0x21, "subu": 0x23, "and": 0x24, "or": 0x25, "xor": 0x26, "slt": 0x2A, "sltu": 0x2B}
_SHIFTS = {"sll": 0, "srl": 2, "sra": 3}


def asm(src, base, syms):
    """Monta `src` a partir de `base`. Rotulos "nome:", %hi(x)/%lo(x), x+n e as pseudo-instrucoes nop, move, negu, b,
    beqz e bnez. Devolve (palavras, rotulos)."""
    items, labels, pc = [], {}, base
    for raw in src.strip().splitlines():
        line = raw.split("#")[0].strip()
        if not line:
            continue
        if line.endswith(":"):
            if line[:-1] in labels:
                raise ValueError(f"rotulo repetido: {line}")
            labels[line[:-1]] = pc
            continue
        items.append((pc, line))
        pc += 4
    env = dict(syms)
    env.update(labels)

    def val(t):
        t = t.strip()
        if t.startswith("%hi("):
            a = val(t[4:-1])
            return ((a >> 16) + (1 if a & 0x8000 else 0)) & 0xFFFF
        if t.startswith("%lo("):
            return val(t[4:-1]) & 0xFFFF
        if t in env:
            return env[t]
        if "+" in t[1:]:
            a, b = t.rsplit("+", 1)
            return val(a) + val(b)
        return int(t, 0)

    def reg(t):
        return REGS[t.strip()]

    def imm16(v, signed):
        if signed and not -0x8000 <= v <= 0x7FFF and not 0 <= v <= 0xFFFF:
            raise ValueError(f"imediato fora do alcance: {v}")
        if not signed and not 0 <= v <= 0xFFFF:
            raise ValueError(f"imediato sem sinal fora do alcance: {v}")
        return v & 0xFFFF

    def branch(pc, target):
        off = (target - (pc + 4)) >> 2
        if target & 3 or not -0x8000 <= off <= 0x7FFF:
            raise ValueError(f"desvio fora do alcance em 0x{pc:08X}")
        return off & 0xFFFF

    words = []
    for pc, line in items:
        op, _, rest = line.partition(" ")
        a = [x.strip() for x in rest.split(",")] if rest else []
        if op == "nop":
            w = 0
        elif op == "move":
            w = (reg(a[1]) << 21) | (reg(a[0]) << 11) | 0x21
        elif op == "negu":
            w = (reg(a[1]) << 16) | (reg(a[0]) << 11) | 0x23
        elif op in _R_OPS:
            w = (reg(a[1]) << 21) | (reg(a[2]) << 16) | (reg(a[0]) << 11) | _R_OPS[op]
        elif op in _SHIFTS:
            w = (reg(a[1]) << 16) | (reg(a[0]) << 11) | ((val(a[2]) & 31) << 6) | _SHIFTS[op]
        elif op == "mult":
            w = (reg(a[0]) << 21) | (reg(a[1]) << 16) | 0x18
        elif op == "mflo":
            w = (reg(a[0]) << 11) | 0x12
        elif op == "jr":
            w = (reg(a[0]) << 21) | 8
        elif op in _I_OPS:
            w = (_I_OPS[op] << 26) | (reg(a[1]) << 21) | (reg(a[0]) << 16) | imm16(val(a[2]), op in ("addiu", "slti", "sltiu"))
        elif op == "lui":
            w = (15 << 26) | (reg(a[0]) << 16) | imm16(val(a[1]), False)
        elif op in _MEM_OPS:
            off, _, base_r = a[1].partition("(")
            w = (_MEM_OPS[op] << 26) | (reg(base_r[:-1]) << 21) | (reg(a[0]) << 16) | imm16(val(off or "0"), True)
        elif op in ("beq", "bne"):
            w = ((4 if op == "beq" else 5) << 26) | (reg(a[0]) << 21) | (reg(a[1]) << 16) | branch(pc, val(a[2]))
        elif op in ("beqz", "bnez"):
            w = ((4 if op == "beqz" else 5) << 26) | (reg(a[0]) << 21) | branch(pc, val(a[1]))
        elif op in ("bgez", "bltz"):
            w = (1 << 26) | (reg(a[0]) << 21) | ((1 if op == "bgez" else 0) << 16) | branch(pc, val(a[1]))
        elif op in ("bgtz", "blez"):
            w = ((7 if op == "bgtz" else 6) << 26) | (reg(a[0]) << 21) | branch(pc, val(a[1]))
        elif op == "b":
            w = (4 << 26) | branch(pc, val(a[0]))
        elif op in ("j", "jal"):
            t = val(a[0])
            if (t ^ pc) & 0xF0000000 or t & 3:
                raise ValueError(f"salto invalido para 0x{t:08X}")
            w = ES.j_word(t, link=op == "jal")
        else:
            raise ValueError(f"instrucao nao suportada: {line}")
        words.append(w & 0xFFFFFFFF)
    return words, labels


# --- Rotinas (texto MIPS; comentarios: o que o EX2 faz no mesmo ponto) ---------------------------------------------
# decisao: depois da rotina original do Ryu (supers, contra-ataque, Hado, Shoryu, Tatsumaki), testa 236+K e 421+P
ASM_DECIDE = """
decide:                             # entrada 1 do overlay (a0 = lutador); a original do Ryu roda primeiro
    addiu sp, sp, -0x28
    sw    ra, 0x24(sp)
    sw    s0, 0x20(sp)
    jal   RYU_DECIDE
    move  s0, a0
    ori   v0, zero, 0xf             # bloco GROUND (236+K): contador +0x1364, prioridade 0xF (so vale com +0x70 & 2)
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, 0x1364
    lui   a2, %hi(CMD_236K)
    addiu a2, a2, %lo(CMD_236K)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, d_fake
    ori   v0, zero, 3
    lbu   v1, 0x1513(s0)            # no ar: descarta
    nop
    beq   v1, v0, d_fake
    move  a0, s0
    ori   a1, zero, 6               # permissao (limiar 6) para o estado 4
    jal   F_PERM
    ori   a2, zero, 4
    beqz  v0, d_fake
    nop
    jal   ball_slot                 # o mesmo teste de "bola livre" do Hadouken do Ryu (0x8004506C..0x80045154)
    move  a0, s0
    beqz  v0, d_fake
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, 4
    sb    v0, 0x1517(s0)
    lbu   v0, 0x18(sp)
    lw    v1, 0x68(s0)
    sb    v0, 0x1518(s0)
    lbu   v1, 0x1514(v1)            # ganho de barra +3 com a mesma guarda e o mesmo teto (0x96) do Hadouken do Ryu
    ori   v0, zero, 0xff
    beq   v1, v0, d_end
    nop
    lui   v0, 0x801d
    lhu   v0, 0x39c4(v0)
    nop
    beqz  v0, d_end
    nop
    lbu   v0, 0x1515(s0)
    nop
    addiu v0, v0, 3
    sb    v0, 0x1515(s0)
    lbu   v0, 0x1515(s0)
    nop
    sltiu v0, v0, 0x97
    bnez  v0, d_end
    ori   v0, zero, 0x96
    sb    v0, 0x1515(s0)
    j     d_end
    nop
d_fake:                             # bloco FAKE (421+P): contador +0x1368, prioridade 0x10, estado 9, sem ganho de barra
    ori   v0, zero, 0x10
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, 0x1368
    lui   a2, %hi(CMD_421P)
    addiu a2, a2, %lo(CMD_421P)
    jal   F_MATCH
    addiu a3, sp, 0x18
    andi  v0, v0, 0xffff
    beqz  v0, d_end
    ori   v0, zero, 3
    lbu   v1, 0x1513(s0)
    nop
    beq   v1, v0, d_end
    move  a0, s0
    ori   a1, zero, 6
    jal   F_PERM
    ori   a2, zero, 9
    beqz  v0, d_end
    move  a0, s0
    jal   F_SETMODE
    ori   a1, zero, 0x13
    ori   v0, zero, 9
    sb    v0, 0x1517(s0)
    lbu   v0, 0x18(sp)
    nop
    sb    v0, 0x1518(s0)
d_end:
    lw    ra, 0x24(sp)
    lw    s0, 0x20(sp)
    jr    ra
    addiu sp, sp, 0x28
"""

# a0 = lutador; v0 = objeto de bola que pode ser criado (0 = nao): o primeiro livre do lado (0x80123CA8), desde que o outro
# da dupla esteja parado, com o bit 7 de +3 ligado (a conta do Hadouken do Ryu: 0x80045068..0x80045154) ou NAO seja um Tiger
# Shot (linha de parametros +0x10B8 fora de LINES_SHOT: so o Tiger Cannon). No EX2 os dois convivem; dois Shots, nao.
ASM_BALL_SLOT = """
ball_slot:
    addiu sp, sp, -0x18
    sw    ra, 0x14(sp)
    sw    s0, 0x10(sp)
    move  s0, a0
    lhu   a0, 0x70(s0)
    nop
    jal   F_SLOT
    andi  a0, a0, 1
    beqz  v0, bs_end
    nop
    move  t2, v0
    lbu   v0, 0x10be(t2)
    lhu   a0, 0x70(s0)
    addiu v0, v0, 1
    andi  v0, v0, 1                 # indice do outro objeto da dupla
    sll   v1, v0, 4
    addu  v1, v1, v0
    sll   v1, v1, 2
    subu  v1, v1, v0
    sll   v1, v1, 4
    addu  v1, v1, v0
    sll   v1, v1, 2                 # indice * 0x10C4
    andi  a0, a0, 1
    sll   v0, a0, 4
    addu  v0, v0, a0
    sll   v0, v0, 2
    subu  v0, v0, a0
    sll   v0, v0, 4
    addu  v0, v0, a0
    sll   v0, v0, 3                 # lado * 0x2188
    addu  v1, v1, v0
    lui   at, 0x801e
    addiu at, at, -0xea8
    addu  at, at, v1
    lbu   v0, 0(at)
    nop
    beqz  v0, bs_ok                 # o outro esta parado
    nop
    lui   at, 0x801e
    addiu at, at, -0xea5
    addu  at, at, v1
    lbu   v0, 0(at)
    nop
    andi  v0, v0, 0x80
    bnez  v0, bs_ok                 # bit 7 ligado: o outro deixa (como no Ryu)
    nop
    lw    v0, 0x10b5(at)            # linha de parametros do outro (+0x10B8): so um Tiger Shot recusa o novo Shot;
    lui   a0, %hi(LINES_SHOT)       # o Tiger Cannon (linha propria, bloco dos supers) convive com ele, como no EX2
    addiu a0, a0, %lo(LINES_SHOT)
    subu  v0, v0, a0
    sltiu v0, v0, 24                # dentro das 3 linhas do Shot (8 bytes cada)
    bnez  v0, bs_none
    nop
bs_ok:
    j     bs_end
    move  v0, t2
bs_none:
    move  v0, zero
bs_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
"""

# EX2 0x800319E0(f, tabela, &indice): se tab[idx].limite < quadro, idx++; +0x2C = tab[idx].vel; +0x38 = 0
ASM_VSCRIPT = """
vscript:                            # EX2 0x800319E0 (campo do quadro +0x1E0 -> +0x1DA)
    lbu   a3, 0(a2)
    lh    v1, 0x1da(a0)
    sll   v0, a3, 3
    addu  v0, v0, a1
    lw    v0, 0(v0)
    nop
    slt   v0, v0, v1
    beqz  v0, vs_a
    addiu v0, a3, 1
    sb    v0, 0(a2)
vs_a:
    lbu   v0, 0(a2)
    nop
    sll   v0, v0, 3
    addu  v0, v0, a1
    lw    v0, 4(v0)
    sw    zero, 0x38(a0)
    jr    ra
    sw    v0, 0x2c(a0)
"""

ASM_THUNKS = """
thunk_hi:                           # estado 0 (236+P): tiro alto
    lui   t0, %hi(SCRATCH)
    addiu t0, t0, %lo(SCRATCH)
    sw    zero, SC_FLAG(t0)
    addiu t1, zero, ANIM_SHOT_HI
    j     shot
    sw    t1, SC_ANIM(t0)
thunk_lo:                           # estado 4 (236+K): tiro baixo
    lui   t0, %hi(SCRATCH)
    addiu t0, t0, %lo(SCRATCH)
    addiu t1, zero, 1
    sw    t1, SC_FLAG(t0)
    addiu t1, zero, ANIM_SHOT_LO
    j     shot
    sw    t1, SC_ANIM(t0)
"""

ASM_SHOT = """
shot:                               # EX2 0x8002EE80 (s1 = lutador, s2 = rascunho)
    addiu sp, sp, -0x20
    sw    s1, 0x14(sp)
    move  s1, a0
    sw    ra, 0x18(sp)
    sw    s0, 0x10(sp)
    sw    s2, 0x1c(sp)
    lui   s2, %hi(SCRATCH)
    addiu s2, s2, %lo(SCRATCH)
    lbu   v1, 5(s1)                 # subestado
    nop
    sltiu v0, v1, 6
    beqz  v0, sh_def
    nop
    beqz  v1, sh_s0
    addiu v0, zero, 1
    beq   v1, v0, sh_s1
    addiu v0, zero, 2
    beq   v1, v0, sh_s2
    addiu v0, zero, 3
    beq   v1, v0, sh_s3
    addiu v0, zero, 4
    beq   v1, v0, sh_s4
    nop
    j     sh_s5
    nop
sh_s0:                              # subestado 0: postura (0 alto, 1 baixo), vira, anima, soltura da bola so em +0x139C
    lbu   v0, 5(s1)
    lbu   v1, SC_FLAG(s2)
    sw    zero, SC_BALL(s2)         # (novo) ainda sem bola
    addiu v0, v0, 1
    sb    v1, 0x1513(s1)
    andi  v1, v1, 0xff
    sb    v0, 5(s1)
    addiu v0, zero, 3
    beq   v1, v0, sh_s0b
    move  a0, s1
    jal   F_TURN
    addiu a1, zero, 0x800
    lhu   v1, 0x70(s1)
    nop
    andi  v0, v1, 0x80
    bnez  v0, sh_s0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
sh_s0a:
    sh    v0, 0x70(s1)
    move  a0, s1
sh_s0b:
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s1)
    lhu   v0, 0x70(s1)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s1)
    move  a0, s1
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    lw    a1, SC_ANIM(s2)
    sh    v0, 0x12(s1)
    lhu   v0, 8(v1)
    lbu   v1, 0x1518(s1)
    sw    zero, 0x13a0(s1)          # EX2 +0x1700: sinal de soltar (a bola do alpha le +0x13A0 do dono)
    sh    v0, 0x1a(s1)
    lui   v0, %hi(REL_FRAME)
    addiu v0, v0, %lo(REL_FRAME)
    addu  v1, v1, v0
    lbu   v0, 0(v1)
    move  a0, s1
    jal   F_ANIM
    sw    v0, 0x139c(s1)            # EX2 +0x1704: quadro de soltura (0x17, 0x18, 0x19)
sh_s1:                              # subestado 1: no quadro 6 cria a bola
    jal   F_ADV
    move  a0, s1
    lh    v0, 0x1da(s1)
    nop
    slti  v0, v0, 6
    bnez  v0, sh_end
    nop
    lbu   v0, 5(s1)
    nop
    addiu v0, v0, 1
    sb    v0, 5(s1)
    jal   ball_slot                 # (alpha) objeto livre do lado, como o Hadouken do Ryu
    move  a0, s1
    beqz  v0, sh_end
    move  s0, v0
    lbu   v0, SC_FLAG(s2)           # altura: halfword 0x80044654 do overlay do lado (lido no lancamento da bola)
    ori   v1, zero, HEIGHT_LOW
    bnez  v0, sh_h
    nop
    addiu v1, zero, HEIGHT_HIGH
sh_h:
    lui   a0, %hi(HEIGHT_HW)
    addiu a0, a0, %lo(HEIGHT_HW)
    sh    v1, 0(a0)
    move  a0, s0
    move  a1, s1
    move  a2, zero
    jal   F_NEWOBJ                  # EX2 0x8019AED4(slot, f, tipo 0x20, forca) -> alpha 0x8014E3C4 (tipo 0)
    lbu   a3, 0x1518(s1)
    sb    zero, 3(s0)               # linha de sprite 0, como o Hadouken
    lbu   v0, 0x1518(s1)
    lui   v1, %hi(LINES_SHOT)
    addiu v1, v1, %lo(LINES_SHOT)
    sll   v0, v0, 3
    addu  v1, v1, v0
    sw    v1, 0x10b8(s0)            # linha propria do Sagat: velocidade 224/320/384 e registro 0x1A..0x1C
    lbu   v0, SC_FLAG(s2)           # (novo) a bola nasce na altura do lancamento: +0xAE (desenho) e +0x16 (y)
    addiu a0, zero, DRAW_HIGH
    beqz  v0, sh_born
    nop
    addiu a0, zero, DRAW_LOW
sh_born:
    sh    a0, 0xae(s0)              # a bola nao regrava +0xAE (troca 0x8004B5F0) nem o y na espera (troca 0x8004B798)
    lui   a1, %hi(HEIGHT_HW)
    addiu a1, a1, %lo(HEIGHT_HW)
    lh    a1, 0(a1)
    lhu   v0, 0x16(s1)
    nop
    addu  v0, v0, a1
    addiu v0, v0, -0x130            # y do dono - 0x130 + u16: o mesmo valor que o lancamento grava (colisao)
    sh    v0, 0x16(s0)
    sw    s0, SC_BALL(s2)
    lbu   v0, SC_FLAG(s2)           # (novo) esfera de choque bola x bola do EX2 (+0xD0, +0xD4): dy e raio, lidos pelo gancho
    addiu v1, zero, SHOCK_DY_HIGH   # do plugin em torno da colisao entre bolas (0x80122900); a bola alta fica 0x20 mais baixa
    beqz  v0, sh_k
    nop
    move  v1, zero                  # baixa: o choque no mesmo y do corpo
sh_k:
    sb    v1, 0x10c2(s0)
    addiu v0, zero, SHOCK_R_SHOT
    sb    v0, 0x10c3(s0)
    j     sh_end
    nop
sh_s2:                              # subestado 2: voz no quadro 0xA, sinal de soltura a partir do 0xC
    lh    v1, 0x1da(s1)
    addiu v0, zero, 0xa
    bne   v1, v0, sh_2a
    addiu a2, zero, VOICE_SHOT
    move  a3, zero
    lhu   a1, 0x70(s1)
    lbu   a0, 2(s1)
    jal   F_VOICE
    andi  a1, a1, 1
sh_2a:
    lh    v0, 0x1da(s1)
    nop
    slti  v0, v0, 0xc
    bnez  v0, sh_s3
    addiu v1, zero, 1
    lbu   v0, 5(s1)
    sw    v1, 0x13a0(s1)
    addu  v0, v0, v1
    sb    v0, 5(s1)
sh_s3:                              # subestado 3 (e continuacao do 2): o desenho da bola vai ao punho (+0xAE = DRAW_*)
    lw    v0, SC_BALL(s2)
    nop
    beqz  v0, sh_3a
    nop
    lbu   v1, SC_FLAG(s2)
    addiu a0, zero, DRAW_HIGH
    beqz  v1, sh_3d
    nop
    addiu a0, zero, DRAW_LOW
sh_3d:
    sh    a0, 0xae(v0)
sh_3a:
    lh    v0, 0x1da(s1)
    nop
    slti  v0, v0, 0xd
    bnez  v0, sh_s4
    nop
    lbu   v0, 5(s1)                 # (o som 0x2A do EX2 nao tem equivalente: so avanca o subestado)
    nop
    addiu v0, v0, 1
    sb    v0, 5(s1)
sh_s4:
    lw    v0, SC_BALL(s2)
    nop
    beqz  v0, sh_4a
    nop
    lbu   v1, SC_FLAG(s2)
    addiu a0, zero, DRAW_HIGH
    beqz  v1, sh_4d
    nop
    addiu a0, zero, DRAW_LOW
sh_4d:
    sh    a0, 0xae(v0)
sh_4a:
    lh    v1, 0x1da(s1)
    addiu v0, zero, 0x14
    bne   v1, v0, sh_s5b
    nop
    lbu   v0, 5(s1)                 # quadro 0x14: uma parada de um quadro
    nop
    addiu v0, v0, 1
    j     sh_end
    sb    v0, 5(s1)
sh_s5:
    lh    v1, 0x1da(s1)
sh_s5b:
    lw    v0, 0x139c(s1)            # quadro de soltura passou: recomeca a animacao no quadro 0x1B
    nop
    slt   v0, v0, v1
    beqz  v0, sh_def
    move  a0, s1
    addiu a2, zero, 0x1b
    lbu   v0, 5(s1)
    lw    a1, SC_ANIM(s2)
    addiu v0, v0, 1
    jal   F_ANIMAT
    sb    v0, 5(s1)
sh_def:
    jal   F_ADV
    move  a0, s1
    lbu   v0, 0x1d5(s1)
    nop
    andi  v0, v0, 1
    beqz  v0, sh_end
    nop
    jal   F_POSTURE
    move  a0, s1
sh_end:
    lw    ra, 0x18(sp)
    lw    s2, 0x1c(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20
"""

ASM_BLOW = """
blow:                               # EX2 0x8002F0EC (s0 = lutador, s1 = rascunho)
    addiu sp, sp, -0x20
    sw    s0, 0x10(sp)
    move  s0, a0
    sw    ra, 0x18(sp)
    sw    s1, 0x14(sp)
    lui   s1, %hi(SCRATCH)
    addiu s1, s1, %lo(SCRATCH)
    lbu   v1, 5(s0)                 # subestado
    nop
    sltiu v0, v1, 5
    beqz  v0, bl_def
    nop
    beqz  v1, bl_s0
    addiu v0, zero, 1
    beq   v1, v0, bl_s1
    addiu v0, zero, 2
    beq   v1, v0, bl_s2
    addiu v0, zero, 3
    beq   v1, v0, bl_s3
    nop
    j     bl_def
    nop
bl_s0:                              # subestado 0: anima (id por forca), voz
    move  a0, s0
    lbu   v0, 5(s0)
    addiu a1, zero, 0x800
    sw    zero, SC_A(s1)
    sb    zero, 0x1513(s0)
    addiu v0, v0, 1
    jal   F_TURN
    sb    v0, 5(s0)
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, bl_0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
bl_0a:
    sh    v0, 0x70(s0)
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    sh    v0, 0x70(s0)
    ori   v0, zero, 0xe             # +0x151A/+0x151C: a constante do Shoryu do alpha (EX2: 9)
    sb    v0, 0x151c(s0)
    move  a0, s0
    jal   F_ZERO
    sb    v0, 0x151a(s0)
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    lbu   a1, 0x1518(s0)
    move  a0, s0
    sh    v0, 0x12(s0)
    lhu   v0, 8(v1)
    sll   a1, a1, 1
    lui   at, %hi(BLOW_ID)
    addiu at, at, %lo(BLOW_ID)
    addu  a1, a1, at
    lhu   a1, 0(a1)                 # EX2: 0x31D + forca; aqui o id do apelido de cada forca
    sh    v0, 0x1a(s0)
    sw    a1, SC_ANIM(s1)
    jal   F_ANIM
    nop
    addiu a2, zero, VOICE_BLOW
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
bl_s1:                              # subestado 1: vira para o adversario, desliza ate o quadro 0xB, depois salta
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    move  a0, s0
    lui   a1, %hi(SLIDE_BLOW)
    addiu a1, a1, %lo(SLIDE_BLOW)
    jal   F_SCRIPT
    addiu a2, s1, SC_A
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0xb
    bnez  v0, bl_end
    addiu v1, zero, 3
    lbu   v0, 5(s0)
    lui   a0, %hi(ROW_BLOW)
    addiu v0, v0, 1
    sb    v0, 5(s0)
    lbu   v0, 0x1518(s0)
    addiu a0, a0, %lo(ROW_BLOW)
    sb    v1, 0x1513(s0)
    sll   v0, v0, 4
    addu  v0, v0, a0
    lw    v1, 0(v0)
    lbu   v0, 0x1518(s0)
    nop
    sll   v0, v0, 4
    addu  v0, v0, a0
    sw    v1, 0x40(s0)
    lw    v0, 4(v0)
    lbu   v1, 0x1518(s0)
    negu  v0, v0
    sll   v1, v1, 4
    addu  v1, v1, a0
    sw    v0, 0x44(s0)
    lbu   v0, 0x1518(s0)
    lw    v1, 8(v1)
    sll   v0, v0, 4
    addu  v0, v0, a0
    sw    v1, 0x2c(s0)
    lw    v0, 0xc(v0)
    move  a0, s0
    negu  v0, v0
    jal   F_VEL
    sw    v0, 0x38(s0)
    j     bl_end                    # (a escala de tempo +0x15C2 do EX2 e sempre 100 nos especiais: sem equivalente)
    nop
bl_s2:                              # subestado 2: subida; no quadro 0x10 da forca forte, troca para a cambalhota
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_INTEG
    move  a0, s0
    jal   F_CLAMP
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x10
    bne   v1, v0, bl_2a
    addiu v0, zero, ANIM_BLOW_H
    lw    v1, SC_ANIM(s1)
    nop
    bne   v1, v0, bl_2a
    addiu v0, zero, ANIM_BLOW_S
    sw    v0, SC_ANIM(s1)
    move  a0, s0
    move  a1, v0
    jal   F_ANIMAT
    addiu a2, zero, 0x10
bl_2a:
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0x25
    beqz  v0, bl_2b
    nop
    jal   F_ADV
    move  a0, s0
bl_2b:
    lh    v0, 0x2e(s0)              # apice: vy inteiro < 0
    nop
    bgez  v0, bl_end
    addiu a2, zero, 0x26
    move  a0, s0
    lbu   v0, 5(s0)
    lw    a1, SC_ANIM(s1)
    addiu v0, v0, 1
    jal   F_ANIMAT
    sb    v0, 5(s0)
    j     bl_end
    nop
bl_s3:                              # subestado 3: descida ate o pouso
    jal   F_INTEG
    move  a0, s0
    jal   F_CLAMP
    move  a0, s0
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 0x3e
    beqz  v0, bl_3a
    nop
    jal   F_ADV
    move  a0, s0
bl_3a:
    jal   F_LAND
    move  a0, s0
    beqz  v0, bl_end
    nop
    lbu   v0, 5(s0)
    move  a0, s0
    addiu v0, v0, 1
    jal   F_ZERO
    sb    v0, 5(s0)
    move  a0, s0
    lw    a1, SC_ANIM(s1)
    jal   F_ANIMAT
    addiu a2, zero, 0x40
    j     bl_end
    nop
bl_def:                             # subestado 4: termina a animacao e volta a postura
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, bl_end
    nop
    jal   F_POSTURE
    move  a0, s0
bl_end:
    lw    ra, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20
"""

ASM_CRUSH = """
crush:                              # EX2 0x8002F40C (s0 = lutador, s1 = rascunho)
    addiu sp, sp, -0x20
    sw    s0, 0x10(sp)
    move  s0, a0
    sw    ra, 0x18(sp)
    sw    s1, 0x14(sp)
    lui   s1, %hi(SCRATCH)
    addiu s1, s1, %lo(SCRATCH)
    lbu   v1, 5(s0)                 # subestado
    addiu a2, zero, 1
    beq   v1, a2, cr_s1
    slti  v0, v1, 2
    beqz  v0, cr_ge2
    addiu v0, zero, 2
    beqz  v1, cr_s0
    move  a0, s0
    j     cr_def
    nop
cr_ge2:
    beq   v1, v0, cr_s2
    move  a0, s0
    j     cr_def
    nop
cr_s0:                              # subestado 0: anima, pausa no quadro 0x18 (0, 1 ou 2 voltas), voz
    addiu a1, zero, 0x800
    sb    a2, 5(s0)
    sw    zero, SC_B(s1)
    sw    zero, SC_A(s1)
    jal   F_TURN
    sb    zero, 0x1513(s0)
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, cr_0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
cr_0a:
    sh    v0, 0x70(s0)
    move  a0, s0
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s0)
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    nop
    sh    v0, 0x12(s0)
    lhu   v1, 8(v1)
    addiu a1, zero, ANIM_CRUSH      # EX2: 0x320 + forca (as tres sao a mesma animacao)
    sw    a1, SC_ANIM(s1)
    lui   v0, %hi(PAUSE)
    sh    v1, 0x1a(s0)
    lbu   v1, 0x1518(s0)
    addiu v0, v0, %lo(PAUSE)
    addu  v1, v1, v0
    lbu   v0, 0(v1)
    move  a0, s0
    jal   F_ANIM
    sw    v0, SC_FLAG(s1)
    addiu a2, zero, VOICE_CRUSH
    move  a3, zero
    lhu   a1, 0x70(s0)
    lbu   a0, 2(s0)
    jal   F_VOICE
    andi  a1, a1, 1
cr_s1:                              # subestado 1: roteiros (vertical e horizontal) ate o quadro 3, depois a velocidade da forca
    move  a0, s0
    jal   F_FACE
    addiu a1, zero, 0x80
    move  a0, s0
    lui   a1, %hi(Y_CRUSH)
    addiu a1, a1, %lo(Y_CRUSH)
    jal   vscript
    addiu a2, s1, SC_A
    move  a0, s0
    lui   a1, %hi(X_CRUSH)
    addiu a1, a1, %lo(X_CRUSH)
    jal   F_SCRIPT
    addiu a2, s1, SC_B
    lh    v1, 0x1da(s0)
    addiu v0, zero, 1
    bne   v1, v0, cr_1a
    addiu v0, zero, 3
    sb    v0, 0x1513(s0)
cr_1a:
    lh    v0, 0x1da(s0)
    nop
    slti  v0, v0, 3
    bnez  v0, cr_end
    lui   v1, %hi(ROW_CRUSH)
    lbu   v0, 5(s0)
    nop
    addiu v0, v0, 1
    sb    v0, 5(s0)
    lbu   v0, 0x1518(s0)
    addiu v1, v1, %lo(ROW_CRUSH)
    sll   v0, v0, 4
    addu  v0, v0, v1
    lw    a0, 0(v0)
    lbu   v0, 0x1518(s0)
    nop
    sll   v0, v0, 4
    addu  v0, v0, v1
    sw    a0, 0x40(s0)
    lw    v0, 4(v0)
    move  a0, s0
    negu  v0, v0
    jal   F_VEL
    sw    v0, 0x44(a0)
    j     cr_end
    nop
cr_s2:                              # subestado 2: voo; no quadro 0x15 pousa (+0x14 = 0)
    jal   F_FACE
    addiu a1, zero, 0x80
    jal   F_ADV
    move  a0, s0
    move  a0, s0
    lui   a1, %hi(Y_CRUSH)
    addiu a1, a1, %lo(Y_CRUSH)
    jal   vscript
    addiu a2, s1, SC_A
    jal   F_INTEG
    move  a0, s0
    jal   F_CLAMP
    move  a0, s0
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x15
    bne   v1, v0, cr_end
    nop
    lbu   v0, 5(s0)
    move  a0, s0
    sb    zero, 0x1513(s0)
    addiu v0, v0, 1
    jal   F_ZERO
    sb    v0, 5(s0)
    j     cr_end
    sw    zero, 0x14(s0)
cr_def:                             # subestado 3 em diante: pausa no quadro 0x18, termina a animacao, volta a postura
    lh    v1, 0x1da(s0)
    addiu v0, zero, 0x18
    bne   v1, v0, cr_d2
    nop
    lw    v0, SC_FLAG(s1)
    nop
    beqz  v0, cr_d2
    addiu v0, v0, -1
    j     cr_end
    sw    v0, SC_FLAG(s1)
cr_d2:
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, cr_end
    nop
    jal   F_POSTURE
    move  a0, s0
cr_end:
    lw    ra, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20
"""

ASM_FAKE = """
fake:                               # EX2 0x80030C64 (s0 = lutador)
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    move  s0, a0
    sw    ra, 0x14(sp)
    lbu   v1, 5(s0)
    nop
    beqz  v1, fk_s0
    addiu v0, zero, 1
    beq   v1, v0, fk_s1
    nop
    j     fk_def
    nop
fk_s0:                              # subestado 0: anima
    move  a0, s0
    addiu a1, zero, 0x800
    sb    v0, 5(s0)
    jal   F_TURN
    sb    zero, 0x1513(s0)
    lhu   v1, 0x70(s0)
    nop
    andi  v0, v1, 0x80
    bnez  v0, fk_0a
    ori   v0, v1, 4
    addiu v0, zero, -5
    and   v0, v1, v0
fk_0a:
    sh    v0, 0x70(s0)
    move  a0, s0
    addiu v0, zero, 0xff
    sb    v0, 0x1519(s0)
    lhu   v0, 0x70(s0)
    addiu v1, zero, -0x19
    and   v0, v0, v1
    jal   F_ZERO
    sh    v0, 0x70(s0)
    move  a0, s0
    jal   F_POS
    lui   a1, 0x1f80
    lui   v1, 0x1f80
    lhu   v0, 0(v1)
    move  a0, s0
    sh    v0, 0x12(s0)
    lhu   v0, 8(v1)
    addiu a1, zero, ANIM_FAKE
    jal   F_ANIM
    sh    v0, 0x1a(s0)
fk_s1:                              # subestado 1: voz no quadro 5
    lh    v1, 0x1da(s0)
    addiu v0, zero, 5
    bne   v1, v0, fk_def
    addiu a2, zero, VOICE_FAKE
    move  a3, zero
    lbu   a0, 2(s0)
    lhu   a1, 0x70(s0)
    lbu   v0, 5(s0)
    andi  a1, a1, 1
    addiu v0, v0, 1
    jal   F_VOICE
    sb    v0, 5(s0)
fk_def:
    jal   F_ADV
    move  a0, s0
    lbu   v0, 0x1d5(s0)
    nop
    andi  v0, v0, 1
    beqz  v0, fk_end
    nop
    jal   F_POSTURE
    move  a0, s0
fk_end:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18
"""

# rasteira forte sem cancelamento (entrada 11 do despacho do modo 0x12; a0 = lutador, a mesma chamada da rotina generica)
ASM_CRHK = """
crhk:
    lhu   v0, 0x1d6(a0)             # id da animacao em curso
    ori   at, zero, CRHK_ANIM
    lbu   v1, 0x1521(a0)            # contador da janela de cancelamento (so e lido apos o atraso de carga abaixo)
    bne   v0, at, ch_end
    nop
    ori   v1, v1, 0x7f              # (+0x1521 & 0x7F) = 0x7F: a permissao (limiar 6 ou 0xF) nega especiais e supers
    sb    v1, 0x1521(a0)
ch_end:
    j     GENERIC_HANDLER
    nop
"""

ASM_CODE = (ASM_DECIDE + ASM_BALL_SLOT + ASM_VSCRIPT + ASM_THUNKS + ASM_SHOT + ASM_BLOW + ASM_CRUSH + ASM_FAKE
            + ASM_CRHK)


class SpecialError(ValueError):
    pass


def pack_rows(rows):
    return b"".join(struct.pack("<4i", *r) for r in rows)


def pack_pairs16(pairs):
    return b"".join(struct.pack("<hh", a, b) for a, b in pairs)


def pack_pairs32(pairs):
    return b"".join(struct.pack("<ii", a, b) for a, b in pairs)


def pack_lines(lines):
    return b"".join(struct.pack("<IHBB", *x) for x in lines)


def special_inputs(ryu_pac, sag_pac):
    """({nome: id servido}, [slot dos registros 0x30..0x35 e 0x52..0x54]) calculados pelo mesmo codigo do conversor."""
    import ex2_anims as A
    import ex2_hits as H
    key = (0x16, 0x0C)
    mapping = A.MAPPINGS[key]
    _sec0, _poses, redirects, info = A.build_bank(ryu_pac, sag_pac, mapping, A.SPLITS.get(key), A.EXTRA_ALIASES.get(key))
    _s6, _s7, hit = H.build_hits(ryu_pac, sag_pac, mapping, info, redirects)
    served = {int(k, 16): int(v, 16) for k, v in info["servido"].items()}
    extras = {int(v, 16): int(k, 16) for k, v in info["extras"].items()}      # id do EX2 -> id novo
    ids = {name: served[ex2] for name, ex2 in SPECIAL_EX2_ANIMS}
    ids.update({name: extras[ex2] for name, ex2 in SPECIAL_EX2_EXTRAS})
    return ids, [hit["mapa_registros"][r] for r in SPECIAL_EX2_RECS]


def fist_y(bones, anim, frame):
    """y do mundo (negativo para cima, relativo ao y do dono) dos ossos das maos no quadro `frame` de uma animacao sem
    interpolacao: a mesma conta do Model View 2 (Rz*Ry*Rx por osso, raiz = posicao + raiz acumuladas)."""
    import ex2_to_alpha as XA
    fr = anim["frames"]
    if anim["interp"] or not 0 <= frame < len(fr):
        raise SpecialError("animacao com interpolacao ou quadro fora dela")
    root = [sum(f["pos"][k] + f["root"][k] for f in fr[:frame + 1]) for k in range(3)]
    mats = []
    for i, b in enumerate(bones):
        rot = fr[frame]["rot"][3 * i:3 * i + 3] if i < F.ANIM_BONES else [0, 0, 0]
        m = XA.bone_matrix(*rot, root if i == 0 else b["offset"])
        mats.append(XA.mul(mats[b["parent"]], m) if i else m)
    return [mats[k][1][3] for k in FIST_BONES]


def fist_heights(files):
    """{"ryu": [y das maos no quadro de soltura do Hadouken], "high"/"low": [... do Tiger Shot / Ground Tiger Shot do
    EX2 no quadro de soltura]}. O esqueleto e o do jogo de cada lado; as poses sao as dos PAC (as do Sagat sao as que o
    conversor grava nas ids 0x345/0x346)."""
    import ex2_formats as X

    def get(anims, i):
        a = next(x for x in anims if x["id"] == i)
        return next(x for x in anims if x["id"] == a["same"]) if a["same"] is not None else a
    ryu, sag = F.decode_anims(files["ryu_pac"]), X.decode_anims(files["sag_pac"])
    bones_r, bones_s = F.decode_skeleton(files["exe_a"], 0x0C), X.decode_skeleton(files["exe_e"], 0x16)
    return {"ryu": fist_y(bones_r, get(ryu, 0x301), RELEASE_FRAME["ryu"]),
            "high": fist_y(bones_s, get(sag, 0x317), RELEASE_FRAME["sagat"]),
            "low": fist_y(bones_s, get(sag, 0x31A), RELEASE_FRAME["sagat"])}


class Recipe:
    """Palavras novas de um lado: bloco contiguo a partir de AREA (+0x49A00 no lado 2), trocas e guardas."""

    def __init__(self, side, ids):
        self.side = side
        self.d = SIDE_DELTA * side
        self.base = AREA + self.d
        self.ids = dict(ids)
        self._build()

    def syms(self):
        s = {k: v for k, v in globals().items() if k.startswith("F_") and isinstance(v, int)}
        s.update(self.ids)
        s.update(VOICES)
        s.update(BALL_HEIGHT)
        s.update(DRAW_OFFSET)
        s.update(SHOCK)
        s.update(SCRATCH_FIELDS)
        s.update({k: self.base + v for k, v in OFF.items()})
        s["BLOW_ID"] = self.base + OFF["BLOW_ID"]
        s["HEIGHT_HW"] = HEIGHT_HW + self.d
        s["RYU_DECIDE"] = RYU_DECIDE + self.d
        s["GENERIC_HANDLER"] = GENERIC_HANDLER + self.d
        s["CRHK_ANIM"] = CRHK_ANIM
        return s

    def _build(self):
        syms = self.syms()
        data = bytearray(DATA_BYTES)

        def put(name, blob):
            data[OFF[name]:OFF[name] + len(blob)] = blob

        put("LINES_SHOT", pack_lines(LINES_SHOT))
        put("ROW_BLOW", pack_rows(ROW_BLOW))
        put("ROW_CRUSH", pack_rows(ROW_CRUSH))
        put("SLIDE_BLOW", pack_pairs16(SLIDE_BLOW))
        put("X_CRUSH", pack_pairs16(X_CRUSH))
        put("Y_CRUSH", pack_pairs32(Y_CRUSH))
        put("REL_FRAME", bytes(REL_FRAME))
        put("PAUSE", bytes(PAUSE))
        put("BLOW_ID", struct.pack("<3H", self.ids["ANIM_BLOW_L"], self.ids["ANIM_BLOW_M"], self.ids["ANIM_BLOW_H"]))
        put("CMD_236K", struct.pack("<3I", *CMD_236K))
        put("CMD_421P", struct.pack("<3I", *CMD_421P))
        code_base = self.base + DATA_BYTES
        code, self.labels = asm(ASM_CODE, code_base, syms)
        self.words = list(struct.unpack(f"<{DATA_BYTES // 4}I", bytes(data))) + code
        self.end = self.base + 4 * len(self.words)
        order = list(ROUTINES) + ["__end"]
        self.labels["__end"] = self.end
        self.ranges = {n: (self.labels[n], self.labels[order[i + 1]]) for i, n in enumerate(ROUTINES)}
        d = self.d
        L = self.labels
        # trocas: (endereco, palavra nova, palavra original); ordem de gravacao: tabelas, despacho, entrada 1 por ultimo
        self.patches = [(a + d, new, old) for a, (new, old) in sorted(TATSU_NEW.items())]
        self.patches.append((STATE8_NEW[0] + d, STATE8_NEW[1], STATE8_NEW[2]))
        # Sempuu-Kyaku: o estado 0x12 do modo 0x12 vira copia do estado 4 (rotina e ponteiro de overlay: +delta)
        self.patches.append((SEMPU_HANDLER + d, SEMPU_NEW[0] + d, SEMPU_OLD[0] + d))
        self.patches.append((SEMPU_ANIM + d, SEMPU_NEW[1], SEMPU_OLD[1]))
        self.patches.append((SEMPU_ROW + d, SEMPU_NEW[2], SEMPU_OLD[2]))
        # a bola do Tiger Shot nao muda de altura entre a criacao, a espera e o lancamento (so nop; valem so para a bola)
        self.patches.append((HOLD_Y_STORE + d, 0, HOLD_Y_OLD))
        self.patches.append((LAUNCH_AE_STORE + d, 0, LAUNCH_AE_OLD))
        # rasteira forte: entrada 11 do modo 0x12 -> `crhk` (antes do despacho dos especiais)
        self.patches.append((CRHK_ENTRY + d, L["crhk"], GENERIC_HANDLER + d))
        for name, state in NEW_STATES.items():
            self.patches.append((DISPATCH + d + 4 * state, L[name], DISPATCH_OLD[state] + d))
        self.patches.append((ENTRY1 + d, L["decide"], RYU_DECIDE + d))
        # guardas so de leitura: (endereco, palavra esperada)
        self.guards = [(TATSU_TABLE + d, 0x00030000), (STATE8_TABLE + d, 0x00010000), (RYU_DECIDE + d, RYU_DECIDE_FIRST)]
        self.guards += [(a + d, w) for a, w in SEMPU_CODE]          # a troca 4 -> 0x12 e a do codigo do Ryu
        # o estado 4 (de onde a copia vem): rotina, anim 0x31B (com a 0x31C do estado 5 na metade alta) e linha
        self.guards += [(HANDLER_TABLE + 4 * NORMAL_MK_STATE + d, SEMPU_NEW[0] + d),
                        (ANIM_TABLE + 2 * NORMAL_MK_STATE + d, 0x031C0000 | SEMPU_NEW[1]),
                        (ROW_TABLE + 4 * NORMAL_MK_STATE + d, SEMPU_NEW[2])]
        for base_t, ws in (HADO_TABLE, SHORYU_TABLE):
            self.guards += [(base_t + d + 4 * k, w) for k, w in enumerate(ws)]

    def routine_words(self, name):
        a, b = self.ranges[name]
        return self.words[(a - self.base) // 4:(b - self.base) // 4]

    def apply(self, mem):
        """Mesma ordem do plugin: bloco novo, depois as trocas (cada uma com guarda), dispatch e entrada 1 por ultimo."""
        for addr, want in self.guards:
            if mem.r32(addr) != want:
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{mem.r32(addr):08X}, esperado 0x{want:08X}")
        for addr, new, old in self.patches:
            if mem.r32(addr) not in (old, new):
                raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{mem.r32(addr):08X}, esperado 0x{old:08X}")
        for k, w in enumerate(self.words):
            mem.w32(self.base + 4 * k, w)
        for addr, new, _old in self.patches:
            mem.w32(addr, new)


# --- Conferencias estaticas ---------------------------------------------------------------------------------------------
def branch_target(w, pc):
    op = w >> 26
    if op in (1, 4, 5, 6, 7):
        off = w & 0xFFFF
        off = off - 0x10000 if off & 0x8000 else off
        return pc + 4 + (off << 2)
    if op in (2, 3):
        return (pc & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
    return None


def is_branch(w):
    op = w >> 26
    return op in (1, 2, 3, 4, 5, 6, 7) or (op == 0 and (w & 63) in (8, 9))


def routine_problems(rec, name, local=None, targets=(), vector=None, thunk_to=None):
    """Conferencias de uma rotina: alvos, atraso de carga, atraso de desvio, registradores salvos, quadro de pilha, vetor.
    Os parametros opcionais deixam outra receita (sagat_super_recipe.py) reaproveitar a conferencia: `local` = enderecos
    de sub-rotinas proprias (padrao: LOCAL_JAL desta receita), `targets` = chamadas a mais ao executavel, `vector` =
    {rotina: deslocamentos do vetor do motor permitidos} (padrao: ALLOWED_VECTOR), `thunk_to` = destino do `j` dos thunks."""
    out = []
    start, end = rec.ranges[name]
    words = rec.routine_words(name)
    n = len(words)
    local = {rec.labels[x] for x in LOCAL_JAL} if local is None else set(local)
    allowed_vector = ALLOWED_VECTOR if vector is None else vector
    thunk_to = rec.labels.get("shot") if thunk_to is None else thunk_to
    exe_targets = EXE_TARGETS | set(targets)
    ryu = RYU_DECIDE + rec.d
    for k, w in enumerate(words):
        pc = start + 4 * k
        op = w >> 26
        t = branch_target(w, pc)
        if op == 3:
            if t not in exe_targets and t not in local and t != ryu:
                out.append(f"{name}: jal para 0x{t:08X} desconhecido em 0x{pc:08X}")
        elif op == 2:
            ok = (start <= t < end or (name.startswith("thunk") and t == thunk_to)
                  or (name == "crhk" and t == GENERIC_HANDLER + rec.d))
            if not ok:
                out.append(f"{name}: j para 0x{t:08X} fora da rotina em 0x{pc:08X}")
        elif t is not None and not start <= t < end:
            out.append(f"{name}: desvio para fora da rotina em 0x{pc:08X}")
        if is_branch(w):
            if k + 1 >= n:
                out.append(f"{name}: desvio sem atraso em 0x{pc:08X}")
            elif is_branch(words[k + 1]):
                out.append(f"{name}: desvio dentro do atraso de desvio em 0x{pc:08X}")
        if k + 1 < n:
            _r, load = TR.regs_read(w)
            nxt, _ = TR.regs_read(words[k + 1])
            if load is not None and load in nxt:
                out.append(f"{name}: atraso de carga em 0x{pc:08X}")
        # acesso ao vetor do motor (+0x1370..+0x13BC): so as duas posicoes do Hadouken, e so no Tiger Shot
        if op in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 9):
            off = w & 0xFFFF
            if VECTOR_RANGE[0] <= off < VECTOR_RANGE[1] and off not in allowed_vector.get(name, ()):
                out.append(f"{name}: acesso a +0x{off:X} (vetor do motor) em 0x{pc:08X}")
    if name in ("thunk_hi", "thunk_lo", "crhk"):
        if words[-2] >> 26 != 2:
            out.append(f"{name}: nao termina em j")
        return out
    if words[-2] != 0x03E00008:
        out.append(f"{name}: epilogo sem jr ra")
    frames = [w for w in words if w >> 26 == 9 and (w >> 16) & 31 == 29 and (w >> 21) & 31 == 29]
    callee = set(range(16, 24)) | {30, 31}
    saved = {(w >> 16) & 31 for w in words if w >> 26 == 0x2B and (w >> 21) & 31 == 29 and (w >> 16) & 31 in callee}
    restored = {(w >> 16) & 31 for w in words if w >> 26 == 0x23 and (w >> 21) & 31 == 29 and (w >> 16) & 31 in callee}
    if not frames:                                       # folha sem quadro: nao pode tocar em pilha nem registradores salvos
        if saved or restored or any((((w >> 21) & 31 in range(16, 24)) or ((w >> 16) & 31 in range(16, 24)))
                                    for w in words if w >> 26 not in (2, 3, 15)):
            out.append(f"{name}: rotina folha usa pilha ou registradores salvos")
        return out
    if len(frames) != 2 or sum(((w & 0xFFFF) ^ 0x8000) - 0x8000 for w in frames) != 0:
        out.append(f"{name}: quadro de pilha nao fecha")
    size = -(((frames[0] & 0xFFFF) ^ 0x8000) - 0x8000)
    if saved != restored:
        out.append(f"{name}: registradores salvos {sorted(saved)} diferentes dos restaurados {sorted(restored)}")
    slots = [w & 0xFFFF for w in words if w >> 26 == 0x2B and (w >> 21) & 31 == 29 and (w >> 16) & 31 in callee]
    if len(set(slots)) != len(slots) or any(o >= size for o in slots) or size % 8:
        out.append(f"{name}: posicoes de salvamento repetidas ou fora do quadro")
    used = set()
    for w in words:
        op = w >> 26
        if op in (2, 3):
            continue
        if op == 15:
            used.add((w >> 16) & 31)
            continue
        used |= {(w >> 21) & 31, (w >> 16) & 31}
        if op == 0:
            used.add((w >> 11) & 31)
    extra = {r for r in used if (16 <= r <= 23 or r == 30) and r not in saved}
    if extra:
        out.append(f"{name}: usa registradores salvos sem guarda: {sorted(extra)}")
    return out


def static_problems(rec):
    out = []
    hi = PAC_BASE[rec.side]
    if rec.end > hi:
        out.append(f"area: fim 0x{rec.end:08X} depois de 0x{hi:08X}")
    if rec.base < OVL_BASE[rec.side] + SG_OVL_READ:
        out.append("area antes do fim do ultimo setor do overlay")
    for name in ROUTINES:
        if name not in rec.labels:
            out.append(f"rotulo {name} ausente")
            continue
        out += routine_problems(rec, name)
    # rotinas contiguas, em ordem, sem buracos
    prev = rec.base + DATA_BYTES
    for name in ROUTINES:
        a, b = rec.ranges[name]
        if a != prev or b < a:
            out.append(f"rotina {name} fora de ordem")
        prev = b
    if prev != rec.end:
        out.append("codigo nao fecha no fim do bloco")
    return out


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def ex2_bytes(files, addr, n):
    o = addr - EX2_OVL_BASE
    return files["sag_ovl"][o:o + n]


def table_blob(kind, vals):
    return {"rows": pack_rows, "pairs16": pack_pairs16, "pairs32": pack_pairs32,
            "bytes": bytes, "words": lambda w: struct.pack(f"<{len(w)}I", *w)}[kind](vals)


def check(files):
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    ryu, ryu2, exe_a, exe_e = files["ryu_ovl"], files["ryu_ovl2"], files["exe_a"], files["exe_e"]
    sag_ovl = files["sag_ovl"]
    ids, recs = special_inputs(files["ryu_pac"], files["sag_pac"])
    want = {"ANIM_SHOT_HI": 0x345, "ANIM_SHOT_LO": 0x346, "ANIM_BLOW_L": 0x347, "ANIM_CRUSH": 0x348, "ANIM_FAKE": 0x354,
            "ANIM_BLOW_M": 0x359, "ANIM_BLOW_H": 0x35A, "ANIM_BLOW_S": 0x35B}
    need(ids == want, f"ids dos especiais: {ids}")
    need(len(set(ids.values())) == 8 and len(set(recs)) == 9, f"ids ou registros repetidos: {ids} {recs}")
    need(recs == sorted(recs) and min(recs) > max(TR.throw_inputs(files["ryu_pac"], files["sag_pac"])[1].values()),
         f"registros dos especiais devem vir depois dos dos arremessos: {recs}")

    # as tabelas sao as do EX2
    for name, addr, kind, vals in EX2_TABLES:
        blob = table_blob(kind, vals)
        need(ex2_bytes(files, addr, len(blob)) == blob, f"{name}: numeros diferentes do EX2 em 0x{addr:08X}")
    need(bytes(REL_FRAME) == ryu[RELEASE_TABLE - OVL_BASE[0]:][:3], "quadros de soltura diferentes dos do Hadouken do Ryu")
    # as linhas da bola: so a velocidade muda; flag, 0x60 e o registro sao os do Hadouken do Ryu
    rows_a = [struct.unpack_from("<IHBB", exe_a, BALL_ROWS_EXE - 0x80101000 + 0x800 + 8 * k) for k in range(3)]
    need([(h, r, f) for _v, h, r, f in rows_a] == [(h, r, f) for _v, h, r, f in LINES_SHOT],
         f"linhas da bola diferentes das do Hadouken do Ryu: {rows_a}")
    # a decisao de comando do EX2 usa as mesmas sequencias
    # os valores de ROW_* e SLIDE/X/Y tem a forma do que o alpha le (mesmo desenho de 16 bytes do Shoryu)
    need(all(len(r) == 4 for r in ROW_BLOW + ROW_CRUSH), "linhas de velocidade com forma errada")
    # frames e constantes do EX2 que a traducao mantem (cada uma tem de aparecer no codigo do EX2 da rotina)
    keep = {EX2_SHOT: (6, 0xA, 0xC, 0xD, 0x14, 0x1B, 0x800, 0xFF, -0x19, -5),
            EX2_BLOW: (0xB, 0x10, 0x25, 0x26, 0x3E, 0x40, 0x80, 0x800, 0xFF, -0x19, -5, 3),
            EX2_CRUSH: (3, 0x15, 0x18, 0x80, 0x800, 0xFF, -0x19, -5, 3, 2),
            EX2_FAKE: (5, 0x800, 0xFF, -0x19, -5)}
    for start, consts in keep.items():
        ws = [u32(sag_ovl, o) for o in range(start - EX2_OVL_BASE, EX2_ENDS[start] - EX2_OVL_BASE, 4)]
        have = TR.constants(ws)
        for c in consts:
            need(c in have, f"constante {c:#x} nao aparece na rotina do EX2 em 0x{start:08X}")
    vs = [u32(sag_ovl, o) for o in range(EX2_VSCRIPT - EX2_OVL_BASE, EX2_ENDS[EX2_VSCRIPT] - EX2_OVL_BASE, 4)]
    need(len(vs) == 18, "roteiro vertical do EX2 mudou de tamanho")
    # equivalencia das chamadas (forma da funcao nos dois executaveis)
    for a, e, minimum in CALL_PAIRS:
        wa, we = TR.exe_function(exe_a, 0x80101000, a, 0x800), TR.exe_function(exe_e, 0x80130000, e, 0x800)
        sim = TR.similarity(wa, we)
        need(sim >= minimum, f"chamada 0x{a:08X} (alpha) x 0x{e:08X} (EX2): semelhanca {sim:.2f} < {minimum}")
    # a criacao do objeto: a linha de parametros e gravada em +0x10B8 no fim de 0x8014E3C4
    wa = TR.exe_function(exe_a, 0x80101000, F_NEWOBJ, 0x80)
    need(wa[-1] & 0xFFFF == 0x10B8 and wa[-1] >> 26 == 0x2B, "0x8014E3C4 nao grava +0x10B8 no ultimo atraso")
    # o lancamento da bola (0x8004B5D8: lui a1 ; lhu a1,lo(a1)) le o halfword da altura e grava +0xAE (sh v1,0xae(s1))
    for side in (0, 1):
        ovl = ryu2 if side else ryu
        d = SIDE_DELTA * side
        o = LAUNCH + d - OVL_BASE[side]
        lui, lhu = u32(ovl, o), u32(ovl, o + 4)
        lo = lhu & 0xFFFF
        eff = ((lui & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo)
        need(lui >> 26 == 15 and lhu >> 26 == 0x25 and eff == HEIGHT_HW + d,
             f"lado {side + 1}: o lancamento da bola nao le o halfword da altura (0x{lui:08X}, 0x{lhu:08X})")
        window = [u32(ovl, o + 4 * k) for k in range(2, 12)]
        need(any(w >> 26 == 0x29 and w & 0xFFFF == 0xAE for w in window), f"lado {side + 1}: +0xAE nao e gravado no lancamento")
        # a rotina da bola (estado 0/1) so grava +0x16 em duas posicoes (lancamento e espera) e +0xAE em uma; as duas trocas
        # (nop) cobrem a espera e o +0xAE do lancamento; o y do lancamento (y do dono - 0x130 + u16) fica como esta
        lo_fn, hi_fn = BALL_FN[0] + d, BALL_FN[1] + d
        stores = {w & 0xFFFF: [] for w in (0x16, 0xAE, 0xAC, 0xB0, 0x14)}
        for k in range((hi_fn - lo_fn) // 4):
            w = u32(ovl, lo_fn - OVL_BASE[side] + 4 * k)
            if w >> 26 in (0x28, 0x29, 0x2B) and w & 0xFFFF in stores:
                stores[w & 0xFFFF].append((lo_fn + 4 * k, w))
        need(stores[0x16] == [(0x8004B600 + d, 0xA6220016), (HOLD_Y_STORE + d, HOLD_Y_OLD)],
             f"lado {side + 1}: gravacoes de +0x16 na rotina da bola: {[(hex(a), hex(w)) for a, w in stores[0x16]]}")
        need(stores[0xAE] == [(LAUNCH_AE_STORE + d, LAUNCH_AE_OLD)] and not stores[0xAC] and not stores[0xB0]
             and not stores[0x14], f"lado {side + 1}: gravacoes de +0xAE/+0xAC/+0xB0/+0x14 na rotina da bola: {stores}")
        need(u32(ovl, HOLD_Y_STORE + d - 4 - OVL_BASE[side]) == 0x00021043,         # sra v0,v0,1: fim da media dos ossos
             f"lado {side + 1}: a gravacao da espera nao segue a media dos ossos")
    # a altura do desenho da bola: o punho (a conta e validada no Ryu, cuja bola fica no y do dono - 0x130)
    fy = fist_heights(files)
    need(abs(fy["ryu"][0] - RYU_BALL_DRAW_Y) <= 3, f"conta do punho no Ryu: {fy['ryu'][0]:.1f} em vez de ~{RYU_BALL_DRAW_Y}")
    for name, key in (("DRAW_HIGH", "high"), ("DRAW_LOW", "low")):
        fist = sum(fy[key]) / len(fy[key])
        need(abs(COLLISION_Y[name] + DRAW_OFFSET[name] - fist) <= 1,
             f"{name}: colisao {COLLISION_Y[name]} + {DRAW_OFFSET[name]} nao cai no punho ({fist:.1f})")
    need(COLLISION_Y == {"DRAW_HIGH": -408, "DRAW_LOW": -245}, f"alturas da colisao mudaram: {COLLISION_Y}")
    # Sempuu-Kyaku: o unico lugar do modo 0x12 (entrada 0) que grava o estado e o 4 -> 0x12; o estado 0x12 vira copia do 4
    for side in (0, 1):
        d = SIDE_DELTA * side
        o = ryu2 if side else ryu
        base = 0x80044664 + d - OVL_BASE[side]
        stores = [0x80044664 + d + 4 * k for k in range(0x190 // 4)
                  if (lambda w: w >> 26 == 0x28 and w & 0xFFFF == 0x1517)(u32(o, base + 4 * k))]
        need(stores == [0x800446B0 + d], f"lado {side + 1}: gravacoes de +0x1517 no modo 0x12: {[hex(a) for a in stores]}")
        need(u32(o, HANDLER_TABLE + 4 * NORMAL_MK_STATE + d - OVL_BASE[side]) == SEMPU_NEW[0] + d,
             f"lado {side + 1}: rotina do estado 4 nao e a esperada")
        need(u32(o, ROW_TABLE + 4 * NORMAL_MK_STATE + d - OVL_BASE[side]) == SEMPU_NEW[2],
             f"lado {side + 1}: linha de quadros do estado 4 nao e a esperada")
        need(struct.unpack_from("<H", o, ANIM_TABLE + 2 * NORMAL_MK_STATE + d - OVL_BASE[side])[0] == SEMPU_NEW[1],
             f"lado {side + 1}: id de animacao do estado 4 nao e 0x31B")
    # rasteira forte: a entrada 11 e a generica nos dois lados, e so o estado 11 serve a animacao 0x31E no modo 0x12
    for side in (0, 1):
        d = SIDE_DELTA * side
        o = ryu2 if side else ryu
        need(u32(o, CRHK_ENTRY + d - OVL_BASE[side]) == GENERIC_HANDLER + d,
             f"lado {side + 1}: entrada {CRHK_STATE} do modo 0x12 nao e a rotina generica")
        anims = [k for k in range(0x13) if struct.unpack_from("<H", o, ANIM_TABLE + 2 * k + d - OVL_BASE[side])[0] == CRHK_ANIM]
        need(anims == [CRHK_STATE], f"lado {side + 1}: estados do modo 0x12 com a animacao 0x{CRHK_ANIM:X}: {anims}")
    # os aliases de animacao do Blow e o id da cambalhota sao os do codigo do EX2 (0x31F -> 0x339)
    blow_ws = [u32(sag_ovl, o) for o in range(EX2_BLOW - EX2_OVL_BASE, EX2_ENDS[EX2_BLOW] - EX2_OVL_BASE, 4)]
    need({0x31F, 0x339, 0x31D} <= TR.constants(blow_ws), "ids da cambalhota do Blow diferentes do EX2")

    # ninguem do executavel nem do overlay do Ryu aponta para a area nova
    for side in (0, 1):
        area_lo, area_hi = AREA + SIDE_DELTA * side, PAC_BASE[side]
        for name, blob, base_off in (("executavel", exe_a, 0x800), ("overlay do Ryu", ryu2 if side else ryu, 0)):
            n = len(blob) // 4 * 4
            for o in range(base_off, n - 12, 4):
                w = u32(blob, o)
                if area_lo <= w < area_hi:
                    need(False, f"lado {side + 1}: palavra 0x{w:08X} em {name}+0x{o:X} aponta para a area nova")
                if w >> 26 == 15 and (w & 0xFFFF) in (area_lo >> 16, (area_lo >> 16) + 1, area_hi >> 16):
                    for j in (1, 2, 3):
                        x = u32(blob, o + 4 * j)
                        if x >> 26 in (9, 13) and (x >> 21) & 31 == (w >> 16) & 31:
                            imm = x & 0xFFFF
                            v = ((w & 0xFFFF) << 16) + (imm - 0x10000 if imm & 0x8000 and x >> 26 == 9 else imm)
                            need(not area_lo <= v < area_hi, f"lado {side + 1}: endereco 0x{v:08X} em {name}+0x{o:X}")

    # por lado: guardas, codigo, area, aplicacao
    throw_ids, throw_recs = TR.throw_inputs(files["ryu_pac"], files["sag_pac"])
    for side in (0, 1):
        rec = Recipe(side, ids)
        d = rec.d
        tag = f"lado {side + 1}"
        for p in static_problems(rec):
            need(False, f"{tag}: {p}")
        throws = TR.Recipe(side, throw_ids, throw_recs)
        need(rec.base >= throws.end, f"{tag}: bloco dos especiais sobrepoe o dos arremessos (fim 0x{throws.end:08X})")
        need(rec.end <= PAC_BASE[side], f"{tag}: area passa do PAC (fim 0x{rec.end:08X})")
        mem = TR.stock_mem(side, files)
        for addr, wantw in rec.guards:
            need(mem.r32(addr) == wantw, f"{tag}: palavra original 0x{addr:08X}: 0x{mem.r32(addr):08X}")
        for addr, new, old in rec.patches:
            need(mem.r32(addr) == old, f"{tag}: palavra original 0x{addr:08X}: 0x{mem.r32(addr):08X} != 0x{old:08X}")
        span = PAC_BASE[side] - OVL_BASE[side]
        # o lado 2 e o lado 1 deslocado: a dispatch e os ponteiros
        for state, old in DISPATCH_OLD.items():
            need(u32(ryu2, DISPATCH - OVL_BASE[0] + 4 * state) == old + SIDE_DELTA, f"{tag}: despacho [{state}] do lado 2")
        before = bytes(mem.read(OVL_BASE[side], span))
        rec.apply(mem)
        once = bytes(mem.read(OVL_BASE[side], span))
        rec.apply(mem)
        need(once == bytes(mem.read(OVL_BASE[side], span)), f"{tag}: aplicacao nao idempotente")
        changed = {OVL_BASE[side] + i for i in range(len(before)) if before[i] != once[i]}
        allowed = set(range(rec.base, rec.end)) | {a + k for a, _n, _o in rec.patches for k in range(4)}
        need(changed <= allowed, f"{tag}: bytes alterados fora da area e das trocas")
        # a decisao do Ryu (nativa) e os manipuladores dele ficam intactos
        need(all(once[RYU_DECIDE - OVL_BASE[0] + 4 * k] == before[RYU_DECIDE - OVL_BASE[0] + 4 * k] for k in range(0x400)),
             f"{tag}: a decisao do Ryu mudou")

    for p in problems:
        print("FALHA:", p)
    return not problems


# --- Cabecalho C ----------------------------------------------------------------------------------------------------
def emit_header(files):
    ids, recs = special_inputs(files["ryu_pac"], files["sag_pac"])
    out = ["/* Gerado por tools/sagat_special_recipe.py: nao editar. */",
           "/* Receita dos golpes especiais do Sagat: palavras novas, trocas e guardas. Sem bytes do jogo. */",
           "#ifndef SAGAT_SPECIAL_RECIPE_H", "#define SAGAT_SPECIAL_RECIPE_H", "", "#include <stdint.h>", "",
           "/* Ids servidos para as animacoes 0x317, 0x31A, 0x31D, 0x320 e 0x338 do EX2, depois os tres ids extras do Blow, e",
           "   slots dos registros 0x30..0x35 e 0x52..0x54: o plugin so aplica se o PAC convertido deu os mesmos valores",
           "   (Ex2Pac.special_anim e special_rec). */",
           "static const uint16_t sp_expect_anim[8] = {" + ", ".join(f"0x{ids[k]:X}u" for k in SPECIAL_ANIM_ORDER) + "};",
           "static const uint8_t sp_expect_rec[9] = {" + ", ".join(f"{r}u" for r in recs) + "};", "",
           "typedef struct { uint32_t addr, value, old; } SpPatch;",
           "typedef struct { uint32_t addr, value; } SpGuard;", ""]
    for side in (0, 1):
        rec = Recipe(side, ids)
        out.append(f"/* Lado {side + 1}: bloco novo em 0x{rec.base:08X} ({len(rec.words)} palavras, ate 0x{rec.end:08X}; "
                   f"decide 0x{rec.labels['decide']:08X}). */")
        out.append(f"#define SP_BLOCK_BASE_SIDE{side + 1} 0x{rec.base:08X}u")
        out.append(f"static const uint32_t sp_block_side{side + 1}[{len(rec.words)}] = {{")
        for i in range(0, len(rec.words), 6):
            out.append("    " + ", ".join(f"0x{w:08X}u" for w in rec.words[i:i + 6]) + ",")
        out.append("};")
        out.append(f"/* So leitura: o overlay tem de ser o do Ryu de sempre. */")
        out.append(f"static const SpGuard sp_guards_side{side + 1}[{len(rec.guards)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{w:08X}u}}," for a, w in rec.guards]
        out += ["};", "/* Trocas, na ordem de gravacao: tabelas, despacho e, por ultimo, a entrada 1. */"]
        out.append(f"static const SpPatch sp_patches_side{side + 1}[{len(rec.patches)}] = {{")
        out += [f"    {{0x{a:08X}u, 0x{n:08X}u, 0x{o:08X}u}}," for a, n, o in rec.patches]
        out += ["};", ""]
    out += ["#endif", ""]
    return "\n".join(out)


def listing(files):
    ids, recs = special_inputs(files["ryu_pac"], files["sag_pac"])
    print("ids:", {k: hex(v) for k, v in ids.items()})
    print("registros (EX2 0x30..0x35, 0x52..0x54 -> slot):", recs)
    for side in (0, 1):
        rec = Recipe(side, ids)
        print(f"lado {side + 1}: bloco 0x{rec.base:08X}..0x{rec.end:08X} ({rec.end - rec.base:#x} bytes de "
              f"{PAC_BASE[side] - rec.base:#x})")
        for name in ROUTINES:
            a, b = rec.ranges[name]
            print(f"   {name:9s} 0x{a:08X} ({(b - a) // 4} palavras)")
        for a, n, o in rec.patches:
            print(f"   troca 0x{a:08X}: 0x{o:08X} -> 0x{n:08X}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "sagat" / "sagat_special_recipe.h"))
    args = ap.parse_args(argv)
    files = TR.load_files()
    if args.cmd == "check":
        ok = check(files)
        print("receita conferida: OK" if ok else "receita com falhas")
        return 0 if ok else 1
    if not check(files):
        return 1
    if args.cmd == "list":
        listing(files)
        return 0
    Path(args.out).write_text(emit_header(files), encoding="utf-8", newline="\n")
    print(f"gerado {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

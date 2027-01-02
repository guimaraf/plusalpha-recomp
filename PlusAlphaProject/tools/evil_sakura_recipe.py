#!/usr/bin/env python3
"""Receita da Evil Sakura (variante da Sakura, id 0x19, com o teleporte do Evil Ryu).

A receita e uma lista de operacoes sobre a RAM do jogo, aplicada por lado depois que o jogo
carrega o PAC e o overlay da Sakura. Ela nao carrega bytes do jogo: as copias vem dos arquivos
do disco do proprio jogador (overlay e PAC do Ryu, PAC da Sakura) e o repositorio guarda so
posicoes, tamanhos, CRCs e as palavras novas (saltos e enderecos calculados por esta ferramenta).

O que a receita faz (lado 1; o lado 2 soma 0x49A00 aos enderecos de overlay e usa a base do PAC
do lado 2):
  - grava, na area livre depois do overlay da Sakura (o overlay tem 0x8000 bytes numa janela de
    0xB800), as tabelas de comando, os parametros, o trecho de decisao e o handler do teleporte
    copiados do overlay do Ryu, com os enderecos ajustados;
  - desvia a rotina de decisao da Sakura para esse trecho, antes do teste do 623+soco (mesma
    posicao do Evil Ryu), e troca a tabela de handlers do estado 0x13 por uma de 14 entradas;
  - acrescenta ao PAC da Sakura as tres animacoes do teleporte (indices 0x30..0x32), copiadas do
    PAC do Ryu, e zera as entradas de caixas de colisao desses ids (como no Ryu);
  - acrescenta quatro animacoes de pose (indices 0x33..0x36): braco cruzado e final do especial
    secreto (Ryu, 0x24 e 0x38 de P0C) e a vitoria de round em duas partes (Kairi, 0x2D e 0x2E de
    P00); remenda os ids que o codigo da Sakura usa nessas cenas e troca o sorteio da pose de
    vitoria por um teste de partida decidida (rotina curta na area livre);
  - Hadouken no ar (236+P no pulo, id 0xE): handler do Zanku do Akuma com a animacao 0x308 da propria
    Sakura e a magia dela;
  - Shakunetsu (63214+P no chao, id 0xF): handler do Akuma com a animacao dele (indice 0x37, id 0x337),
    a magia roxa da Sakura com tres acertos (estagio 2 proprio) e os registros de dano 62..64;
  - normais: chute medio em pe usa a 0x202 comum, chute forte em pe usa a animacao e as caixas da
    Blair (P05.PAC) e o soco fraco no ar usa a 0x20B comum.

Cores (aplicadas ao PAC logo depois da leitura, antes de a textura ir para a VRAM): a paleta 1 da
secao 4 (efeito do hadouken) e a paleta 0 (Hadouken normal) passam para roxo escuro; as paletas das
tres roupas sao trocadas por versoes mais escuras, com a pele no tom do Evil Ryu, e o interior dos
olhos passa a usar uma cor vermelha, como o Evil Ryu. As cores novas sao calculadas aqui a partir
das paletas da Sakura e gravadas no cabecalho.

Uso:
  python evil_sakura_recipe.py check                 confere a receita contra os arquivos do disco
  python evil_sakura_recipe.py header [saida.h]      gera evil_sakura_recipe.h
  python evil_sakura_recipe.py preview saida.PAC     grava o PAC da Sakura com as cores novas
  python evil_sakura_recipe.py export-face pasta     exporta a textura do rosto para retoque (PNG)
  python evil_sakura_recipe.py import-face arquivo.png   le o retoque e grava evil_sakura_face_edits.json
  python evil_sakura_recipe.py live --port P --side N   aplica pela porta de debug (jogo em luta)
"""
import argparse
import struct
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))

OVL_BASE = (0x80043000, 0x8008CA00)        # overlay do lutador, lado 1 / lado 2
PAC_BASE = (0x8004E800, 0x80098200)        # PAC do lutador, lado 1 / lado 2
SIDE_DELTA = OVL_BASE[1] - OVL_BASE[0]     # 0x49A00
OVL_WINDOW = 0xB800                         # 0x8004E800 - 0x80043000
SAKURA_OVL_SIZE = 0x8000
OVL_TAIL = 0x38C                            # fim do arquivo do overlay (0x8004AC74..0x8004B000): zeros sem referencias

# Arquivos de origem (caminho no disco).
SRC_FILES = {
    "ryu_ovl": "OVL/PL0C_1.OVL",
    "ryu_pac": "PL/P0C.PAC",
    "sak_pac": "PL/P19.PAC",
    "kairi_pac": "PL/P00.PAC",
    "aku_ovl": "OVL/PL10_1.OVL",
    "aku_pac": "PL/P10.PAC",
    "blair_pac": "PL/P05.PAC",
}
SRC_ORDER = ["ryu_ovl", "ryu_pac", "sak_pac", "kairi_pac", "aku_ovl", "aku_pac", "blair_pac"]
EXE_FILE = "SLUS_005.48"    # so para a ferramenta calcular as velocidades da magia no ar
EXE_BASE = 0x80101000
SAK_OVL = ("OVL/PL19_1.OVL", "OVL2/PL19_2.OVL")
RYU_OVL2 = "OVL2/PL0C_2.OVL"

# --- Ryu (PL0C_1.OVL, base 0x80043000) -------------------------------------------------------
R_CMD = 0x8004320C          # 4 tabelas de comando do teleporte, 12 bytes cada
R_CMD_LEN = 0x30
R_PARAMS = 0x80043060       # 4 x 16 bytes: duracao, angulo, passo do angulo, velocidade
R_PARAMS_LEN = 0x40
R_SCRIPT = 0x8004336C       # roteiro de velocidade da fase 1: {3, 0xF0}, {0x63, 0}
R_SCRIPT_LEN = 8
R_DECISION = 0x80044D24     # quatro blocos de teste (ids 0xA..0xD), ate 0x80044ED0
R_DECISION_LEN = 0x1AC
R_DECISION_EXIT = 0x80045424
R_HANDLER = 0x80047400      # handler por quadro do teleporte, ate 0x800476C8
R_HANDLER_LEN = 0x2C8
R_SPAWN = 0x800486B4        # cria o objeto de efeito (tipo 0x18 = rastro do teleporte)
R_ANIMS = (0x331, 0x332, 0x333)
R_REC_OFF, R_REC_LEN = 0x2A60, 0x1F8   # registros das animacoes 0x31..0x33 (relativo ao banco)
R_REC = ((0x000, 6), (0x048, 33), (0x168, 15))   # (offset no bloco, quadros)
R_POSE_OFF, R_POSE_LEN = 0x1B327, 0x11A4   # 54 poses de 79 bytes + folga, multiplo de 4

# --- Sakura (PL19_1.OVL) ---------------------------------------------------------------------
S_HOOK = 0x80044BD8         # sw v0,0x10(sp) ; move a0,s0   (inicio do bloco do 623+soco)
S_HOOK_RESUME = 0x80044BE0
S_EXIT = 0x80044ED4         # epilogo da rotina de decisao
S_DISPATCH = 0x80044F00     # lui at ; addiu at,at,lo(tabela de handlers do estado 0x13)
S_HANDLERS = 0x80043224     # 9 entradas (ids 0..8)
S_HANDLERS_N = 9
S_SPAWN = 0x800478B0        # mesma rotina de R_SPAWN
S_ANIMS = (0x330, 0x331, 0x332)
S_ANIM_COUNT = 0x30         # indices 0..0x2F, depois o sentinela 0x08000000
S_REC0_OFF, S_REC0_LEN = 0xC4, 0x100
S_BOX_OLD = (0x1536, 0x154F, 0x1568)   # entradas 0x330..0x332 da tabela de caixas (sem animacao)
PAC_BANK = 0x2C             # indice do banco 3 de animacoes
PAC_W_BOX = 0x1C            # palavra 7 do cabecalho: tabela de caixas por id de animacao
SENTINEL = 0x08000000

# --- Area livre (deslocamento a partir do fim do overlay da Sakura) --------------------------
G_HANDLERS = 0x000          # 16 palavras (ids 0..0xF)
G_HANDLERS_N = 16
G_CMD = 0x040
G_PARAMS = 0x070
G_SCRIPT = 0x0B0
G_DECISION = 0x0C0
G_STUB = G_DECISION + R_DECISION_LEN        # 0x26C
G_HANDLER = 0x280
G_REC0 = 0x550
G_RECS = 0x650
G_POSES = 0x850
G_END = G_POSES + R_POSE_LEN

# --- Animacoes novas (indices 0x33..0x37 do banco 3; ids 0x333..0x337) -----------------------
# (id novo, fonte, indice na fonte, quadros esperados, quadros copiados). Um registro que termina
# em "salta" (0x08000002) tem o operando remapeado para o id novo do registro de destino. O Shakunetsu
# do Akuma (0x337, indice 0x13 de P10.PAC, 80 quadros, termina em "para") e copiado inteiro; as tres
# forcas dele apontam para o mesmo registro.
SHK_ANIM = 0x337
AIR_ANIM = 0x308            # Hadouken no ar: a 0x308 da propria Sakura (43 quadros, termina em "para")
NEW_ANIMS = ((0x333, "ryu_pac", 0x24, 40, None), (0x334, "ryu_pac", 0x38, 29, None),
             (0x335, "kairi_pac", 0x2D, 6, None), (0x336, "kairi_pac", 0x2E, 4, None),
             (SHK_ANIM, "aku_pac", 0x13, 80, None))
NEW_FIRST = S_ANIM_COUNT + 3            # indice 0x33
NEW_TOTAL = NEW_FIRST + len(NEW_ANIMS)  # 0x38 = posicao do sentinela
# Animacao que troca o registro de um indice que ja existe: (indice no banco, id, fonte, indice na
# fonte, quadros esperados, valor antigo do indice). O indice 4 (0x304) da Sakura aponta para o mesmo
# registro do indice 0x22 (0x322, chute final do Haru-Ichiban): o registro dela NAO e sobrescrito, so
# o ponteiro do indice 4 passa para a copia da 0x304 da Blair; o indice 0x22 nao muda.
REPLACED_ANIMS = ((4, 0x304, "blair_pac", 4, 39, 0x5AC),)
POSE_LEN = 79                           # bytes de uma pose
POSE_MAX = 82                           # a primeira pose de um bloco pode ter 3 bytes a mais
TERM_STOP, TERM_REPEAT, TERM_JUMP = 0x08000000, 0x08000001, 0x08000002
# Ids novos sem caixas de colisao (como no Ryu) e a 0x308, que passou a ser a animacao do golpe no ar
# (senao o braco dela acertaria nos quadros 2..21). A 0x337 recebe a entrada de caixas do Akuma (SHK_*).
BOX_WORDS = (0x333, 0x334, 0x335, 0x336, AIR_ANIM)

# Animacoes da Sakura que a Evil Sakura deixou de usar (indice no banco 3 -> id que passa a tocar,
# caso algum caminho ainda as chame). As poses e os registros delas viram area livre para dados.
# A 0x316 fica: o executavel a usa em agarroes (estado 0x1C, com o banco de quem agarra).
# A 0x303 (indice 3) saiu com a troca do chute medio em pe pela 0x202 comum.
# A 0x302 (indice 2) saiu com a troca do chute fraco em pe pela 0x201 comum (liberada em 2027-01-01).
FREED_ANIMS = {0x15: 0x333, 0x2E: 0x336, 0x24: 0x333, 0x25: 0x334, 0x03: 0x333, 0x02: 0x333}

# --- Normais (tabela de ids do ataque em pe/agachado/no ar, lida so pelo handler de ataque) -------
# (endereco do lado 1, palavra original, palavra nova): dois ids de 16 bits por palavra.
#   0x8004312C: ids 2 e 3 (soco forte e chute fraco em pe): 0x302 -> 0x201 (banco comum, 2026-12-18), 0x301 fica
#   0x80043130: ids 4 e 5 (chute medio e forte em pe): 0x303 -> 0x202 (banco comum), 0x304 fica
#   0x80043140: ids 12 e 13 (soco fraco e medio no ar): 0x308 -> 0x20B (banco comum)
NORMAL_WORDS = ((0x8004312C, 0x03020301, 0x02010301), (0x80043130, 0x03040303, 0x03040202),
                (0x80043140, 0x03090308, 0x0309020B))

# --- Vida do Akuma (2026-12-18) ----------------------------------------------------------------
# A vida inicial (+0x1514, 0x80159584) e a mesma para todos; o que distingue o Akuma e a tabela de reducao do
# dano sofrido em combo (entrada +0x34 do overlay, lida em 0x8015C548..0x8015C570: dano -= dano * tab[+0x150F] / 32).
# A do Akuma (e do Evil Ryu) reduz menos que a da Sakura (igual a do Ryu): ele sofre mais dano. A Evil Sakura
# recebe os 32 bytes da do Akuma, em 8 palavras com guarda no valor da Sakura.
S_DEFENSE = 0x800443F4      # tabela da Sakura (PL19_1.OVL, entrada +0x34)
A_DEFENSE = 0x80044A10      # tabela do Akuma (PL10_1.OVL, entrada +0x34)
DEFENSE_LEN = 32
OVL_ENTRY_DEFENSE = 0x80043034   # palavra +0x34 da entrada do overlay (0x80043000)

# --- Hadouken no ar (Zanku Hadouken do Akuma, PL10_1.OVL) -------------------------------------
AIR_ID = 0xE                # id do especial (estado 0x13) da Evil Sakura
AIR_SLOT = 0x1364           # registro de comando livre na Sakura (o teleporte usa 0x1464..0x1470)
AIR_VOICE = 0x18            # voz "Hadouken" da Sakura (a do Akuma no Zanku e 0x14)
S_HADOUKEN_CMD = 0x80043064 # 236+P da Sakura (identico ao do Zanku, 0x800431A0 no Akuma)
S_HADOUKEN_TAIL = 0x80044D6C  # sb v0,0x1517(s0): fim do teste do Hadouken (forca e ganho de barra)
S_PROJ_TYPE = 0xE           # tipo da magia da Sakura
S_PROJ_RELEASE = 0x80049BB8 # jal 0x80159e90: velocidade da magia ao soltar
S_PROJ_MOVE = 0x80049E5C    # jal 0x80159fd8: movimento da magia em voo
S_PROJ_INIT = 0x80049934    # jal 0x80194990 na criacao da magia (a0 = magia + 0xC0), logo depois de 0x48 = 0
F_INIT_SPRITE = 0x80194990
A_TILT = 0x80044A58         # inclinacao (0x48) da magia do Zanku por forca: 0x2B0, 0x278, 0x240
A_HANDLER = ((0x80046E44, 0x800470F8), (0x800471D0, 0x800471FC))   # sem o cancelamento em golpe no ar
A_VEL = 0x80043130          # 3 x (velocidade para tras, vy) do Akuma depois de soltar a magia
A_PROJ_VY = 0x80044A4C      # vy da magia do Zanku por forca
EXE_PROJ_PARAMS = 0x801B2990  # executavel: ponteiro dos parametros por tipo de magia (8 bytes por nivel)
A_PROJ_TYPE = 1             # tipo da magia do Zanku
GROUND_Y = -0x20            # a magia do Zanku explode ao chegar aqui; a do ar da Evil Sakura some
# Velocidade da magia no ar por forca (LP, MP, HP): direcao do Zanku, rapidez e duracao do Hadouken
# sem carga da Sakura, entao o percurso e o mesmo da magia do chao. (velocidade 0x40, vy 16.16 como
# no Zanku: negativa, porque a posicao anda y -= vy)
AIR_TILT_EXPECTED = (0x2B0, 0x278, 0x240)   # 60,5, 55,5 e 50,6 graus (4096 = volta)
AIR_PROJ_EXPECTED = ((113, -0x11A41C), (148, -0x109BE7), (182, -0xF3333))
F_CMD, F_CAN_SPECIAL, F_SET_STATE = 0x8015830C, 0x8015D718, 0x8015E12C
F_PROJ_SLOT, F_SPAWN, F_SET_ANIM = 0x80123CA8, 0x8014E3C4, 0x80115574
F_VEL, F_MOVE = 0x80159E90, 0x80159FD8
PROJ_SLOTS = 0x801DF158     # 2 magias por lado, 0x10C4 bytes cada; o lado soma 0x2188

# --- Shakunetsu Hadouken do Akuma (PL10_1.OVL, estado 0x13, id 5 do Akuma) -------------------------
# Especial de chao (63214+P) sem gastar barra; magia = a bola roxa da Sakura (tipo 0xE) com tres
# acertos. A CPU nao o usa (o numero do golpe para a IA e o proprio id, que a IA da Sakura nunca escolhe).
SHK_ID = 0xF                # id do especial (estado 0x13) da Evil Sakura
SHK_SLOT = 0x1368           # registro de comando livre (o motor reinicia 0x1370..0x1393)
SHK_VOICE = 0x06            # rosnado (tools/evil_sakura_growl.py): fala vazia dela que o plugin preenche (a do Akuma e 0x19)
SHK_CMD_SRC = 0x80043190    # tabela de comando 63214+P do Akuma (16 bytes: tipo 0, 5 passos, mascara 0x0980)
SHK_CMD_LEN = 16
MIDARE_SITE = 0x80044AB8    # jal F_CMD do teste do Midare-Sakura (236 23 + chute, contador +0x1358, id 6)
MIDARE_SLOT = 0x1478        # contador livre no lutador (o overlay da Sakura e o executavel nao o usam)
MIDARE_CMD = struct.pack("<10H", 0, 6, 0x4000, 0x6000, 0x2000, 0x4000, 0x6000, 0x2000, 0x0640, 0)   # 236236 + chute
SHK_LEN_SRC = 0x800433F0    # 4 bytes: quadro em que o golpe pula para o fim, por forca
SHK_LEN_LEN = 4
SHK_HANDLER = ((0x80046B8C, 0x80046E44),)        # 174 palavras
SHK_TYPE = 0xE              # magia: a da Sakura
SHK_HITS = 3                # acertos (+0xA da magia; o estagio 2 desconta um por acerto)
SHK_REC = 62                # registro de dano da magia no 1o acerto (62, 63, 64: copias dos 51..53 do Akuma)
SHK_REC_SRC = 51
SHK_RECS = 3
SHK_ATK = 7                 # esfera de ataque livre da Sakura que recebe a esfera 0x50 do Akuma
SHK_ATK_SRC = 0x50
SHK_BODY = 12               # esfera de corpo extra livre da Sakura que recebe a 0 do Akuma
SHK_BODY_SRC = 0
SHK_LIFE = 0x60             # duracao da magia (ticks), como no Akuma
SHK_RADIUS = 0x20           # raio da magia (+0x10C0), como no Akuma
SHK_PROJ_EXPECTED = (0x100, 0x120, 0x140)        # velocidade (+0x40) por forca, tipo 8 do executavel
S_ORIG_STAGE2 = 0x80049E7C  # estagio 2 (acerto) da magia da Sakura, o que a jump table chama
S_STAGE2_SITE = 0x80049710  # jal 0x80049E7C na jump table do estado da magia (indice 2)
S_EXPLODE = 0x80049EE8      # explosao da magia da Sakura (estado 6 + efeito tipo 0xA)
S_BAR_GAIN = 0x80044E48     # grava +v0 na barra (0x1515) e limita em 0x96
F_HIT_CONFIRM = 0x80150310
BAR_GAIN = 5                # barra ganha ao comecar o golpe (a do Hadouken da Sakura e 4; a do Akuma, 5)

# Remendos no codigo da Sakura (enderecos do lado 1): (endereco, palavra original, descricao).
# A palavra nova e calculada em _build; `jal` do sorteio passa a chamar a rotina curta.
PATCH_FLASH = 0x800472F4        # ori a1,zero,0x324  -> 0x333
PATCH_FINAL = 0x800475F4        # ori a1,zero,0x325  -> 0x334
PATCH_RAND = 0x800476C8         # jal rand           -> jal rotina curta
PATCH_WIN_FIGHT = 0x800476E4    # ori a1,zero,0x315  -> 0x333
PATCH_WIN_ROUND = 0x800476FC    # ori a1,zero,0x316  -> 0x335
PATCH_WIN_TRIGGER = 0x800477D8  # ori v0,zero,0x32E  -> 0x336
RAND_FUNC = 0x801938B0
PATCHES_OLD = {PATCH_FLASH: 0x34050324, PATCH_FINAL: 0x34050325, PATCH_RAND: 0x0C064E2C,
               PATCH_WIN_FIGHT: 0x34050315, PATCH_WIN_ROUND: 0x34050316,
               PATCH_WIN_TRIGGER: 0x3402032E}
MATCH_STATE = 0x801D39E4        # lhu: bit 0x400 = partida decidida
MATCH_DECIDED_SHIFT = 10

TELEPORT_IDS = (0xA, 0xB, 0xC, 0xD)

# --- Cores --------------------------------------------------------------------------------------
PAL_SECTIONS = (3, 9, 10)   # uma secao TIM por cor de roupa
PAL_COUNT = 6               # paletas 0..5 de 16 cores; as outras estao zeradas
# Rampa de pele: Ryu -> Evil Ryu (P0C x P12), estendida um passo em cada ponta para a Sakura.
SKIN_MAP = {0x3EDF: 0x261F, 0x329F: 0x1DDF, 0x2A5F: 0x159D, 0x221F: 0x0D5B, 0x1DDD: 0x0938,
            0x159B: 0x0915, 0x0D59: 0x08D2, 0x0913: 0x0490, 0x048C: 0x004B}
EYE_INDEX = 15              # paleta 0, indice 15: repete a cor do indice 10 e nao aparece no rosto
EYE_RED = 0x001D            # vermelho dos olhos do Evil Ryu
EYE_ROWS = range(38, 48)
EYE_COLUMNS = ((7, 34), (62, 91))
EYE_FILL = (0, 10)          # branco do olho e iris: o trecho entre o primeiro e o ultimo vira vermelho
SCALE_HEADBAND = 0.14       # faixa da testa: preta, como a do Evil Ryu
SCALE_WHITE = 0.30          # blusa branca: cinza escuro, como o gi do Evil Ryu
SCALE_HAIR = 0.75
SCALE_OTHER = 0.55
# Retoque manual do rosto: texels trocados a mao, [linha, x0, x1, indice], sobre a pagina ja com os
# olhos preenchidos. Gravado por `import-face`; so posicoes e indices de paleta.
FACE_EDITS_PATH = TOOLS_DIR / "evil_sakura_face_edits.json"
PALETTE_EDITS_PATH = TOOLS_DIR / "evil_sakura_palette_edits.json"   # gravado pelo Model View
FACE_BOX = (104, 72)        # largura e altura da regiao do rosto na pagina (igual nas tres roupas)
# Efeito do hadouken: secao 4 do PAC (TIM 4 bpp). A paleta 0 e a do Hadouken normal e a paleta 1 (azul)
# e a do Super (236236+P); as duas (16 cores cada) recebem as mesmas cores roxo escuro, derivadas
# indice a indice da paleta 1 azul.
FX_SECTION = 4
FX_PALS = (0, 1)
FX_BASE_PAL = 1             # paleta azul usada como base de luminancia
FX_CRCS = {0: 0xD9738A8C, 1: 0xA7998CFC}   # CRC32 das 16 cores originais de cada paleta
# Ancoras do degrade roxo: (luminancia 0..1, (R, G, B) em 5 bits). Ajuste aqui o tom.
FX_STOPS = ((0.00, (2, 0, 4)), (0.30, (6, 0, 12)), (0.62, (11, 1, 20)), (0.85, (14, 3, 24)), (1.00, (18, 6, 28)))
FX_LUM_WEIGHTS = (0.3, 0.59, 0.11)
FX_LUM_MAX = 26.2           # luminancia da cor mais clara da paleta azul (normaliza para 0..1)
# Calculado a partir da paleta 1 da Sakura com FX_STOPS (conferido no `check`).
FX_EXPECTED = (0x0000, 0x9803, 0x9C03, 0xA004, 0xA004, 0xA805, 0xAC06, 0xB807, 0xB807, 0xBC08,
               0xC008, 0xC429, 0xD42C, 0xDC4D, 0xE890, 0xF0D2)
EVIL_RYU_PAC = "PL/P12.PAC"
EVIL_RYU_SECTION = 9        # roupa em que o jogo mostra o Evil Ryu


def tim_layout(pac, sec):
    """(offset da CLUT, offset dos pixels, bytes por linha) de uma secao TIM 4 bpp do PAC."""
    off = u32(pac, 4 * sec)
    if u32(pac, off) != 0x10 or u32(pac, off + 4) != 8:
        raise ValueError(f"secao {sec} nao e TIM 4 bpp com CLUT")
    clut_len = u32(pac, off + 8)
    img = off + 8 + clut_len
    width_words = struct.unpack_from("<H", pac, img + 8)[0]
    return off + 20, img + 12, width_words * 2


def evil_color(pal, idx, v):
    if v == 0:
        return 0
    stp, c = v & 0x8000, v & 0x7FFF
    if pal == 0 and idx == EYE_INDEX:
        return EYE_RED
    if c in SKIN_MAP:
        return SKIN_MAP[c] | stp
    rgb = [c & 31, c >> 5 & 31, c >> 10 & 31]
    mx, mn = max(rgb), min(rgb)
    if pal == 0 and idx in (0, 11, 12):
        k = SCALE_HEADBAND
    elif mx >= 20 and (mx - mn) / mx < 0.25:
        k = SCALE_WHITE
    elif pal == 4 and idx < 10:
        k = SCALE_HAIR
    else:
        k = SCALE_OTHER
    r, g, b = (int(x * k + 0.5) for x in rgb)
    out = r | g << 5 | b << 10
    if out == 0 and not stp:
        out = 0x0421                       # 0x0000 seria transparente
    return out | stp


def fx_color(v):
    """Hadouken roxo escuro: a luminancia da cor azul `v` e mapeada no degrade FX_STOPS;
    transparente (0) e bit STP preservados."""
    if v == 0:
        return 0
    stp = v & 0x8000
    r, g, b = v & 31, v >> 5 & 31, v >> 10 & 31
    wr, wg, wb = FX_LUM_WEIGHTS
    lum = (wr * r + wg * g + wb * b) / FX_LUM_MAX
    out = FX_STOPS[-1][1]
    for (t0, c0), (t1, c1) in zip(FX_STOPS, FX_STOPS[1:]):
        if lum <= t1:
            f = (lum - t0) / (t1 - t0)
            out = tuple(round(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))
            break
    return stp | out[0] | out[1] << 5 | out[2] << 10


def eye_spans(pac):
    """[(linha, x0, x1)] do interior dos olhos na pagina de textura (igual nas tres roupas)."""
    _clut, pix, stride = tim_layout(pac, PAL_SECTIONS[0])
    spans = []
    for y in EYE_ROWS:
        row = pac[pix + y * stride:pix + (y + 1) * stride]
        texel = lambda x: (row[x >> 1] >> 4) if x & 1 else (row[x >> 1] & 15)   # noqa: E731
        for lo, hi in EYE_COLUMNS:
            xs = [x for x in range(lo, hi + 1) if texel(x) in EYE_FILL]
            if xs:
                spans.append((y, xs[0], xs[-1]))
    return spans


def face_edits():
    import json
    if not FACE_EDITS_PATH.is_file():
        return []
    return [tuple(e) for e in json.loads(FACE_EDITS_PATH.read_text(encoding="utf-8"))["edits"]]


def palette_edits():
    """{(secao, paleta, indice): cor} escolhidas a mao no Model View (tools/model_view); vazio sem o arquivo."""
    import json
    if not PALETTE_EDITS_PATH.is_file():
        return {}
    rows = json.loads(PALETTE_EDITS_PATH.read_text(encoding="utf-8"))["edits"]
    out = {(sec, pal, idx): color for sec, pal, idx, color in rows}
    for (sec, pal, idx), color in out.items():
        if sec not in PAL_SECTIONS or not (0 <= pal < PAL_COUNT and 0 <= idx < 16 and 0 <= color <= 0xFFFF):
            raise ValueError(f"{PALETTE_EDITS_PATH.name}: entrada invalida {[sec, pal, idx, color]}")
    return out


def pac_ops(files, use_edits=True):
    """Operacoes sobre o PAC (deslocamentos a partir da base do PAC, iguais nos dois lados):
       ("pal", offset, quantidade, primeira cor em `colors`, crc32 das cores originais)
       ("nib", offset da linha, x0, x1, indice)"""
    pac = files["sak_pac"]
    ops, colors = [], []
    spans = eye_spans(pac)
    edits = palette_edits() if use_edits else {}
    for sec in PAL_SECTIONS:
        clut, pix, stride = tim_layout(pac, sec)
        n = PAL_COUNT * 16
        old = struct.unpack_from(f"<{n}H", pac, clut)
        ops.append(("pal", clut, n, len(colors), zlib.crc32(pac[clut:clut + 2 * n]) & 0xFFFFFFFF))
        colors += [edits.get((sec, i // 16, i % 16), evil_color(i // 16, i % 16, v)) for i, v in enumerate(old)]
        for y, x0, x1 in spans:
            ops.append(("nib", pix + y * stride, x0, x1, EYE_INDEX))
        for y, x0, x1, idx in face_edits():
            ops.append(("nib", pix + y * stride, x0, x1, idx))
    clut, _pix, _stride = tim_layout(pac, FX_SECTION)
    base = struct.unpack_from("<16H", pac, clut + 32 * FX_BASE_PAL)
    for pal in FX_PALS:
        off = clut + 32 * pal
        ops.append(("pal", off, 16, len(colors), zlib.crc32(pac[off:off + 32]) & 0xFFFFFFFF))
        colors += [fx_color(v) for v in base]
    return ops, colors


def rgb888(v):
    return tuple((v >> s & 31) * 255 // 31 for s in (0, 5, 10))


def page_indices(pac, sec):
    _clut, pix, stride = tim_layout(pac, sec)
    rows = []
    for y in range(256):
        row = pac[pix + y * stride:pix + (y + 1) * stride]
        rows.append([(b >> 4) if x & 1 else (b & 15) for x in range(256) for b in (row[x >> 1],)])
    return rows


def palette0(pac, sec):
    clut, _pix, _stride = tim_layout(pac, sec)
    return [rgb888(v) for v in struct.unpack_from("<16H", pac, clut)]


def export_face(files, out_dir):
    """PNGs indexados (256x256, 16 cores da paleta 0) para retoque do rosto, mais uma comparacao
    ampliada. A pagina inteira sai com a paleta do rosto; fora do rosto as cores nao valem."""
    from PIL import Image
    import bloco_b_collector as BC
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    iso = BC.build_iso()
    evil_ryu = iso.read_file(EVIL_RYU_PAC)
    sources = (("evil_sakura_rosto_EDITAR.png", apply_pac_ops(files, files["sak_pac"]), PAL_SECTIONS[0]),
               ("evil_ryu_referencia.png", evil_ryu, EVIL_RYU_SECTION),
               ("sakura_original.png", files["sak_pac"], PAL_SECTIONS[0]))
    images = []
    for name, pac, sec in sources:
        im = Image.new("P", (256, 256))
        pal = palette0(pac, sec)
        im.putpalette([c for rgb in pal for c in rgb] + [0] * (768 - 48))
        im.putdata([v for row in page_indices(pac, sec) for v in row])
        im.save(out / name)
        images.append(im.convert("RGB").crop((0, 0) + FACE_BOX).resize((FACE_BOX[0] * 8, FACE_BOX[1] * 8), Image.NEAREST))
        print(f"gerado {out / name}")
    sheet = Image.new("RGB", (images[0].width * 3 + 40, images[0].height), (40, 40, 40))
    for i, im in enumerate(images):
        sheet.paste(im, (i * (im.width + 20), 0))
    sheet.save(out / "comparacao_x8_evil_sakura__evil_ryu__sakura.png")
    print(f"gerado {out / 'comparacao_x8_evil_sakura__evil_ryu__sakura.png'}")


def import_face(files, png):
    """Compara o PNG retocado com a pagina Evil sem retoque e grava os texels trocados."""
    from PIL import Image
    import json
    FACE_EDITS_PATH.unlink(missing_ok=True)                 # a base e a pagina sem retoque
    base_pac = apply_pac_ops(files, files["sak_pac"])
    base, pal = page_indices(base_pac, PAL_SECTIONS[0]), palette0(base_pac, PAL_SECTIONS[0])
    im = Image.open(png)
    if im.size != (256, 256):
        raise SystemExit(f"o PNG precisa ter 256x256 (veio {im.size}); nao redimensione a imagem")
    rgb = im.convert("RGB").load()
    w, h = FACE_BOX
    edits, unknown = [], []
    for y in range(h):
        x = 0
        while x < w:
            color = rgb[x, y]
            if color == pal[base[y][x]]:                     # texel igual (vale tambem para cores repetidas)
                x += 1
                continue
            if color not in pal:
                unknown.append((x, y, color))
                x += 1
                continue
            idx, x0 = pal.index(color), x
            while x + 1 < w and rgb[x + 1, y] == color and rgb[x + 1, y] != pal[base[y][x + 1]]:
                x += 1
            edits.append([y, x0, x, idx])
            x += 1
    if unknown:
        for x, y, color in unknown[:12]:
            print(f"cor fora da paleta em x={x} y={y}: {color}")
        raise SystemExit(f"{len(unknown)} texels com cor que nao esta nas 16 da paleta do rosto; use so essas cores")
    outside = sum(1 for y in range(256) for x in range(256)
                  if (x >= w or y >= h) and rgb[x, y] != pal[base[y][x]])
    if edits:
        FACE_EDITS_PATH.write_text(json.dumps({"edits": edits}, separators=(",", ":")) + "\n", encoding="utf-8")
    texels = sum(e[2] - e[1] + 1 for e in edits)
    print(f"{texels} texels retocados em {len(edits)} trechos" + (f"; {outside} mudancas fora do rosto ignoradas" if outside else ""))
    return edits


def apply_pac_ops(files, pac, use_edits=True):
    ops, colors = pac_ops(files, use_edits)
    out = bytearray(pac)
    for op in ops:
        if op[0] == "pal":
            _, off, n, first, _crc = op
            struct.pack_into(f"<{n}H", out, off, *colors[first:first + n])
        else:
            _, row, x0, x1, idx = op
            for x in range(x0, x1 + 1):
                b = out[row + (x >> 1)]
                out[row + (x >> 1)] = (b & 0x0F | idx << 4) if x & 1 else (b & 0xF0 | idx)
    return bytes(out)


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def hi_lo(addr):
    lo = addr & 0xFFFF
    hi = (addr >> 16) + (1 if lo & 0x8000 else 0)
    return hi & 0xFFFF, lo


def j_word(target, link=False):
    return (0x0C000000 if link else 0x08000000) | ((target >> 2) & 0x03FFFFFF)


def lui(rt, imm):
    return 0x3C000000 | (rt << 16) | imm


def addiu(rt, rs, imm):
    return 0x24000000 | (rs << 21) | (rt << 16) | imm


def ori(rt, rs, imm):
    return 0x34000000 | (rs << 21) | (rt << 16) | imm


AT, V0, A0, A1, A2, SP, S0 = 1, 2, 4, 5, 6, 29, 16


def bank_offsets(pac):
    """Entradas do indice do banco 3 (relativas ao banco), ate o sentinela."""
    out, i = [], 0
    while True:
        v = u32(pac, PAC_BANK + 4 * i)
        if v >= SENTINEL:
            return out
        out.append(v)
        i += 1


def anim_geometry(pac, idx):
    """Registro de animacao `idx` de um PAC: posicao no arquivo, quadros, terminador, bloco de poses."""
    rec = PAC_BANK + bank_offsets(pac)[idx]
    n = struct.unpack_from("<H", pac, rec)[0]
    term = u32(pac, rec + 8 + 8 * (n + 1) + 4)
    jump = term == TERM_JUMP
    length = 8 + 8 * (n + 2) + (8 if jump else 0)
    poses = [u32(pac, rec + 8 + 8 * k + 4) for k in range(n + 1)]
    lo = min(poses)
    plen = (max(poses) + POSE_LEN - lo + 3) & ~3
    if PAC_BANK + lo + plen > len(pac) or rec + length > len(pac):
        raise ValueError(f"animacao 0x{idx:X} passa do fim do arquivo")
    return {"rec": rec, "n": n, "term": term, "jump": jump, "len": length, "lo": lo, "plen": plen,
            "target": (u32(pac, rec + 8 + 8 * (n + 2) + 4) if jump else None)}


def anim_poses(pac, idx, frames=None):
    """[(quadro, deslocamento da pose no banco, bytes a copiar)] dos `frames` primeiros quadros. Uma
    pose ocupa ate a proxima (79 ou 82 bytes); a ultima leva POSE_MAX."""
    g = anim_geometry(pac, idx)
    n = g["n"] + 1 if frames is None else frames
    offs = [u32(pac, g["rec"] + 8 + 8 * k + 4) for k in range(n)]
    out = []
    for k, o in enumerate(offs):
        nxt = offs[k + 1] - o if k + 1 < n else POSE_MAX
        if not POSE_LEN <= nxt <= POSE_MAX:
            nxt = POSE_MAX if k + 1 == n else nxt
        if nxt < POSE_LEN:
            raise ValueError(f"poses sobrepostas na animacao 0x{idx:X}, quadro {k}")
        out.append((k, o, min(nxt, POSE_MAX)))
    return out


def freed_regions(pac):
    """Trechos do PAC (deslocamento no arquivo) que as animacoes de FREED_ANIMS ocupavam: poses e
    registros, sem tocar em byte de outra animacao. [(inicio, fim)] ordenado."""
    used = set()
    for i in range(len(bank_offsets(pac))):
        if i in FREED_ANIMS:
            continue
        g = anim_geometry(pac, i)
        used.update(range(g["rec"], g["rec"] + g["len"]))
        for _k, o, _n in anim_poses(pac, i):
            used.update(range(PAC_BANK + o, PAC_BANK + o + POSE_LEN))
    free = set()
    for i in FREED_ANIMS:
        g = anim_geometry(pac, i)
        free.update(range(g["rec"], g["rec"] + g["len"]))
        poses = anim_poses(pac, i)
        lo, hi = PAC_BANK + poses[0][1], PAC_BANK + max(o + n for _k, o, n in poses)
        free.update(range(min(lo, min(PAC_BANK + o for _k, o, _n in poses)), hi))
    free -= used
    runs, cur = [], None
    for b in sorted(free):
        if cur and b == cur[1]:
            cur[1] = b + 1
        else:
            cur = [b, b + 1]
            runs.append(cur)
    return [tuple(r) for r in runs if r[1] - r[0] >= 64]


class Alloc:
    """Distribui blocos em regioes [(tipo, inicio, fim)]; tipo "gap" (a partir do fim do overlay) ou
    "pac" (deslocamento no PAC). Tudo alinhado em 4 (a copia do plugin e por palavra)."""

    def __init__(self, regions):
        self.free = [[kind, (lo + 3) & ~3, hi & ~3] for kind, lo, hi in regions]

    def take(self, size, need_whole=True):
        size = (size + 3) & ~3
        for r in self.free:
            if r[2] - r[1] >= size:
                at = r[1]
                r[1] += size
                return r[0], at
        raise ValueError(f"sem espaco para {size} bytes")

    def room(self):
        return [(r[0], r[1], r[2] - r[1]) for r in self.free if r[2] - r[1] >= 4]


# --- Caixas de colisao e registros de golpe (secoes 6 e 7 do PAC) --------------------------------
# Secao 6 (palavra 6 do cabecalho): +0 20 esferas do corpo, +0xA0 256 registros de golpe de 32 bytes,
# +0x20A0 256 esferas de ataque de 8 bytes, +0x28A0 256 esferas de corpo extras de 8 bytes.
# Secao 7 (palavra 7): 1024 u32 (deslocamento da entrada a partir da secao, 0 = sem entrada) por id de
# animacao; entrada = 13 bytes de cabecalho (3 registros, 6 esferas de ataque, 4 de corpo) e tres
# listas de triplas terminadas por 0xFF.
PAC_W_REC = 0x18
REC_OFF, ATK_OFF, XBODY_OFF = 0xA0, 0x20A0, 0x28A0
REC_SIZE, SPH_SIZE = 32, 8
NO_BOX = 0xFF
NORMAL_MK = 0x202           # chute medio em pe: esferas 0x10..0x13 (a Sakura as tinha no osso errado) da Blair
NORMAL_MK_SPHERES = (0x10, 4)
NORMAL_LK = 0x201           # chute fraco em pe (2026-12-18): a Sakura nao tem entrada para a 0x201; usa a do
NORMAL_LK_HOME = 0x302      # chute fraco antigo (registro 3, esferas 0x0C..0x0F no osso 0x0E, ate a ponta do pe),
NORMAL_LK_WINDOW = 7        # com a janela da 0x201 dos outros lutadores (do quadro 3, 7 quadros; a da 0x302 e 3)
NORMAL_HK = 0x304           # chute forte em pe: entrada e esferas 0x14..0x16 da Blair
NORMAL_HK_SPHERES = (0x14, 3)
SHK_ENTRY_SRC = 0x313       # entrada de caixas do Akuma (as tres forcas sao identicas)
SHK_ENTRY_HOME = 0x303      # a entrada que o id liberado deixou (25 bytes) abriga a do Shakunetsu (22)


def box_entry_len(sec7, off):
    p = off + 13
    for _ in range(3):
        while sec7[p] != NO_BOX:
            p += 3
        p += 1
    return p - off


def box_parts(pac):
    """(secao 6, secao 7, tabela de entradas) de um PAC; a tabela e {id: deslocamento}."""
    a6, a7, a8 = u32(pac, PAC_W_REC), u32(pac, PAC_W_BOX), u32(pac, PAC_W_BOX + 4)
    sec7 = pac[a7:a8]
    tab = struct.unpack_from("<1024I", sec7)
    return a6, a7, tab, sec7


def box_used(pac):
    """({registros}, {esferas de ataque}, {esferas de corpo}) citados pelas entradas da secao 7."""
    _a6, _a7, tab, sec7 = box_parts(pac)
    rec, atk, body = set(), set(), set()
    for off in {o for o in tab if o}:
        h = sec7[off:off + 13]
        rec |= {x for x in h[0:3] if x != NO_BOX}
        atk |= {x for x in h[3:9] if x != NO_BOX}
        body |= {x for x in h[9:13] if x != NO_BOX}
    return rec, atk, body


def box_plan(files):
    """Remendos nas secoes 6 e 7 do PAC da Sakura: cada um copia bytes de uma fonte (a Blair para os
    normais, o Akuma para o Shakunetsu) para o lugar do mesmo tipo de dado, sem tocar em mais nada.
    Devolve {"patches": [...], "words": [(id, valor novo, valor antigo)]}. Posicoes no PAC da Sakura
    (iguais nos dois lados); cada remendo guarda o CRC dos bytes que ele troca e dos que passam a valer."""
    sak, blair, aku = files["sak_pac"], files["blair_pac"], files["aku_pac"]
    s6, s7, s_tab, s_sec7 = box_parts(sak)
    b6, b7, b_tab, b_sec7 = box_parts(blair)
    a6, a7, a_tab, a_sec7 = box_parts(aku)
    patches = []

    def add(name, src, soff, length, dst, fix=()):
        data = bytearray(files[src][soff:soff + length])
        new = bytearray(data)
        for off, val in fix:
            new[off] = val
        patches.append({"name": name, "src": src, "soff": soff, "len": length, "dst": dst, "fix": tuple(fix),
                        "crc_src": zlib.crc32(bytes(data)) & 0xFFFFFFFF,
                        "crc_old": zlib.crc32(sak[dst:dst + length]) & 0xFFFFFFFF,
                        "crc_new": zlib.crc32(bytes(new)) & 0xFFFFFFFF})

    # Normais. Chute medio em pe (0x202 comum): esferas da Blair no lugar das da Sakura (osso 17, errado).
    first, count = NORMAL_MK_SPHERES
    add("0x202 esferas", "blair_pac", b6 + ATK_OFF + SPH_SIZE * first, SPH_SIZE * count, s6 + ATK_OFF + SPH_SIZE * first)
    # Chute forte em pe: entrada (22 bytes) e esferas da Blair.
    hk_len = box_entry_len(b_sec7, b_tab[NORMAL_HK])
    if hk_len > box_entry_len(s_sec7, s_tab[NORMAL_HK]):
        raise ValueError("entrada 0x304 da Blair maior que a da Sakura")
    add("0x304 entrada", "blair_pac", b7 + b_tab[NORMAL_HK], hk_len, s7 + s_tab[NORMAL_HK])
    first, count = NORMAL_HK_SPHERES
    add("0x304 esferas", "blair_pac", b6 + ATK_OFF + SPH_SIZE * first, SPH_SIZE * count, s6 + ATK_OFF + SPH_SIZE * first)
    # Shakunetsu: registros de dano, esfera de ataque e esfera de corpo do Akuma em slots livres da Sakura e a
    # entrada de caixas dele, reescrita para esses slots e posta no lugar da entrada do id 0x303 (liberado).
    add("shk registros", "aku_pac", a6 + REC_OFF + REC_SIZE * SHK_REC_SRC, REC_SIZE * SHK_RECS, s6 + REC_OFF + REC_SIZE * SHK_REC)
    add("shk esfera de ataque", "aku_pac", a6 + ATK_OFF + SPH_SIZE * SHK_ATK_SRC, SPH_SIZE, s6 + ATK_OFF + SPH_SIZE * SHK_ATK)
    add("shk esfera de corpo", "aku_pac", a6 + XBODY_OFF + SPH_SIZE * SHK_BODY_SRC, SPH_SIZE, s6 + XBODY_OFF + SPH_SIZE * SHK_BODY)
    e_len = box_entry_len(a_sec7, a_tab[SHK_ENTRY_SRC])
    if e_len > box_entry_len(s_sec7, s_tab[SHK_ENTRY_HOME]):
        raise ValueError("entrada do Shakunetsu maior que a do id liberado")
    head = a_sec7[a_tab[SHK_ENTRY_SRC]:a_tab[SHK_ENTRY_SRC] + 13]
    if (head[0], head[3], head[9]) != (SHK_REC_SRC, SHK_ATK_SRC, SHK_BODY_SRC):
        raise ValueError("entrada do Shakunetsu do Akuma mudou")
    add("shk entrada", "aku_pac", a7 + a_tab[SHK_ENTRY_SRC], e_len, s7 + s_tab[SHK_ENTRY_HOME],
        fix=((0, SHK_REC), (3, SHK_ATK), (9, SHK_BODY)))
    # Shungoku-Satsu de nivel 3: so o nivel de dano do registro da cena (o dano fixo, sem reducao, ja era assim)
    rec = s6 + REC_OFF + REC_SIZE * SECRET_REC
    if sak[rec + 1] != SECRET_LEVEL_OLD or sak[rec + 12] != 0x44:
        raise ValueError("registro de dano do Shungoku-Satsu mudou")
    add("secreto dano", "sak_pac", rec, 4, rec, fix=((1, SECRET_LEVEL),))
    # Chute fraco em pe (0x201): a entrada da 0x302 (que a Evil Sakura deixou de tocar) com a janela da 0x201;
    # a palavra da 0x201 (0 na Sakura) passa a apontar para ela.
    lk_off = s_tab[NORMAL_LK_HOME]
    lk_len = box_entry_len(s_sec7, lk_off)
    if s_tab[NORMAL_LK] != 0 or s_sec7[lk_off + 13:lk_off + 16] != bytes((3, 3, 0x0F)):
        raise ValueError("entrada da 0x302 da Sakura (ou a 0x201) mudou")
    add("0x201 entrada", "sak_pac", s7 + lk_off, lk_len, s7 + lk_off, fix=((14, NORMAL_LK_WINDOW),))
    words = [(SHK_ANIM, s_tab[SHK_ENTRY_HOME], 0), (SHK_ENTRY_HOME, 0, s_tab[SHK_ENTRY_HOME]),
             (NORMAL_LK, lk_off, 0)]
    return {"patches": patches, "words": words}


def box_free_ok(sak):
    """Os slots que o Shakunetsu usa estao livres na Sakura: registro de preenchimento (FF 00..) ou esfera
    zerada, e nenhuma entrada os cita."""
    s6, _s7, _tab, _sec7 = box_parts(sak)
    rec, atk, body = box_used(sak)
    bad = []
    for r in range(SHK_REC, SHK_REC + SHK_RECS):
        if r in rec or sak[s6 + REC_OFF + REC_SIZE * r:s6 + REC_OFF + REC_SIZE * (r + 1)] != b"\xff" + bytes(REC_SIZE - 1):
            bad.append(f"registro {r}")
    if SHK_ATK in atk or any(sak[s6 + ATK_OFF + SPH_SIZE * SHK_ATK:][:SPH_SIZE]):
        bad.append(f"esfera de ataque {SHK_ATK}")
    if SHK_BODY in body or any(sak[s6 + XBODY_OFF + SPH_SIZE * SHK_BODY:][:SPH_SIZE]):
        bad.append(f"esfera de corpo {SHK_BODY}")
    return bad


def box_patch_ranges(files):
    """Trechos do PAC (deslocamento, fim) que os remendos de caixas podem escrever."""
    plan = box_plan(files)
    return sorted((pt["dst"], pt["dst"] + pt["len"]) for pt in plan["patches"])


def data_layout(files, code_end):
    """Posicao de cada animacao nova: registro e pedacos de poses (quadros consecutivos copiados
    juntos). Devolve (lista de animacoes, regioes que sobraram)."""
    sak = files["sak_pac"]
    regions = ([("gap", code_end, OVL_WINDOW - SAKURA_OVL_SIZE), ("gap", -OVL_TAIL, 0)]
               + [("pac", lo, hi) for lo, hi in freed_regions(sak)])
    al = Alloc(regions)
    out = []
    todo = [(aid, src, sidx, frames, keep, NEW_FIRST + k, None)
            for k, (aid, src, sidx, frames, keep) in enumerate(NEW_ANIMS)]
    todo += [(aid, src, sidx, frames, None, slot, old) for slot, aid, src, sidx, frames, old in REPLACED_ANIMS]
    for aid, src, sidx, frames, keep, slot, old_ptr in todo:
        pac = files[src]
        g = anim_geometry(pac, sidx)
        if g["n"] != frames:
            raise ValueError(f"animacao 0x{aid:X}: {g['n']} quadros em vez de {frames}")
        n = g["n"] + 1 if keep is None else keep
        rec_len = g["len"] if keep is None else 8 + 8 * (keep + 1)    # cortada: n pares + terminador "para"
        a = dict(g, id=aid, src=src, sidx=sidx, keep=keep, frames_out=n, rec_len=rec_len, slot=slot, old=old_ptr)
        a["rec_at"] = al.take(rec_len)
        poses = anim_poses(pac, sidx, n)
        runs = []                          # quadros com poses contiguas na origem
        for p in poses:
            if runs and p[1] == runs[-1][-1][1] + runs[-1][-1][2]:
                runs[-1].append(p)
            else:
                runs.append([p])
        chunks = []
        for run in runs:
            while run:
                r = max(al.free, key=lambda x: x[2] - x[1])     # maior trecho livre
                room, used, cnt = r[2] - r[1], 0, 0
                for _k, _o, ln in run:
                    if ((used + ln + 3) & ~3) > room:
                        break
                    used += ln
                    cnt += 1
                if not cnt:
                    raise ValueError(f"sem espaco para as poses da animacao 0x{aid:X}")
                chunks.append({"first": run[0][0], "count": cnt, "src": run[0][1], "len": used,
                               "dst": (r[0], r[1])})
                r[1] += (used + 3) & ~3
                run = run[cnt:]
        a["chunks"] = chunks
        out.append(a)
    return out, al


# --- Montador MIPS (subconjunto) para as rotinas novas -------------------------------------------
REGS = {n: i for i, n in enumerate("zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 "
                                   "s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra".split())}
_I_OPS = {"addiu": 9, "slti": 10, "sltiu": 11, "andi": 12, "ori": 13, "xori": 14}
_MEM_OPS = {"lb": 0x20, "lh": 0x21, "lw": 0x23, "lbu": 0x24, "lhu": 0x25, "sb": 0x28, "sh": 0x29, "sw": 0x2B}
_R_OPS = {"addu": 0x21, "subu": 0x23, "and": 0x24, "or": 0x25, "slt": 0x2A, "sltu": 0x2B}
_SHIFTS = {"sll": 0, "srl": 2, "sra": 3}


def asm(src, base, syms):
    """Monta o texto `src` a partir de `base`. `syms`: nomes -> enderecos. Aceita rotulos "nome:",
    %hi(x)/%lo(x), x+n e as pseudo-instrucoes nop, move, b, beqz e bnez. Devolve (palavras, rotulos)."""
    items, labels, pc = [], {}, base
    for raw in src.strip().splitlines():
        line = raw.split("#")[0].strip()
        if not line:
            continue
        if line.endswith(":"):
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
        elif op in _R_OPS:
            w = (reg(a[1]) << 21) | (reg(a[2]) << 16) | (reg(a[0]) << 11) | _R_OPS[op]
        elif op in _SHIFTS:
            w = (reg(a[1]) << 16) | (reg(a[0]) << 11) | ((val(a[2]) & 31) << 6) | _SHIFTS[op]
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
        elif op == "b":
            w = (4 << 26) | branch(pc, val(a[0]))
        elif op in ("j", "jal"):
            t = val(a[0])
            if (t ^ pc) & 0xF0000000 or t & 3:
                raise ValueError(f"salto invalido para 0x{t:08X}")
            w = j_word(t, link=op == "jal")
        else:
            raise ValueError(f"instrucao nao suportada: {line}")
        words.append(w & 0xFFFFFFFF)
    return words, labels


# Rotinas novas do Hadouken no ar. Simbolos: ver Recipe._air_code.
AIR_ASM = """
# Teste do comando no ar, encadeado depois dos quatro blocos do teleporte (que caem aqui).
air_block:
    ori   v0, zero, AIR_ID          # numero do golpe para a CPU (a da Sakura nunca escolhe 0xE)
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, AIR_SLOT
    lui   a2, %hi(CMD)
    addiu a2, a2, %lo(CMD)
    jal   F_CMD
    addiu a3, sp, 0x18
    andi  v0, v0, 0xFFFF
    beqz  v0, shk_block
    ori   v1, zero, 3
    lbu   v0, 0x1513(s0)            # 3 = no ar
    nop
    bne   v0, v1, shk_block
    move  a0, s0
    ori   a1, zero, 6
    jal   F_CAN_SPECIAL
    ori   a2, zero, AIR_ID
    beqz  v0, shk_block
    nop
    jal   can_fire
    move  a0, s0
    beqz  v0, shk_block
    move  a0, s0
    jal   F_SET_STATE
    ori   a1, zero, 0x13
    j     HADOUKEN_TAIL             # grava o id, a forca e o ganho de barra como no Hadouken
    ori   v0, zero, AIR_ID

# Teste do comando do Shakunetsu (63214+P no chao), encadeado depois do Hadouken no ar. A falha passa
# pelo teste do atalho do Haru-Ichiban (haru_cmd) e cai no trecho original da Sakura (air_resume). Mesmo teste do Akuma: nao no ar, permissao de especial, magia
# livre; o fim e o do Akuma (ganho de barra 5) e nao gasta barra.
shk_block:
    ori   v0, zero, SHK_ID          # numero do golpe para a CPU (a da Sakura nunca escolhe 0xF)
    sw    v0, 0x10(sp)
    move  a0, s0
    addiu a1, s0, SHK_SLOT
    lui   a2, %hi(SHK_CMD)
    addiu a2, a2, %lo(SHK_CMD)
    jal   F_CMD
    addiu a3, sp, 0x18
    andi  v0, v0, 0xFFFF
    beqz  v0, to_haru
    ori   v1, zero, 3
    lbu   v0, 0x1513(s0)            # 3 = no ar: o Shakunetsu e de chao
    nop
    beq   v0, v1, to_haru
    move  a0, s0
    ori   a1, zero, 6
    jal   F_CAN_SPECIAL
    ori   a2, zero, SHK_ID
    beqz  v0, to_haru
    nop
    jal   can_fire
    move  a0, s0
    beqz  v0, to_haru
    move  a0, s0
    jal   F_SET_STATE
    ori   a1, zero, 0x13
    ori   v0, zero, SHK_ID          # o resto repete o fim do teste do Hadouken (0x80044D68..) com a barra do Akuma
    sb    v0, 0x1517(s0)
    lbu   v0, 0x18(sp)
    lw    v1, 0x68(s0)
    sb    v0, 0x1518(s0)
    lbu   v1, 0x1514(v1)
    ori   v0, zero, 0xFF
    beq   v1, v0, sk_exit
    nop
    lui   v0, 0x801D
    lhu   v0, 0x39C4(v0)
    nop
    beqz  v0, sk_exit
    nop
    lbu   v0, 0x1515(s0)
    j     BAR_GAIN
    addiu v0, v0, BAR_PLUS
sk_exit:
    j     DECISION_EXIT
    nop
to_haru:
    j     HARU_TEST                 # links: 214 + chute durante o Shouoken; volta em air_resume
    nop
air_resume:
    ori   v0, zero, 2               # instrucoes trocadas pelo desvio em 0x80044BD8
    sw    v0, 0x10(sp)
    j     HOOK_RESUME
    move  a0, s0

# Midare-Sakura: o comando do disco e 236 23 + chute, e o botao so vale ate 10 quadros depois do ultimo passo; quem
# termina em frente (236 236) em velocidade normal perdia o golpe. Chamada no lugar da F_CMD do teste original: le os
# dois comandos em todos os quadros, cada um no seu contador, e vale qualquer um.
midare_cmd:                         # a0..a3 e o 5o argumento (pilha) como na F_CMD; s0 = lutador
    addiu sp, sp, -0x20
    sw    ra, 0x1C(sp)
    sw    a3, 0x18(sp)
    lw    v0, 0x30(sp)              # numero do golpe para a CPU
    nop
    jal   F_CMD
    sw    v0, 0x10(sp)
    sw    v0, 0x14(sp)
    lw    a3, 0x18(sp)
    move  a0, s0
    lui   a2, %hi(MIDARE_CMD)
    addiu a2, a2, %lo(MIDARE_CMD)
    jal   F_CMD
    addiu a1, s0, MIDARE_SLOT
    lbu   v1, MIDARE_SLOT(s0)       # 0xFF = completo durante a pausa do acerto: o pedido passa para o contador do disco,
    ori   a0, zero, 0xFF            # que o jogo zera na virada de round (o novo ele nao zera)
    bne   v1, a0, mi_out
    lw    v1, 0x14(sp)
    lw    a0, MIDARE_SLOT(s0)
    sw    zero, MIDARE_SLOT(s0)
    sw    a0, 0x1358(s0)
mi_out:
    lw    ra, 0x1C(sp)
    or    v0, v0, v1
    jr    ra
    addiu sp, sp, 0x20

# v0 = 1 se ha lugar para uma magia do lado de a0 e a outra magia do lado nao esta ativa.
can_fire:
    addiu sp, sp, -0x18
    sw    ra, 0x10(sp)
    sw    s0, 0x14(sp)
    move  s0, a0
    lhu   a0, 0x70(s0)
    jal   F_PROJ_SLOT
    andi  a0, a0, 1
    beqz  v0, cf_out
    nop
    lbu   v0, 0x10BE(v0)
    lhu   a0, 0x70(s0)
    addiu v0, v0, 1
    andi  v0, v0, 1
    sll   v1, v0, 4
    addu  v1, v1, v0
    sll   v1, v1, 2
    subu  v1, v1, v0
    sll   v1, v1, 4
    addu  v1, v1, v0
    sll   v1, v1, 2                 # outra magia * 0x10C4
    andi  a0, a0, 1
    sll   v0, a0, 4
    addu  v0, v0, a0
    sll   v0, v0, 2
    subu  v0, v0, a0
    sll   v0, v0, 4
    addu  v0, v0, a0
    sll   v0, v0, 3                 # lado * 0x2188
    addu  v1, v1, v0
    lui   at, %hi(PROJ_SLOTS)
    addiu at, at, %lo(PROJ_SLOTS)
    addu  at, at, v1
    lbu   v0, 0(at)
    nop
    beqz  v0, cf_yes
    nop
    lbu   v0, 3(at)
    nop
    andi  v0, v0, 0x80
    beqz  v0, cf_out
    move  v0, zero
cf_yes:
    ori   v0, zero, 1
cf_out:
    lw    ra, 0x10(sp)
    lw    s0, 0x14(sp)
    jr    ra
    addiu sp, sp, 0x18

# No lugar de jal F_VEL quando a magia e solta (a0 = magia; 0x40 ja tem a velocidade do Hadouken).
# Magia do ar: direcao do Zanku por forca; a do chao fica sem velocidade vertical. Magia do Shakunetsu
# (dono no id SHK_ID): rapidez, duracao, raio e registro de dano do Akuma, marcada com +0xA = acertos
# (as outras magias ficam com +0xA = 0, o que o despachante do estagio 2 testa).
proj_release:
    lw    t0, 0x10B4(a0)
    sw    zero, 0x2C(a0)
    sw    zero, 0x38(a0)
    sh    zero, 0xA(a0)
    lbu   t1, 0x1517(t0)
    ori   t2, zero, AIR_ID
    beq   t1, t2, pr_air
    ori   t3, zero, SHK_ID
    bne   t1, t3, pr_go
    nop
    lbu   t1, 0x1518(t0)            # Shakunetsu: forca 0..2 (3 repete a forte)
    nop
    andi  t1, t1, 3
    sll   t1, t1, 2
    lui   t2, %hi(SHK_PROJ)
    addiu t2, t2, %lo(SHK_PROJ)
    addu  t2, t2, t1
    lw    t1, 0(t2)
    ori   t3, zero, SHK_HITS
    sw    t1, 0x40(a0)
    sh    t3, 0xA(a0)
    ori   t3, zero, SHK_LIFE
    sh    t3, 8(a0)
    ori   t3, zero, SHK_RADIUS
    sb    t3, 0x10C0(a0)
    ori   t3, zero, SHK_SPRITE
    sh    t3, 0xB4(a0)
    sh    zero, 0xE(a0)
    ori   t3, zero, SHK_REC
    sb    t3, 0x72(a0)
    j     pr_go
    nop
pr_air:
    lw    t1, 0x10(t0)              # a Sakura solta a magia 0x1700 a frente; o Zanku, 0xE00 (a mao da
    lw    t3, 0x10(a0)              # pose do Akuma): x e z do ponto de saida * 0.609
    nop                             # R3000A: o valor carregado so vale uma instrucao depois
    subu  t3, t3, t1
    sra   t4, t3, 1
    sra   t5, t3, 3
    addu  t4, t4, t5
    sra   t5, t3, 6
    subu  t4, t4, t5
    addu  t4, t4, t1
    sw    t4, 0x10(a0)
    lw    t1, 0x18(t0)
    lw    t3, 0x18(a0)
    nop
    subu  t3, t3, t1
    sra   t4, t3, 1
    sra   t5, t3, 3
    addu  t4, t4, t5
    sra   t5, t3, 6
    subu  t4, t4, t5
    addu  t4, t4, t1
    sw    t4, 0x18(a0)
    lbu   t1, 0x1518(t0)
    nop
    andi  t1, t1, 3
    sll   t1, t1, 3
    lui   t2, %hi(AIR_PROJ)
    addiu t2, t2, %lo(AIR_PROJ)
    addu  t2, t2, t1
    lw    t1, 0(t2)
    lw    t3, 4(t2)
    sw    t1, 0x40(a0)
    sw    t3, 0x2C(a0)
pr_go:
    j     F_VEL
    nop

# No lugar de jal S_ORIG_STAGE2 na jump table da magia (estado 2 = acerto): a magia do Shakunetsu
# (+0xA != 0) segue o estagio proprio; as outras, o original da Sakura.
shk_disp2:
    lhu   v0, 0xA(a0)
    nop
    bnez  v0, shk_stage2
    nop
    j     ORIG_STAGE2
    nop

# Estado de acerto da magia do Shakunetsu: copia reduzida do estado 2 do tipo 8 do Akuma
# (0x8004DADC..0x8004DC50). Cada acerto desconta um de +0xA: se sobra, pausa de 3 ticks com a
# velocidade /8 e depois volta ao voo (estado 1, velocidade *8, proximo registro de dano 62 -> 63 -> 64);
# no ultimo explode como a magia da Sakura (estado 6 e efeito).
shk_stage2:
    addiu sp, sp, -0x18
    sw    s0, 0x10(sp)
    sw    ra, 0x14(sp)
    move  s0, a0
    lbu   v1, 5(s0)
    ori   v0, zero, 1
    beqz  v1, ss_hit
    nop
    beq   v1, v0, ss_pause
    nop
    j     ss_out
    nop
ss_hit:
    lw    a0, 0x10B4(s0)            # dono
    lh    v1, 0x10BC(s0)
    lh    v0, 0x1D6(a0)
    nop
    bne   v1, v0, ss_conf
    nop
    lbu   v0, 0x1521(a0)
    lhu   v1, 0x70(a0)
    ori   v0, v0, 0x80
    ori   v1, v1, 0x4000
    sb    v0, 0x1521(a0)
    sh    v1, 0x70(a0)
ss_conf:
    jal   F_HIT_CONFIRM
    move  a0, s0
    lhu   v0, 0xA(s0)
    nop
    addiu v0, v0, -1
    sh    v0, 0xA(s0)
    sll   v0, v0, 16
    beqz  v0, ss_last
    move  a0, s0
    ori   v0, zero, 3
    sh    v0, 0xC(a0)
    lbu   v0, 5(a0)
    lw    v1, 0x40(a0)
    addiu v0, v0, 1
    sra   v1, v1, 3
    sb    v0, 5(a0)
    sw    v1, 0x40(a0)
    j     ss_vel
    nop
ss_last:
    jal   EXPLODE
    move  a0, s0
    j     ss_out
    nop
ss_pause:
    jal   F_MOVE
    move  a0, s0
    lhu   v0, 0xC(s0)
    nop
    addiu v0, v0, -1
    sh    v0, 0xC(s0)
    sll   v0, v0, 16
    bnez  v0, ss_out
    move  a0, s0
    lbu   v0, 0x10C1(a0)
    ori   v1, zero, 1
    sb    v1, 4(a0)
    sb    v1, 5(a0)
    lw    v1, 0x40(a0)
    ori   v0, v0, 2
    sb    v0, 0x10C1(a0)
    lbu   v0, 0x72(a0)
    sll   v1, v1, 3
    sw    v1, 0x40(a0)
    addiu v0, v0, 1
    sb    v0, 0x72(a0)
ss_vel:
    jal   F_VEL
    move  a0, s0
ss_out:
    lw    ra, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x18

# No lugar de jal F_MOVE na magia em voo: a magia do ar some ao chegar ao chao.
proj_move:
    addiu sp, sp, -0x18
    sw    ra, 0x10(sp)
    sw    s0, 0x14(sp)
    jal   F_MOVE
    move  s0, a0
    lw    v0, 0x2C(s0)
    nop
    beqz  v0, pm_out
    nop
    lh    v0, 0x16(s0)
    nop
    slti  v0, v0, GROUND_Y
    bnez  v0, pm_out
    nop
    lbu   v1, 0x10C1(s0)            # como no fim da duracao (estado 5: some aos poucos)
    ori   v0, zero, 5
    sb    v0, 4(s0)
    sb    zero, 5(s0)
    sb    zero, 7(s0)
    andi  v1, v1, 0xF9
    sb    v1, 0x10C1(s0)
    sw    zero, 0x2C(s0)
    addiu v0, zero, GROUND_Y
    sh    v0, 0x16(s0)
pm_out:
    lw    ra, 0x10(sp)
    lw    s0, 0x14(sp)
    jr    ra
    addiu sp, sp, 0x18

# Chamadas do handler do Akuma desviadas para cá (a0 = lutador ou magia, como na chamada original).
# No lugar de jal F_INIT_SPRITE na criacao da magia (a0 = magia + 0xC0, 0x48 acabou de ser zerado):
# a magia do ar fica inclinada na direcao em que desce, com o angulo que o Akuma usa para aquela
# forca; a do chao continua reta.
proj_tilt:
    lw    t0, 0xFF4(a0)             # dono (0x10B4 - 0xC0)
    move  t2, zero
    lbu   t1, 0x1517(t0)
    ori   t3, zero, AIR_ID
    bne   t1, t3, pt_set
    nop
    lbu   t1, 0x1518(t0)
    nop
    andi  t1, t1, 3
    sll   t1, t1, 1
    lui   t3, %hi(AIR_TILT)
    addiu t3, t3, %lo(AIR_TILT)
    addu  t3, t3, t1
    lh    t2, 0(t3)
    nop
pt_set:
    j     F_INIT_SPRITE
    sh    t2, -0x78(a0)             # 0x48 - 0xC0

w_init:                             # inicio do golpe: sem carga e sem sinal de soltar
    sw    zero, 0x13A0(a0)
    sw    zero, 0x13A4(a0)
    j     F_SET_ANIM
    sw    zero, 0x13A8(a0)
w_spawn:                            # magia nova (a0) com o indice de imagem zerado, como a Sakura faz
    j     F_SPAWN
    sb    zero, 3(a0)
w_release:                          # quadro 10: a magia da Sakura sai quando 0x13A0 != 0
    ori   t0, zero, 1
    j     F_VEL
    sw    t0, 0x13A0(a0)
"""
# --- links novos (2026-12-27): soco fraco em pe em chute fraco em pe, e Shouoken em Haru-Ichiban ---------------
# F_CHAIN(lutador, linha) troca o golpe em andamento por outro: a linha de 12 bytes diz o quadro minimo da animacao,
# o botao com a direcao (0 = nem cima nem baixo), a postura, a animacao e o id do golpe novo. Os handlers do soco
# fraco em pe, do soco fraco agachado e do chute fraco agachado (vizinhos, 81 palavras) so mudavam nas linhas; aqui os
# tres dividem uma rotina (`walk`) e o espaco que sobra recebe o atalho do Haru-Ichiban. Nao gasta o espaco livre.
#   linhas: LK em pe (nova), LP agachado e LP em pe (as originais); o LK agachado muda para CHAIN_CROUCH_LK.
#   `walk` para na linha cujo endereco termina em 0 (mascara 0xC): vale para os dois lados, `link_words` confere.
F_CHAIN = 0x8015D584
F_ANIM_STEP, F_MOVE_END = 0x8011618C, 0x80159E44
CHAIN_ROWS = 0x800431E8         # 5 linhas no disco: LP, LP agachado, as mesmas duas de novo, LK agachado
CHAIN_LEN = 12
CHAIN_CROUCH_LK = 0x80043210
CHAIN_LK_FRAME = 5              # quadro minimo do soco (o acerto dele e no 2; a cadeia em soco usa 7)
CHAIN_LK_ROW = struct.pack("<hHBxhhBx", CHAIN_LK_FRAME, 0x0400, 0, NORMAL_LK, 0, 3)
LINK_CODE, LINK_CODE_END = 0x80044618, 0x8004475C
LINK_LABELS = {"lp": 0x80044618, "walk": 0x80044624, "crouch_lp": 0x8004468C, "haru_go": 0x80044698,
               "air_hand": 0x800446E4,
               "crouch_lk": 0x80044700, "haru_cmd": 0x8004470C}
# Atalho do Haru-Ichiban: 214 + chute (a tabela do Shunpukyaku) durante o Shouoken medio ou forte que ja acertou, antes
# do ultimo acerto, que joga o adversario para cima, e so com ela no chao. O comando completo (214214 + chute) continua o original.
HARU_ID, SHOUOKEN_ID = 5, 2
HARU_SLOT = 0x136C              # registro de comando livre
HARU_BAR = 0x32
HARU_CMD = 0x8004307C           # 214 + chute
HARU_START = 0x80044A84         # fim do teste original do Haru: estado 0x13, id 5, forca e zera o comando
SHOUOKEN_LAST_HIT = 0x10        # + 2 x forca (0..2): quadro do ultimo acerto (18 no medio e 20 no forte)
# Magia presa na mao: a Sakura a poe no meio das duas palmas (matrizes em +0x784 e +0xA84 da lutadora). Na pose do ar
# (0x308) so a mao da +0xA84 vai a frente, e o meio caia no peito. air_hand troca a primeira mao pela da frente.
S_HAND_SITE = 0x80049BEC        # addiu v0,s0,0x784 (s0 = dona da magia)
HAND_BACK, HAND_FRONT = 0x784, 0xA84
LINK_ASM = """
lp:
    lui   a1, %hi(ROWS)
    j     walk
    addiu a1, a1, %lo(ROWS)
walk:                               # a0 = lutador, a1 = primeira linha
    addiu sp, sp, -0x20
    sw    s0, 0x10(sp)
    sw    s1, 0x14(sp)
    sw    ra, 0x18(sp)
    move  s1, a1
    jal   F_ANIM_STEP
    move  s0, a0
wk_row:
    move  a0, s0
    jal   F_CHAIN
    move  a1, s1
    bnez  v0, wk_out
    andi  v0, s1, 0xC
    bnez  v0, wk_row
    addiu s1, s1, 12
    lbu   v0, 0x1D5(s0)
    nop
    andi  v0, v0, 2
    beqz  v0, wk_out
    nop
    jal   F_MOVE_END
    move  a0, s0
wk_out:
    lw    ra, 0x18(sp)
    lw    s1, 0x14(sp)
    lw    s0, 0x10(sp)
    jr    ra
    addiu sp, sp, 0x20
crouch_lp:
    lui   a1, %hi(ROWS+12)
    j     walk
    addiu a1, a1, %lo(ROWS+12)
haru_go:                            # Shouoken com o comando feito: ainda antes do ultimo acerto, acertou e ha barra?
    lbu   v1, 0x1518(s0)
    lh    v0, 0x1DA(s0)
    sll   v1, v1, 1
    addiu v1, v1, LAST_HIT
    slt   v0, v0, v1
    beqz  v0, hg_out
    ori   a1, zero, 0xF
    jal   F_CAN_SPECIAL
    ori   a2, zero, HARU_ID
    beqz  v0, hg_out
    lbu   v0, 0x1515(s0)
    move  a0, s0
    sltiu v0, v0, HARU_BAR
    bnez  v0, hg_out
    nop
    j     HARU_START
    nop
hg_out:
    j     RESUME
    nop
air_hand:                           # so mexe em v0, t5 e t6: o resto esta em uso no ponto da chamada
    lbu   t5, 0x1517(s0)
    ori   t6, zero, AIR_ID
    bne   t5, t6, ah_out
    addiu v0, s0, HAND_BACK
    addiu v0, s0, HAND_FRONT
ah_out:
    jr    ra
    nop
    @crouch_lk
crouch_lk:
    lui   a1, %hi(ROW_CLK)
    j     walk
    addiu a1, a1, %lo(ROW_CLK)
haru_cmd:                           # encadeado depois do teste do Shakunetsu; le o comando em todos os quadros
    move  a0, s0
    addiu a1, s0, HARU_SLOT
    lui   a2, %hi(HARU_CMD)
    addiu a2, a2, %lo(HARU_CMD)
    jal   F_CMD
    addiu a3, sp, 0x18
    andi  v0, v0, 0xFFFF
    beqz  v0, hc_out
    lhu   v0, 0x1512(s0)            # modo 0x13 e, no byte de cima, postura 0: no ar (3) o quadro volta a 0 na descida
    ori   v1, zero, 0x13
    bne   v0, v1, hc_out
    lbu   v0, 0x1517(s0)
    ori   v1, zero, SHOUOKEN_ID
    bne   v0, v1, hc_out
    nop
    j     haru_go
    move  a0, s0
hc_out:
    j     RESUME
    nop
    @end
"""


# --- Shungoku-Satsu de nivel 3 (2027-01-01) ---------------------------------------------------------------------
# O especial secreto (id 7, handler 0x800466E8) era de uma barra: correndo (0x323, 0x32C, 0x32D), 55 de 200 de vida. Na
# Evil Sakura ele custa tres barras, tira 120 (60%) e ela desliza como no teleporte e no nivel 3 do Akuma: 0x330 na
# partida, a 0x331 no avanco e 0x332 no fim. Tudo dentro do handler original; o espaco livre nao muda.
#   avanco: 40 por quadro, constante (o do Akuma e o do Evil Ryu e 20; a corrida antiga, 32), e freia so na parada. A
#   velocidade foi escolhida pelo usuario: a 64 nao dava tempo de reagir. Quem acabou de levar um golpe (o chute fraco do
#   proprio comando) so pode ser agarrado quando se solta, ate 20 quadros depois: com 14 quadros de avanco o golpe errava.
#   O id continua 0x32C, que tem a caixa de agarrao (quadros 0..27); so o registro da animacao passa a ser o da 0x331.
#   A propria 0x331 segue sem caixas: o teleporte nao pode agarrar.
SECRET_ID = 7
SECRET_RUN = 0x2C               # indice da 0x32C, que so o secreto toca
SECRET_SPEED, SECRET_TICKS = 0x280, 0x1A    # eram 0x200 (32 por quadro) e 0x19: 27 quadros de 40 = 1080, antes 26 de 32 = 832
SECRET_BRAKE = 0x40             # freio na parada, por quadro (era 0x20): comeca na velocidade do avanco
SECRET_BOX = 0x1C               # quadros da caixa de agarrao do avanco
SECRET_REC, SECRET_LEVEL = 50, 0x1E         # registro de dano da cena; nivel 0x1E = 60 fixo (era 0x0B), aplicado duas vezes
SECRET_LEVEL_OLD = 0x0B
SECRET_CODE, SECRET_CODE_END = 0x800469B0, 0x80046A0C   # poeira e fala do fim da corrida: a 0x332 acaba antes
F_ZERO_VEL, F_DAMAGE = 0x80159F18, 0x8015C054
# (endereco, palavra original, palavra nova ou rotulo de SECRET_ASM chamado por jal)
SECRET_WORDS = ((0x80044B94, 0x2C420032, 0x2C420096),           # decisao: tres barras
                (0x80046718, 0x08011A6C, 0x08011A83),           # estado 3 comeca depois do trecho reaproveitado
                (0x8004672C, 0x08011A6C, 0x08011A83),
                (0x800467B8, 0x34050323, 0x34050330),           # partida
                (0x8004683C, 0x0C0567C6, "pay3"),               # no clarao, que debita as outras 50
                (0x800468CC, 0x34020200, 0x34020000 | SECRET_SPEED),
                (0x80046978, 0x34020200, 0x34020000 | SECRET_SPEED),
                (0x80046980, 0x2402FFE0, addiu(2, 0, -SECRET_BRAKE & 0xFFFF)),
                (0x80046948, 0x28420019, 0x28420000 | SECRET_TICKS),
                (0x8004695C, 0x3405032D, 0x34050332),           # fim
                (0x800473A4, 0x0C057015, "hit2"))               # dano da cena
SECRET_ASM = """
pay3:                               # a0 = lutadora: mais 100 de barra, com as condicoes do Akuma (0x80047F8C)
    lui   v1, 0x801D
    lbu   v1, 0x39B9(v1)
    ori   v0, zero, 5
    beq   v1, v0, py_out
    lw    v1, 0x68(a0)
    lbu   v0, 0x1515(a0)
    lbu   v1, 0x1514(v1)
    addiu v0, v0, 0x9C
    addiu v1, v1, -0xFF
    beqz  v1, py_out
    nop
    sb    v0, 0x1515(a0)
py_out:
    ori   v0, zero, 3               # o clarao do nivel 3 e vermelho, como o do Akuma (0x80047E5C)
    j     F_ZERO_VEL
    sb    v0, 0x1516(a0)
hit2:                               # s1 = a0 = adversario: o mesmo dano duas vezes
    addiu sp, sp, -0x18
    sw    ra, 0x10(sp)
    jal   F_DAMAGE
    nop
    lw    ra, 0x10(sp)
    move  a0, s1
    j     F_DAMAGE
    addiu sp, sp, 0x18
"""


def secret_words(side):
    """[(endereco do lado, palavra original, palavra nova)] do Shungoku-Satsu de nivel 3."""
    d = SIDE_DELTA * side
    words, labels = asm(SECRET_ASM, SECRET_CODE + d, {"F_ZERO_VEL": F_ZERO_VEL, "F_DAMAGE": F_DAMAGE})
    if len(words) != (SECRET_CODE_END - SECRET_CODE) // 4:
        raise ValueError("Shungoku-Satsu: tamanho diferente do trecho reaproveitado")
    out = []
    for addr, old, new in SECRET_WORDS:
        if isinstance(new, str):
            new = j_word(labels[new], link=True)
        elif old >> 26 == 2:                    # saltos dentro do overlay: do lado 2 somam a diferenca
            old, new = old + d // 4, new + d // 4
        out.append((addr + d, old, new))
    return out, [(SECRET_CODE + d + 4 * k, w) for k, w in enumerate(words)]


def link_words(side, resume):
    """As 81 palavras dos tres handlers de golpe fraco de um lado, com a rotina comum e o atalho do Haru-Ichiban.
    `resume`: para onde o teste do atalho volta (air_resume)."""
    d = SIDE_DELTA * side
    rows = [CHAIN_ROWS + d + CHAIN_LEN * k for k in range(3)]
    if [bool(r & 0xC) for r in rows] != [True, True, False] or (CHAIN_CROUCH_LK + d) & 0xC:
        raise ValueError("linhas da cadeia: a mascara 0xC nao marca a ultima")
    syms = {"F_CHAIN": F_CHAIN, "F_ANIM_STEP": F_ANIM_STEP, "F_MOVE_END": F_MOVE_END, "F_CMD": F_CMD,
            "F_CAN_SPECIAL": F_CAN_SPECIAL, "ROWS": rows[0], "ROW_CLK": CHAIN_CROUCH_LK + d, "RESUME": resume,
            "HARU_ID": HARU_ID, "HARU_SLOT": HARU_SLOT, "HARU_BAR": HARU_BAR, "HARU_CMD": HARU_CMD + d,
            "HARU_START": HARU_START + d, "SHOUOKEN_ID": SHOUOKEN_ID, "LAST_HIT": SHOUOKEN_LAST_HIT, "AIR_ID": AIR_ID, "HAND_BACK": HAND_BACK, "HAND_FRONT": HAND_FRONT}
    # @rotulo = completa com nop ate o endereco fixo da entrada seguinte
    src, count = [], 0
    for line in LINK_ASM.strip().splitlines():
        text = line.split("#")[0].strip()
        if text.startswith("@"):
            room = (LINK_LABELS.get(text[1:], LINK_CODE_END) - LINK_CODE) // 4 - count
            if room < 0:
                raise ValueError(f"links: sem espaco antes de {text[1:]}")
            src += ["nop"] * room
            count += room
        elif text:
            src.append(text)
            count += not text.endswith(":")
    words, labels = asm("\n".join(src), LINK_CODE + d, syms)
    for name, addr in LINK_LABELS.items():
        if labels[name] != addr + d:
            raise ValueError(f"links: rotulo {name} em 0x{labels[name]:08X}")
    if len(words) != (LINK_CODE_END - LINK_CODE) // 4:
        raise ValueError("links: tamanho diferente do original")
    return words


# (endereco no Akuma, palavra original, palavra nova ou simbolo) para o handler copiado.
A_HANDLER_PATCHES = (
    (0x80046EF4, 0x24A50316, ("ori", "a1", AIR_ANIM)),       # addiu a1,a1,0x316 (animacao por forca)
    (0x80046EF8, 0x0C04555D, ("jal", "w_init")),              # jal 0x80115574
    (0x80046FF8, 0x92071518, 0x00003821),                     # lbu a3,0x1518(s0) -> move a3,zero
    (0x80046FFC, 0x0C0538F1, ("jal", "w_spawn")),             # jal 0x8014e3c4
    (0x80047000, 0x34060001, ("ori", "a2", S_PROJ_TYPE)),     # tipo 1 (Zanku) -> 0xE (Sakura)
    (0x80047030, 0x3C018004, ("hi", "A_VEL")),
    (0x80047034, 0x24213130, ("lo", "A_VEL")),
    (0x80047058, 0x3C018004, ("hi", "A_VEL+4")),
    (0x8004705C, 0x24213134, ("lo", "A_VEL+4")),
    (0x80047074, 0x0C0567A4, ("jal", "w_release")),           # jal 0x80159e90
    (0x8004707C, 0x34060014, ("ori", "a2", AIR_VOICE)),       # voz 0x14 -> 0x18
    (0x800470C0, 0x24A50319, ("ori", "a1", AIR_ANIM)),        # addiu a1,a1,0x319
    (0x800470EC, 0x2842000B, 0x00001021),                     # sem cancelamento em golpe no ar
)


# Handler do Shakunetsu (id 5 do Akuma, 174 palavras). (endereco no Akuma, palavra original, nova).
# A especificacao citava a 3a troca da animacao em 0x80046CA8 (e o jal 0x801157a4); a palavra
# `addiu a1,a1,0x313` esta no delay slot, em 0x80046CAC.
SHK_HANDLER_PATCHES = (
    (0x80046C64, 0x24A50313, ("ori", "a1", SHK_ANIM)),       # addiu a1,a1,0x313 (animacao por forca)
    (0x80046C68, 0x0C04555D, ("jal", "w_init")),              # jal 0x80115574 (zera 0x13A0/0x13A4/0x13A8)
    (0x80046C70, 0x34060019, ("ori", "a2", SHK_VOICE)),       # voz 0x19 -> 0x06 (rosnado)
    (0x80046CAC, 0x24A50313, ("ori", "a1", SHK_ANIM)),
    (0x80046CDC, 0x3C018004, ("hi", "SHK_LEN")),              # lui at,0x8004 ; addiu at,at,0x33f0
    (0x80046CE0, 0x242133F0, ("lo", "SHK_LEN")),
    (0x80046D98, 0x90A71518, 0x00003821),                     # lbu a3,0x1518(a1) -> move a3,zero
    (0x80046D9C, 0x0C0538F1, ("jal", "w_spawn")),             # jal 0x8014e3c4
    (0x80046DA0, 0x34060008, ("ori", "a2", SHK_TYPE)),        # tipo 8 (Shakunetsu) -> 0xE (Sakura)
    (0x80046DF4, 0x24A50313, ("ori", "a1", SHK_ANIM)),
)


def handler_map(ranges, addr):
    """Endereco no handler do Akuma -> deslocamento na copia (os trechos ficam juntos)."""
    off = 0
    for lo, hi in ranges:
        if lo <= addr < hi:
            return off + addr - lo
        off += hi - lo
    return None


def a_handler_map(addr):
    return handler_map(A_HANDLER, addr)


A_HANDLER_LEN = sum(hi - lo for lo, hi in A_HANDLER)
SHK_HANDLER_LEN = sum(hi - lo for lo, hi in SHK_HANDLER)
CODE_SYMS = ("AIR_ID", "AIR_SLOT", "CMD", "HADOUKEN_TAIL", "HOOK_RESUME", "PROJ_SLOTS", "AIR_PROJ", "AIR_TILT",
             "F_INIT_SPRITE", "F_CMD", "F_CAN_SPECIAL", "F_SET_STATE", "F_PROJ_SLOT", "F_SPAWN", "F_SET_ANIM",
             "F_VEL", "F_MOVE", "SHK_ID", "SHK_SLOT", "SHK_CMD", "SHK_PROJ", "SHK_HITS", "SHK_LIFE", "SHK_RADIUS",
             "SHK_SPRITE", "SHK_REC", "BAR_GAIN", "BAR_PLUS", "DECISION_EXIT", "ORIG_STAGE2", "EXPLODE",
             "F_HIT_CONFIRM", "HARU_TEST", "MIDARE_SLOT", "MIDARE_CMD")
# rotulos do montador que ficam locais (nao entram em `code`)
LOCAL_LABELS = ("mi_", "cf_", "pr_", "pm_", "pt_", "to_haru", "sk_", "ss_")


def code_layout(files):
    """Posicao (a partir do fim do overlay) de cada rotina nova, logo depois do teleporte:
    rotina da vitoria, rotinas montadas, tabela da magia no ar, velocidades do Akuma, tabelas do
    Shakunetsu, handler do Hadouken no ar e handler do Shakunetsu."""
    dummy = {k: 0 for k in CODE_SYMS}
    dummy["GROUND_Y"] = GROUND_Y
    words, labels = asm(AIR_ASM, 0, dummy)
    off = G_END
    code = {"win_stub": off}
    off += 4 * len(win_stub())
    code["air_asm"] = off
    code.update({k: off + v for k, v in labels.items() if not k.startswith(LOCAL_LABELS)})
    off += 4 * len(words)
    code["air_proj"] = off
    off += 32
    code["a_vel"] = off
    off += 24
    code["air_tilt"] = off
    off += 8
    code["shk_proj"] = off              # velocidade (0x40) da magia do Shakunetsu por forca (4 palavras)
    off += 16
    code["shk_len"] = off               # quadro em que o golpe pula para o fim, por forca (4 bytes)
    off += SHK_LEN_LEN
    code["shk_cmd"] = off               # tabela de comando 63214+P
    off += SHK_CMD_LEN
    code["midare_tab"] = off            # tabela de comando 236236 + chute
    off += len(MIDARE_CMD)
    code["air_handler"] = off
    off += A_HANDLER_LEN
    code["shk_handler"] = off
    off += SHK_HANDLER_LEN
    return code, off


def shk_proj_table(files):
    """Velocidade (0x40) da magia do Shakunetsu por forca (tipo 8 do executavel), com a 4a entrada igual a
    forte. Confere tambem duracao, raio e registro de dano das tres linhas."""
    exe = files["exe"]
    e32 = lambda a: u32(exe, 0x800 + a - EXE_BASE)                      # noqa: E731
    row = e32(EXE_PROJ_PARAMS + 4 * 8)
    out = [e32(row + 8 * k) for k in range(3)]
    for k in range(3):
        meta = e32(row + 8 * k + 4)
        if (meta & 0xFFFF, (meta >> 16) & 0xFF, meta >> 24) != (SHK_LIFE, SHK_REC_SRC, SHK_RADIUS):
            raise ValueError(f"magia do Shakunetsu: linha {k} do executavel mudou (0x{meta:08X})")
    return tuple(out) + (out[-1],)


def air_proj_table(files):
    """Velocidade (0x40) e vy da magia no ar por forca: direcao do Zanku com a rapidez do Hadouken
    sem carga da Sakura (mesma duracao, entao o mesmo percurso)."""
    import math
    exe, aku = files["exe"], files["aku_ovl"]
    e32 = lambda a: u32(exe, 0x800 + a - EXE_BASE)                      # noqa: E731
    zanku = e32(EXE_PROJ_PARAMS + 4 * A_PROJ_TYPE)
    sak = e32(EXE_PROJ_PARAMS + 4 * S_PROJ_TYPE)
    sak_speed = struct.unpack("<i", struct.pack("<I", e32(sak)))[0]
    out = []
    for k in range(3):
        sp = struct.unpack("<i", struct.pack("<I", e32(zanku + 8 * k)))[0]
        vy = struct.unpack_from("<i", aku, A_PROJ_VY - OVL_BASE[0] + 4 * k)[0]
        vx_px, vy_px = sp / 16.0, vy / 65536.0
        scale = (sak_speed / 16.0) / math.hypot(vx_px, vy_px)
        out.append((round(sp * scale), -round(vy * scale)))     # vy < 0: desce (y cresce para baixo)
    return tuple(out)


def win_stub():
    """v0 = 1 se a partida nao esta decidida (vitoria de round), 0 se esta (vitoria da luta)."""
    hi, lo = hi_lo(MATCH_STATE)
    return (lui(V0, hi),
            0x94000000 | (V0 << 21) | (V0 << 16) | lo,              # lhu v0,lo(v0)
            0,                                                       # nop (atraso da carga no R3000A)
            (V0 << 16) | (V0 << 11) | (MATCH_DECIDED_SHIFT << 6) | 2,  # srl v0,v0,10
            0x03E00008,                                              # jr ra
            0x38000000 | (V0 << 21) | (V0 << 16) | 1)               # xori v0,v0,1 (delay slot)


class Recipe:
    """Operacoes de um lado. Cada op e uma tupla:
       ("copy", fonte, offset, tamanho, destino, crc32)
       ("ramcopy", origem, tamanho, destino)            copia RAM -> RAM (palavras)
       ("w32", endereco, novo, antigo|None)             antigo confere o estado sem o mod
       ("rebase", endereco, quantidade, delta)          soma delta a `quantidade` palavras, passo 8
    """

    def __init__(self, side, files):
        self.side = side
        self.files = files
        self.ops = []
        self.d = SIDE_DELTA * side
        self.gap = OVL_BASE[side] + SAKURA_OVL_SIZE
        self.pac = PAC_BASE[side]
        self.bank = self.pac + PAC_BANK
        self.code, self.code_end = code_layout(files)
        self.code = {k: self.g(v) for k, v in self.code.items()}
        self.layout, self.alloc = data_layout(files, self.code_end)
        self._build()

    # helpers ------------------------------------------------------------------------------
    def g(self, off):
        return self.gap + off

    def at(self, loc):
        """("gap", deslocamento) ou ("pac", deslocamento no PAC) -> endereco deste lado."""
        kind, off = loc
        return (self.gap if kind == "gap" else self.pac) + off

    def air_syms(self):
        c, d = self.code, self.d
        return {"AIR_ID": AIR_ID, "AIR_SLOT": AIR_SLOT, "CMD": S_HADOUKEN_CMD + d,
                "HADOUKEN_TAIL": S_HADOUKEN_TAIL + d, "HOOK_RESUME": S_HOOK_RESUME + d,
                "PROJ_SLOTS": PROJ_SLOTS, "AIR_PROJ": c["air_proj"], "GROUND_Y": GROUND_Y,
                "AIR_TILT": c["air_tilt"], "F_INIT_SPRITE": F_INIT_SPRITE,
                "F_CMD": F_CMD, "F_CAN_SPECIAL": F_CAN_SPECIAL, "F_SET_STATE": F_SET_STATE,
                "F_PROJ_SLOT": F_PROJ_SLOT, "F_SPAWN": F_SPAWN, "F_SET_ANIM": F_SET_ANIM,
                "F_VEL": F_VEL, "F_MOVE": F_MOVE,
                "SHK_ID": SHK_ID, "SHK_SLOT": SHK_SLOT, "SHK_CMD": c["shk_cmd"], "SHK_PROJ": c["shk_proj"],
                "SHK_HITS": SHK_HITS, "SHK_LIFE": SHK_LIFE, "SHK_RADIUS": SHK_RADIUS,
                "SHK_SPRITE": SHK_RADIUS + 0x2C, "SHK_REC": SHK_REC, "BAR_GAIN": S_BAR_GAIN + d,
                "BAR_PLUS": BAR_GAIN, "DECISION_EXIT": S_EXIT + d, "ORIG_STAGE2": S_ORIG_STAGE2 + d,
                "EXPLODE": S_EXPLODE + d, "F_HIT_CONFIRM": F_HIT_CONFIRM,
                "HARU_TEST": LINK_LABELS["haru_cmd"] + d, "MIDARE_SLOT": MIDARE_SLOT, "MIDARE_CMD": c["midare_tab"]}

    def copy_handler(self, ranges, patches, dest, symtab):
        """Copia um handler do overlay do Akuma para `dest` (palavras do overlay do Akuma sem ajuste
        sao proibidas): desvios e saltos internos relocados, saltos para o executavel mantidos,
        `patches` aplicados. symtab: nome -> endereco, para os pares hi/lo e os saltos novos."""
        aku = self.files["aku_ovl"]
        for lo, hi in ranges:
            self.copy("aku_ovl", lo - OVL_BASE[0], hi - lo, dest + handler_map(ranges, lo))
        patched = {}
        for addr, old, new in patches:
            if u32(aku, addr - OVL_BASE[0]) != old:
                raise ValueError(f"Akuma: palavra inesperada em 0x{addr:08X}")
            if isinstance(new, int):
                word = new
            elif new[0] == "ori":
                word = ori(REGS[new[1]], 0, new[2])
            elif new[0] == "jal":
                word = j_word(self.code[new[1]], link=True)
            else:
                name, _, plus = new[1].partition("+")
                hh, ll = hi_lo(symtab[name] + (int(plus) if plus else 0))
                word = lui(AT, hh) if new[0] == "hi" else addiu(AT, AT, ll)
            patched[addr] = word
        for lo, hi in ranges:
            for a in range(lo, hi, 4):
                w = u32(aku, a - OVL_BASE[0])
                dst = dest + handler_map(ranges, a)
                op = w >> 26
                if a in patched:
                    word = patched[a]
                elif op in (2, 3):
                    tgt = (a & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                    if handler_map(ranges, tgt) is not None:
                        word = j_word(dest + handler_map(ranges, tgt), link=op == 3)
                    elif EXE_BASE <= tgt < 0x801C0000:
                        continue
                    else:
                        raise ValueError(f"Akuma: salto sem destino conhecido em 0x{a:08X}")
                elif op in (1, 4, 5, 6, 7):
                    off = w & 0xFFFF
                    tgt = a + 4 + ((off - 0x10000 if off & 0x8000 else off) << 2)
                    m = handler_map(ranges, tgt)
                    if m is None:
                        raise ValueError(f"Akuma: desvio para fora da copia em 0x{a:08X}")
                    new_off = ((dest + m) - (dst + 4)) >> 2
                    word = (w & 0xFFFF0000) | (new_off & 0xFFFF)
                elif op == 15 and (w & 0xFFFF) in (0x8004, 0x8005):
                    raise ValueError(f"Akuma: endereco do overlay sem ajuste em 0x{a:08X}")
                else:
                    continue
                if word != w:
                    self.w32(dst, word)

    def _air_code(self):
        """Rotinas montadas, tabelas e os handlers copiados do Akuma (Zanku e Shakunetsu) com os ajustes."""
        words, labels = asm(AIR_ASM, self.code["air_asm"], self.air_syms())
        for k, w in enumerate(words):
            self.w32(self.code["air_asm"] + 4 * k, w)
        for name in ("air_block", "shk_block", "can_fire", "midare_cmd", "proj_release", "shk_disp2", "shk_stage2",
                     "proj_move", "proj_tilt", "w_init", "w_spawn", "w_release"):
            if labels[name] != self.code[name]:
                raise ValueError(f"rotulo {name} fora do lugar")
        table = air_proj_table(self.files)
        for k, (speed, vy) in enumerate(table + table[-1:]):          # 4a entrada = forte
            self.w32(self.code["air_proj"] + 8 * k, speed)
            self.w32(self.code["air_proj"] + 8 * k + 4, vy)
        self.copy("aku_ovl", A_VEL - OVL_BASE[0], 24, self.code["a_vel"])
        self.copy("aku_ovl", A_TILT - OVL_BASE[0], 8, self.code["air_tilt"])
        for k, speed in enumerate(shk_proj_table(self.files)):
            self.w32(self.code["shk_proj"] + 4 * k, speed)
        self.copy("aku_ovl", SHK_LEN_SRC - OVL_BASE[0], SHK_LEN_LEN, self.code["shk_len"])
        self.copy("aku_ovl", SHK_CMD_SRC - OVL_BASE[0], SHK_CMD_LEN, self.code["shk_cmd"])
        for k, w in enumerate(struct.unpack("<5I", MIDARE_CMD)):
            self.w32(self.code["midare_tab"] + 4 * k, w)
        syms = {"A_VEL": self.code["a_vel"], "SHK_LEN": self.code["shk_len"]}
        self.copy_handler(A_HANDLER, A_HANDLER_PATCHES, self.code["air_handler"], syms)
        self.copy_handler(SHK_HANDLER, SHK_HANDLER_PATCHES, self.code["shk_handler"], syms)

    def copy(self, src, off, length, dst):
        data = self.files[src][off:off + length]
        if len(data) != length:
            raise ValueError(f"copia fora do arquivo {src}: 0x{off:X}+0x{length:X}")
        self.ops.append(("copy", src, off, length, dst, zlib.crc32(data) & 0xFFFFFFFF))

    def w32(self, addr, new, old=None):
        self.ops.append(("w32", addr, new & 0xFFFFFFFF, old))

    def pair(self, addr, reg, target, src_reg=None):
        """lui reg,hi ; addiu reg,reg,lo em addr e addr+4."""
        h, lo = hi_lo(target)
        self.w32(addr, lui(reg, h))
        self.w32(addr + 4, addiu(reg, reg, lo))

    def _box_data(self, box):
        """Caixas e registros dos normais e do Shakunetsu (so bytes das fontes, copiados em trechos do
        mesmo tipo de dado, com o CRC do que eles trocam) e os ponteiros da tabela de entradas."""
        plan = box_plan(self.files)
        for pt in plan["patches"]:
            dst = self.pac + pt["dst"]
            self.ops.append(("crc", dst, pt["len"], pt["crc_old"], pt["crc_new"]))
            self.ops.append(("patch", pt["src"], pt["soff"], pt["len"], dst, pt["crc_src"]))
            for off, val in pt["fix"]:
                self.ops.append(("w8", dst + off, val))
        for bid, new, old in plan["words"]:
            self.w32(box + (bid & 0x3FF) * 4, new, old)

    # receita ------------------------------------------------------------------------------
    def _build(self):
        ro = lambda a: a - OVL_BASE[0]          # endereco do Ryu -> offset no arquivo  # noqa: E731
        sak = self.files["sak_ovl"][self.side]

        # 1. Dados do teleporte.
        self.copy("ryu_ovl", ro(R_CMD), R_CMD_LEN, self.g(G_CMD))
        self.copy("ryu_ovl", ro(R_PARAMS), R_PARAMS_LEN, self.g(G_PARAMS))
        self.copy("ryu_ovl", ro(R_SCRIPT), R_SCRIPT_LEN, self.g(G_SCRIPT))

        # 2. Trecho de decisao (quatro blocos) + volta para a rotina da Sakura.
        dec = self.g(G_DECISION)
        self.copy("ryu_ovl", ro(R_DECISION), R_DECISION_LEN, dec)
        for k, pos in enumerate((0x10, 0x78, 0xE4, 0x150)):
            self.pair(dec + pos, A2, self.g(G_CMD) + 12 * k)
        for pos in (0x60, 0xCC, 0x138, 0x1A4):
            self.w32(dec + pos, j_word(S_EXIT + self.d))
        stub = self.g(G_STUB)                                # segue para o teste do Hadouken no ar,
        self.w32(stub + 0, j_word(self.code["air_block"]))   # que devolve o controle a 0x80044BE0
        self.w32(stub + 4, 0)

        # 3. Handler por quadro.
        h = self.g(G_HANDLER)
        self.copy("ryu_ovl", ro(R_HANDLER), R_HANDLER_LEN, h)
        for pos in (0x30, 0x44):
            self.w32(h + pos, j_word(h + 0x278))
        for pos in (0x1E8, 0x270):
            self.w32(h + pos, j_word(h + 0x2B4))
        self.pair(h + 0xE0, A1, self.g(G_SCRIPT))
        for k, pos in enumerate((0x138, 0x15C, 0x188, 0x1A0)):
            self.pair(h + pos, AT, self.g(G_PARAMS) + 4 * k)
        self.w32(h + 0x1E0, j_word(S_SPAWN + self.d, link=True))
        for pos, anim in ((0xD0, S_ANIMS[0]), (0x104, S_ANIMS[0]), (0x1C8, S_ANIMS[1]),
                          (0x260, S_ANIMS[2])):
            self.w32(h + pos, ori(A1, 0, anim))

        # 4. Tabela de handlers do estado 0x13: 9 da Sakura + teleporte nos ids 0xA..0xD.
        tab = self.g(G_HANDLERS)
        self.ops.append(("ramcopy", S_HANDLERS + self.d, S_HANDLERS_N * 4, tab))
        self.w32(tab + 9 * 4, u32(sak, S_HANDLERS - OVL_BASE[0]))      # id 9: sem uso
        for i in TELEPORT_IDS:
            self.w32(tab + i * 4, h)
        self.w32(tab + AIR_ID * 4, self.code["air_handler"])          # Hadouken no ar
        self.w32(tab + SHK_ID * 4, self.code["shk_handler"])          # Shakunetsu

        # 5. Animacoes: registro 0 da Sakura sai do lugar para o indice crescer tres entradas.
        self.copy("sak_pac", PAC_BANK + S_REC0_OFF, S_REC0_LEN, self.g(G_REC0))
        self.copy("ryu_pac", PAC_BANK + R_REC_OFF, R_REC_LEN, self.g(G_RECS))
        self.copy("ryu_pac", PAC_BANK + R_POSE_OFF, R_POSE_LEN, self.g(G_POSES))
        delta = (self.g(G_POSES) - self.bank - R_POSE_OFF) & 0xFFFFFFFF
        for off, frames in R_REC:
            self.ops.append(("rebase", self.g(G_RECS) + off + 8 + 4, frames + 1, delta))

        # 5b. Codigo novo (rotina da vitoria e Hadouken no ar) e as cinco animacoes novas (Ryu,
        # Kairi e o Zanku do Akuma): registro com terminador (e operando de salto), poses em pedacos
        # na area livre e nos trechos liberados do PAC, ponteiros das poses rebaseados.
        for k, word in enumerate(win_stub()):
            self.w32(self.code["win_stub"] + 4 * k, word)
        self._air_code()
        new_idx = {(a["src"], a["sidx"]): a["slot"] for a in self.layout if a["old"] is None}
        for a in self.layout:
            dst_rec = self.at(a["rec_at"])
            if a["keep"] is None:
                self.copy(a["src"], a["rec"], a["len"], dst_rec)
            else:                           # cortada: os primeiros pares e um terminador "para"
                self.copy(a["src"], a["rec"], 8 + 8 * a["keep"], dst_rec)
                self.w32(dst_rec, (u32(self.files[a["src"]], a["rec"]) & 0xFFFF0000) | (a["keep"] - 1))
                self.w32(dst_rec + 8 + 8 * a["keep"], 0)
                self.w32(dst_rec + 8 + 8 * a["keep"] + 4, TERM_STOP)
            for c in a["chunks"]:
                dst = self.at(c["dst"])
                self.copy(a["src"], PAC_BANK + c["src"], (c["len"] + 3) & ~3, dst)
                delta = (dst - self.bank - c["src"]) & 0xFFFFFFFF
                self.ops.append(("rebase", dst_rec + 8 + 8 * c["first"] + 4, c["count"], delta))
            if a["jump"]:
                tgt = (a["src"], a["target"] & 0xFF)
                self.w32(dst_rec + 8 + 8 * (a["n"] + 2) + 4, 0x300 | new_idx[tgt], None)

        # 6. Remendos no que o jogo carregou (so depois de a area livre estar pronta).
        rel = lambda a: (a - self.bank) & 0xFFFFFFFF   # noqa: E731
        box = self.pac + u32(self.files["sak_pac"], PAC_W_BOX)
        for k in range(3):
            self.w32(box + (S_ANIMS[k] & 0x3FF) * 4, 0, S_BOX_OLD[k])
        sak_pac = self.files["sak_pac"]
        for bid in BOX_WORDS:               # ids novos sem caixas, como no Ryu (guarda: valor do disco)
            self.w32(box + (bid & 0x3FF) * 4, 0, u32(sak_pac, u32(sak_pac, PAC_W_BOX) + (bid & 0x3FF) * 4))
        self._box_data(box)
        for a in self.layout:               # indices novos (sem guarda) e o indice trocado (guarda: valor do disco)
            self.w32(self.bank + a["slot"] * 4, rel(self.at(a["rec_at"])), a["old"])
        self.w32(self.bank + NEW_TOTAL * 4, SENTINEL, None)
        # Animacoes liberadas: o indice passa a apontar para uma animacao nova valida.
        by_id = {a["id"]: a for a in self.layout}
        for idx, target in FREED_ANIMS.items():
            self.w32(self.bank + idx * 4, rel(self.at(by_id[target]["rec_at"])), bank_offsets(sak_pac)[idx])
        for k, (off, _frames) in enumerate(R_REC):
            self.w32(self.bank + (S_ANIM_COUNT + k) * 4, rel(self.g(G_RECS) + off), None)
        self.w32(self.bank, rel(self.g(G_REC0)), S_REC0_OFF)
        o = S_DISPATCH - OVL_BASE[0]
        hh, lo = hi_lo(tab)
        self.w32(S_DISPATCH + self.d, lui(AT, hh), u32(sak, o))
        self.w32(S_DISPATCH + self.d + 4, addiu(AT, AT, lo), u32(sak, o + 4))
        o = S_HOOK - OVL_BASE[0]
        self.w32(S_HOOK + self.d + 4, 0, u32(sak, o + 4))                  # nop no delay slot
        self.w32(S_HOOK + self.d, j_word(dec), u32(sak, o))
        # Cenas de pose: ids novos e o teste de partida decidida no lugar do sorteio.
        for addr, anim_id in ((PATCH_FLASH, 0x333), (PATCH_FINAL, 0x334), (PATCH_WIN_FIGHT, 0x333),
                              (PATCH_WIN_ROUND, 0x335)):
            old = u32(sak, addr - OVL_BASE[0])
            self.w32(addr + self.d, ori(A1, 0, anim_id), old)
        old = u32(sak, PATCH_WIN_TRIGGER - OVL_BASE[0])
        self.w32(PATCH_WIN_TRIGGER + self.d, ori(V0, 0, 0x336), old)
        old = u32(sak, PATCH_RAND - OVL_BASE[0])
        self.w32(PATCH_RAND + self.d, j_word(self.code["win_stub"], link=True), old)
        # Magia da Sakura: velocidade ao soltar (direcao do Zanku no ar e rapidez do Shakunetsu), chegada
        # ao chao e o estado de acerto (o despachante manda a magia marcada do Shakunetsu para o estagio proprio).
        for addr, name, target in ((S_PROJ_RELEASE, "proj_release", F_VEL), (S_PROJ_MOVE, "proj_move", F_MOVE),
                                   (S_PROJ_INIT, "proj_tilt", F_INIT_SPRITE),
                                   (S_STAGE2_SITE, "shk_disp2", S_ORIG_STAGE2 + self.d),
                                   (MIDARE_SITE, "midare_cmd", F_CMD)):
            self.w32(addr + self.d, j_word(self.code[name], link=True), j_word(target, link=True))
        # Normais: ids da tabela de ataque (palavras de dois ids; guarda: palavra original)
        for addr, old, new in NORMAL_WORDS:
            if u32(sak, addr - OVL_BASE[0]) != old:
                raise ValueError(f"Sakura: palavra inesperada da tabela de normais em 0x{addr:08X}")
            self.w32(addr + self.d, new, old)
        # Links novos: linhas da cadeia e os tres handlers de golpe fraco (guarda: cada palavra que muda)
        rows = [sak[CHAIN_ROWS - OVL_BASE[0] + CHAIN_LEN * k:][:CHAIN_LEN] for k in range(5)]
        if rows[0:2] != rows[2:4]:
            raise ValueError("Sakura: as linhas de cadeia dos dois socos fracos deixaram de ser iguais")
        for addr, words in ((CHAIN_ROWS, struct.unpack("<3I", CHAIN_LK_ROW)),
                            (CHAIN_CROUCH_LK, struct.unpack("<3I", rows[4])),
                            (LINK_CODE, link_words(self.side, self.code["air_resume"]))):
            for k, new in enumerate(words):
                old = u32(sak, addr - OVL_BASE[0] + 4 * k)
                if new != old:
                    self.w32(addr + self.d + 4 * k, new, old)
        # Shungoku-Satsu de nivel 3: palavras do handler, rotinas no trecho reaproveitado, avanco com a 0x331 e dano
        words, code = secret_words(self.side)
        for addr, old, new in words:
            if u32(sak, addr - self.d - OVL_BASE[0]) != old:
                raise ValueError(f"Sakura: palavra inesperada do Shungoku-Satsu em 0x{addr:08X}")
            self.w32(addr, new, old)
        for addr, new in code:
            self.w32(addr, new, u32(sak, addr - self.d - OVL_BASE[0]))
        self.w32(self.bank + SECRET_RUN * 4, rel(self.g(G_RECS) + R_REC[1][0]), bank_offsets(sak_pac)[SECRET_RUN])
        # Magia do ar na palma da mao da frente enquanto ela segura
        self.w32(S_HAND_SITE + self.d, j_word(LINK_LABELS["air_hand"] + self.d, link=True), addiu(V0, REGS["s0"], HAND_BACK))
        # Vida do Akuma: a tabela de reducao de dano dele no lugar da da Sakura (guarda: palavra da Sakura)
        aku = self.files["aku_ovl"]
        if u32(sak, OVL_ENTRY_DEFENSE - OVL_BASE[0]) != S_DEFENSE + self.d or u32(aku, OVL_ENTRY_DEFENSE - OVL_BASE[0]) != A_DEFENSE:
            raise ValueError("entrada +0x34 (tabela de defesa) da Sakura ou do Akuma mudou")
        for k in range(0, DEFENSE_LEN, 4):
            self.w32(S_DEFENSE + self.d + k, u32(aku, A_DEFENSE - OVL_BASE[0] + k), u32(sak, S_DEFENSE - OVL_BASE[0] + k))

    # aplicacao sobre uma imagem de memoria (dict endereco -> bytearray) ---------------------
    def apply(self, mem):
        for op in self.ops:
            if op[0] == "copy":
                _, src, off, length, dst, crc = op
                data = self.files[src][off:off + length]
                assert zlib.crc32(data) & 0xFFFFFFFF == crc
                mem.write(dst, data)
            elif op[0] == "ramcopy":
                _, src, length, dst = op
                mem.write(dst, mem.read(src, length))
            elif op[0] == "w32":
                _, addr, new, old = op
                cur = mem.r32(addr)
                if old is not None and cur not in (old, new):
                    raise ValueError(f"guarda falhou em 0x{addr:08X}: 0x{cur:08X}, esperado 0x{old:08X}")
                mem.w32(addr, new)
            elif op[0] == "rebase":
                _, addr, count, delta = op
                for k in range(count):
                    mem.w32(addr + 8 * k, (mem.r32(addr + 8 * k) + delta) & 0xFFFFFFFF)
            elif op[0] == "crc":
                _, addr, length, crc_old, crc_new = op
                if zlib.crc32(mem.read(addr, length)) & 0xFFFFFFFF not in (crc_old, crc_new):
                    raise ValueError(f"guarda de CRC falhou em 0x{addr:08X}+0x{length:X}")
            elif op[0] == "patch":
                _, src, off, length, dst, crc = op
                data = self.files[src][off:off + length]
                assert zlib.crc32(data) & 0xFFFFFFFF == crc
                mem.write(dst, data)
            elif op[0] == "w8":
                _, addr, val = op
                mem.write(addr, bytes((val,)))


class Mem:
    """Imagem esparsa: regioes (base, bytearray)."""

    def __init__(self):
        self.regions = []

    def map(self, base, data):
        self.regions.append((base, bytearray(data)))

    def _find(self, addr, length):
        for base, buf in self.regions:
            if base <= addr and addr + length <= base + len(buf):
                return base, buf
        raise KeyError(f"endereco fora da imagem: 0x{addr:08X}+0x{length:X}")

    def read(self, addr, length):
        base, buf = self._find(addr, length)
        return bytes(buf[addr - base:addr - base + length])

    def write(self, addr, data):
        base, buf = self._find(addr, len(data))
        buf[addr - base:addr - base + len(data)] = data

    def r32(self, addr):
        return struct.unpack("<I", self.read(addr, 4))[0]

    def w32(self, addr, value):
        self.write(addr, struct.pack("<I", value))


def dir_size(iso, path):
    """Tamanho do arquivo no diretorio ISO (o plugin le o arquivo por esse tamanho exato)."""
    with open(iso.bin_path, "rb") as f:
        def sector(lba):
            f.seek(lba * iso.sector + iso.user_off)
            return f.read(2048)
        pvd = sector(16)
        lba, size = u32(pvd, 156 + 2), u32(pvd, 156 + 10)
        for want in path.upper().split("/"):
            found = None
            for i in range((size + 2047) // 2048):
                s, p = sector(lba + i), 0
                while p < 2048 and s[p]:
                    name = s[p + 33:p + 33 + s[p + 32]].decode("latin1").split(";")[0].upper()
                    if name == want:
                        found = (u32(s, p + 2), u32(s, p + 10))
                    p += s[p]
            if found is None:
                raise SystemExit(f"arquivo nao encontrado no disco: {path}")
            lba, size = found
    return size


def load_files():
    import bloco_b_collector as BC
    iso = BC.build_iso()
    if iso is None:
        raise SystemExit("disco nao encontrado em PlusAlphaProject/disc-a")
    # read_file devolve setores inteiros; os arquivos de origem ficam no tamanho do diretorio.
    files = {k: iso.read_file(p)[:dir_size(iso, p)] for k, p in SRC_FILES.items()}
    files["sak_ovl"] = [iso.read_file(p) for p in SAK_OVL]
    files["ryu_ovl2"] = iso.read_file(RYU_OVL2)
    files["exe"] = iso.read_file(EXE_FILE)
    return files


def stock_mem(side, files):
    mem = Mem()
    mem.map(OVL_BASE[side], files["sak_ovl"][side] + bytes(OVL_WINDOW - SAKURA_OVL_SIZE))
    mem.map(PAC_BASE[side], files["sak_pac"])
    return mem


# --- conferencias estaticas --------------------------------------------------------------------
def check_air(rec, mem, files, md, need, side):
    """Hadouken no ar e Shakunetsu: desvio do teste de comando, tabelas, codigo novo, ganchos e copias."""
    tag = f"lado {side + 1}"
    c = rec.code
    d = rec.d
    stub = rec.g(G_STUB)
    need(mem.r32(stub) == j_word(c["air_block"]) and mem.r32(stub + 4) == 0, f"{tag}: desvio para o teste no ar")
    table = air_proj_table(files)
    for k, (speed, vy) in enumerate(table + table[-1:]):
        need(mem.r32(c["air_proj"] + 8 * k) == speed and mem.r32(c["air_proj"] + 8 * k + 4) == vy & 0xFFFFFFFF,
             f"{tag}: tabela da magia no ar, forca {k}")
    need(mem.read(c["a_vel"], 24) == files["aku_ovl"][A_VEL - OVL_BASE[0]:][:24], f"{tag}: velocidades do Akuma")
    need(mem.read(c["midare_tab"], len(MIDARE_CMD)) == MIDARE_CMD and mem.read(0x800430B0 + d, 16) == files["sak_ovl"][side][0xB0:0xC0],
         f"{tag}: comandos do Midare-Sakura")
    tilt = struct.unpack("<3h", mem.read(c["air_tilt"], 6))
    need(tilt == AIR_TILT_EXPECTED, f"{tag}: inclinacao da magia no ar {tilt}")
    for addr, name in ((S_PROJ_RELEASE, "proj_release"), (S_PROJ_MOVE, "proj_move"), (S_PROJ_INIT, "proj_tilt"),
                       (S_STAGE2_SITE, "shk_disp2"), (MIDARE_SITE, "midare_cmd")):
        need(mem.r32(addr + d) == j_word(c[name], link=True), f"{tag}: gancho da magia em 0x{addr:08X}")

    # Codigo novo: tudo decodifica; desvios ficam na propria regiao; saltos para o executavel, para
    # o proprio codigo ou para os pontos de volta conhecidos da Sakura.
    known = {S_HOOK_RESUME + d, S_HADOUKEN_TAIL + d, S_EXIT + d, S_BAR_GAIN + d, S_ORIG_STAGE2 + d, S_EXPLODE + d}
    own = set(c[k] for k in ("air_block", "shk_block", "can_fire", "proj_release", "shk_disp2", "shk_stage2",
                             "proj_move", "proj_tilt", "w_init", "w_spawn", "w_release"))
    for name, start, end in (("rotinas", c["air_asm"], c["air_proj"]),
                             ("handler", c["air_handler"], c["air_handler"] + A_HANDLER_LEN),
                             ("handler do Shakunetsu", c["shk_handler"], c["shk_handler"] + SHK_HANDLER_LEN)):
        code = mem.read(start, end - start)
        decoded = list(md.disasm(code, start))
        need(len(decoded) == (end - start) // 4, f"{tag} {name}: instrucao que nao decodifica")
        for ins in decoded:
            w = u32(code, ins.address - start)
            op = w >> 26
            if op in (2, 3):
                tgt = (ins.address & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                ok = EXE_BASE <= tgt < 0x801C0000 or tgt in known or tgt in own or tgt == LINK_LABELS["haru_cmd"] + d or (op == 2 and start <= tgt < end)
                need(ok, f"{tag} {name}: salto para 0x{tgt:08X} em 0x{ins.address:08X}")
            elif op in (1, 4, 5, 6, 7):
                off = w & 0xFFFF
                tgt = ins.address + 4 + ((off - 0x10000 if off & 0x8000 else off) << 2)
                need(start <= tgt < end, f"{tag} {name}: desvio para fora em 0x{ins.address:08X}")
            elif op == 15 and (w & 0xFFFF) in (0x8004, 0x8005, 0x8009, 0x800A):
                nxt = u32(code, ins.address - start + 4)
                lo = nxt & 0xFFFF
                tgt = ((w & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo)
                need(c["air_proj"] <= tgt < c["air_handler"] or tgt == S_HADOUKEN_CMD + d,
                     f"{tag} {name}: endereco 0x{tgt:08X} fora das tabelas novas")
    # R3000A sem interlock: o registro de um load nao pode ser lido na instrucao seguinte.
    def reads(w):
        op = w >> 26
        if op == 0:
            return {(w >> 21) & 31, (w >> 16) & 31}
        if op in (2, 3, 15):
            return set()
        if op in (0x28, 0x29, 0x2B, 4, 5):
            return {(w >> 21) & 31, (w >> 16) & 31}
        return {(w >> 21) & 31}
    for start, end in ((LINK_CODE + d, LINK_CODE_END + d), (c["win_stub"], c["air_proj"]), (c["air_handler"], c["air_handler"] + A_HANDLER_LEN),
                       (c["shk_handler"], c["shk_handler"] + SHK_HANDLER_LEN)):
        for a in range(start, end - 4, 4):
            w = mem.r32(a)
            if w >> 26 in (0x20, 0x21, 0x23, 0x24, 0x25) and (w >> 16) & 31 in reads(mem.r32(a + 4)) - {0}:
                need(False, f"{tag}: uso do registro carregado logo depois do load em 0x{a:08X}")
    # Os handlers copiados: as palavras que nao foram remendadas sao as do Akuma.
    aku = files["aku_ovl"]
    for ranges, patches, base, label in ((A_HANDLER, A_HANDLER_PATCHES, c["air_handler"], "Zanku"),
                                         (SHK_HANDLER, SHK_HANDLER_PATCHES, c["shk_handler"], "Shakunetsu")):
        changed = 0
        for lo, hi in ranges:
            for a in range(lo, hi, 4):
                if mem.r32(base + handler_map(ranges, a)) != u32(aku, a - OVL_BASE[0]):
                    changed += 1
        need(changed <= len(patches) + 12, f"{tag}: handler {label} do Akuma com {changed} palavras trocadas")

    # Encadeamento dos testes de comando: air_block cai em shk_block, que passa pelo teste do
    # atalho do Haru-Ichiban (haru_cmd) e volta ao trecho original (air_resume).
    words, labels = asm(AIR_ASM, c["air_asm"], rec.air_syms())
    base = c["air_asm"]
    wd = lambda lab: words[(labels[lab] - base) // 4]                      # noqa: E731
    first = {n: labels[n] for n in ("air_block", "shk_block", "air_resume", "sk_exit")}
    for lo_l, hi_l, goal, what in (("air_block", "shk_block", {labels["shk_block"]}, "air_block"),
                                   ("shk_block", "air_resume", {labels["to_haru"], labels["sk_exit"]}, "shk_block")):
        for a in range(first[lo_l], first[hi_l], 4):
            w = mem.r32(a)
            if w >> 26 in (4, 5, 6, 7):
                off = w & 0xFFFF
                tgt = a + 4 + ((off - 0x10000 if off & 0x8000 else off) << 2)
                need(tgt in goal, f"{tag}: desvio de {what} em 0x{a:08X} vai para 0x{tgt:08X}")
    need([mem.r32(first["air_resume"] + 4 * k) for k in range(4)] ==
         [ori(V0, 0, 2), 0xAFA20010, j_word(S_HOOK_RESUME + d), 0x02002021],
         f"{tag}: trecho original (air_resume) diferente das instrucoes trocadas pelo desvio")
    # Magia do Shakunetsu: tabela de velocidades, tabela de comando, tabela do quadro final e rotina de soltar.
    need(tuple(mem.r32(c["shk_proj"] + 4 * k) for k in range(4)) == SHK_PROJ_EXPECTED + SHK_PROJ_EXPECTED[-1:],
         f"{tag}: velocidades da magia do Shakunetsu")
    need(mem.read(c["shk_cmd"], SHK_CMD_LEN) == aku[SHK_CMD_SRC - OVL_BASE[0]:][:SHK_CMD_LEN], f"{tag}: tabela de comando 63214+P")
    cmd = mem.read(c["shk_cmd"], SHK_CMD_LEN)
    need(struct.unpack_from("<HH", cmd) == (0, 5) and struct.unpack_from("<5H", cmd, 4) == (0x2000, 0x6000, 0x4000, 0xC000, 0x8000)
         and struct.unpack_from("<H", cmd, 14)[0] == 0x0980, f"{tag}: passos de 63214+P (6 3 2 1 4, mascara 0x0980)")
    need(mem.read(c["shk_len"], SHK_LEN_LEN) == aku[SHK_LEN_SRC - OVL_BASE[0]:][:SHK_LEN_LEN], f"{tag}: tabela do quadro final")
    pr = [(mem.r32(a) >> 26, mem.r32(a) & 0xFFFF) for a in range(c["proj_release"], c["shk_disp2"], 4)]
    for op, off, what in ((0x2B, 0x40, "velocidade"), (0x29, 0xA, "acertos"), (0x29, 8, "duracao"), (0x28, 0x10C0, "raio"),
                          (0x29, 0xB4, "tamanho do sprite"), (0x29, 0xE, "escala de carga"), (0x28, 0x72, "registro de dano")):
        need((op, off) in pr, f"{tag}: proj_release sem a gravacao de {what}")
    need(all(mem.r32(c["shk_disp2"] + 4 * k) == w for k, w in enumerate((
        0x9482000A, 0, 0x14400000 | (((c["shk_stage2"] - (c["shk_disp2"] + 12)) >> 2) & 0xFFFF), 0, j_word(S_ORIG_STAGE2 + d), 0))),
        f"{tag}: despachante do estagio 2")

    # Copias: destino na area livre (com o fim do arquivo) ou nos trechos liberados do PAC, sem sobreposicao;
    # remendos de caixas so nos trechos listados.
    free = [(rec.pac + lo, rec.pac + hi) for lo, hi in freed_regions(files["sak_pac"])]
    gap = (rec.gap - OVL_TAIL, rec.gap + OVL_WINDOW - SAKURA_OVL_SIZE)
    patch_ok = [(rec.pac + lo, rec.pac + hi) for lo, hi in box_patch_ranges(files)]
    spans = []
    for op in rec.ops:
        if op[0] == "copy":
            _, _src, _off, length, dst, _crc = op
            inside = gap[0] <= dst and dst + length <= gap[1] or any(lo <= dst and dst + length <= hi for lo, hi in free)
            need(inside and dst % 4 == 0 and length % 4 == 0, f"{tag}: copia fora das areas livres em 0x{dst:08X}")
            spans.append((dst, dst + length))
        elif op[0] == "patch":
            _, _src, _off, length, dst, _crc = op
            need(any(lo <= dst and dst + length <= hi for lo, hi in patch_ok), f"{tag}: remendo de caixas fora dos trechos em 0x{dst:08X}")
            spans.append((dst, dst + length))
        elif op[0] == "w8":
            need(any(lo <= op[1] < hi for lo, hi in patch_ok), f"{tag}: w8 fora dos trechos em 0x{op[1]:08X}")
    spans.sort()
    for (a0, a1), (b0, _b1) in zip(spans, spans[1:]):
        need(a1 <= b0, f"{tag}: copias sobrepostas em 0x{b0:08X}")


def check_extra(rec, mem, stock, files, md, need, side):
    """Normais (ids, animacao e caixas da Blair, 0x202 e 0x20B comuns) e Shakunetsu (animacao, caixas,
    registros de dano, tabela de comando, handler e despachante): o que mudou e so o que a receita quer."""
    tag = f"lado {side + 1}"
    d = rec.d
    sak, blair, aku = files["sak_pac"], files["blair_pac"], files["aku_pac"]
    bank, pac = rec.bank, rec.pac
    # tabela de ids dos normais: 18 ids; so o 4 (0x303 -> 0x202) e o 12 (0x308 -> 0x20B) mudam
    base = 0x80043128 + d
    old_ids = struct.unpack("<18H", stock.read(base, 36))
    new_ids = struct.unpack("<18H", mem.read(base, 36))
    want = list(old_ids)
    want[3], want[4], want[12] = NORMAL_LK, 0x202, 0x20B
    need(old_ids[3] == NORMAL_LK_HOME and old_ids[4] == 0x303 and old_ids[5] == 0x304 and old_ids[12] == 0x308,
         f"{tag}: ids originais dos normais")
    # vida do Akuma: a tabela de defesa da Evil Sakura e a do Akuma; a entrada +0x34 continua apontando para ela
    aku_ovl = files["aku_ovl"]
    need(mem.r32(OVL_ENTRY_DEFENSE + d) == S_DEFENSE + d, f"{tag}: entrada +0x34 do overlay")
    need(mem.read(S_DEFENSE + d, DEFENSE_LEN) == aku_ovl[A_DEFENSE - OVL_BASE[0]:][:DEFENSE_LEN], f"{tag}: tabela de defesa nao e a do Akuma")
    need(stock.read(S_DEFENSE + d, DEFENSE_LEN) == files["ryu_ovl"][0x8004461C - OVL_BASE[0]:][:DEFENSE_LEN],
         f"{tag}: tabela de defesa original da Sakura difere da do Ryu")
    need(mem.read(S_DEFENSE + d + DEFENSE_LEN, 16) == stock.read(S_DEFENSE + d + DEFENSE_LEN, 16), f"{tag}: bytes depois da tabela de defesa")
    need(list(new_ids) == want, f"{tag}: tabela de ids dos normais {[hex(x) for x in new_ids]}")
    # links novos: linhas e handlers dos golpes fracos; em volta nada muda
    was = stock.read(CHAIN_ROWS + d, 5 * CHAIN_LEN)
    need(mem.read(CHAIN_ROWS + d, 3 * CHAIN_LEN) == CHAIN_LK_ROW + was[CHAIN_LEN:3 * CHAIN_LEN]
         and mem.read(CHAIN_CROUCH_LK + d, CHAIN_LEN) == was[4 * CHAIN_LEN:], f"{tag}: linhas de cadeia dos golpes fracos")
    need([mem.r32(LINK_CODE + d + 4 * k) for k in range((LINK_CODE_END - LINK_CODE) // 4)] == link_words(side, rec.code["air_resume"]),
         f"{tag}: handlers dos golpes fracos")
    need(all(mem.r32(a + d) == stock.r32(a + d) for a in (LINK_CODE - 4, LINK_CODE_END, CHAIN_ROWS - 4, CHAIN_ROWS + 5 * CHAIN_LEN)),
         f"{tag}: vizinhos dos handlers dos golpes fracos")
    # Shungoku-Satsu de nivel 3: cada palavra, as rotinas, a caixa de agarrao do avanco e o dano; o resto do handler fica
    words, code = secret_words(side)
    want_w = {a: n for a, _o, n in words} | dict(code)
    need(all(stock.r32(a) == o for a, o, _n in words), f"{tag}: palavras originais do Shungoku-Satsu")
    for a in (*range(0x80044B3C + d, 0x80044BD8 + d, 4), *range(0x800466E8 + d, 0x80046A5C + d, 4), *range(0x80047250 + d, 0x80047664 + d, 4)):
        poses = (PATCH_FLASH + d, PATCH_FINAL + d)
        need(mem.r32(a) == want_w.get(a, stock.r32(a)) or a in poses, f"{tag}: Shungoku-Satsu em 0x{a:08X}")
    sec6, sec7 = pac + u32(sak, PAC_W_REC), pac + u32(sak, PAC_W_BOX)
    e_off = mem.r32(sec7 + 0x32C * 4)
    need(e_off == stock.r32(sec7 + 0x32C * 4) and mem.read(sec7 + e_off, 19) == stock.read(sec7 + e_off, 19)
         and mem.read(sec7 + e_off + 13, 3) == bytes((0, SECRET_BOX, 1)) and SECRET_TICKS + 1 < SECRET_BOX, f"{tag}: caixa de agarrao do avanco")
    need(all(mem.r32(sec7 + i * 4) == 0 for i in S_ANIMS), f"{tag}: o teleporte nao pode ter caixas")
    rec50 = mem.read(sec6 + REC_OFF + REC_SIZE * SECRET_REC, REC_SIZE)
    was50 = stock.read(sec6 + REC_OFF + REC_SIZE * SECRET_REC, REC_SIZE)
    need(rec50 == was50[:1] + bytes((SECRET_LEVEL,)) + was50[2:], f"{tag}: registro de dano do Shungoku-Satsu")
    need(files["exe"][0x800 + 0x801B53D2 - EXE_BASE + 34 * SECRET_LEVEL:][:32] == bytes((60,)) * 32, f"{tag}: nivel de dano 0x{SECRET_LEVEL:X} nao e 60 fixo")
    # mao da magia: a chamada, o atraso de desvio original (lui at) e a leitura da segunda mao
    need(mem.r32(S_HAND_SITE + d) == j_word(LINK_LABELS["air_hand"] + d, link=True)
         and stock.r32(S_HAND_SITE + d) == addiu(V0, REGS["s0"], HAND_BACK) and mem.r32(S_HAND_SITE + d + 4) == lui(AT, 0x1F80)
         and mem.r32(0x80049C84 + d) == addiu(V0, REGS["s0"], HAND_FRONT), f"{tag}: mao da magia do ar")
    # 0x304: o indice 4 aponta para a copia da Blair; o 0x22 (0x322, mesmo registro 0x5AC) continua
    need(stock.r32(bank + 4 * 4) == stock.r32(bank + 4 * 0x22) == 0x5AC, f"{tag}: indices 4 e 0x22 da Sakura nao dividem o registro 0x5AC")
    need(mem.r32(bank + 4 * 0x22) == 0x5AC and mem.r32(bank + 4 * 4) != 0x5AC, f"{tag}: indice 4 / indice 0x22 do banco")
    # esferas, registros e entradas: cada remendo vale o que a fonte tem; tudo o mais nas secoes 6..8 fica
    s6, s7, s_tab, s_sec7 = box_parts(sak)
    plan = box_plan(files)
    for pt in plan["patches"]:
        want_b = bytearray(files[pt["src"]][pt["soff"]:pt["soff"] + pt["len"]])
        for off, val in pt["fix"]:
            want_b[off] = val
        need(mem.read(pac + pt["dst"], pt["len"]) == bytes(want_b), f"{tag}: remendo de caixas '{pt['name']}'")
        need(stock.read(pac + pt["dst"], pt["len"]) == sak[pt["dst"]:pt["dst"] + pt["len"]], f"{tag}: '{pt['name']}' guarda diferente do disco")
    # slots livres
    for bad in box_free_ok(sak):
        need(False, f"{tag}: slot do Shakunetsu ocupado na Sakura: {bad}")
    # a entrada do Shakunetsu: cabecalho nos slots novos, listas iguais as do Akuma
    box = pac + s7
    a6, a7, a_tab, a_sec7 = box_parts(aku)
    ent_off = mem.r32(box + SHK_ANIM * 4)
    ent_len = box_entry_len(a_sec7, a_tab[SHK_ENTRY_SRC])
    ent = mem.read(box + ent_off, ent_len)
    src_ent = a_sec7[a_tab[SHK_ENTRY_SRC]:a_tab[SHK_ENTRY_SRC] + ent_len]
    need(ent[0:3] == bytes((SHK_REC, NO_BOX, NO_BOX)) and ent[3] == SHK_ATK and ent[4:9] == bytes((NO_BOX,) * 5)
         and ent[9] == SHK_BODY and ent[10:13] == bytes((NO_BOX,) * 3) and ent[13:] == src_ent[13:],
         f"{tag}: entrada de caixas do Shakunetsu {ent.hex()}")
    need(all(a_sec7[a_tab[i]:a_tab[i] + ent_len] == src_ent for i in (0x313, 0x314, 0x315)),
         f"{tag}: entradas 0x313..0x315 do Akuma diferem")
    for k in range(SHK_RECS):
        need(mem.read(pac + s6 + REC_OFF + REC_SIZE * (SHK_REC + k), REC_SIZE) == aku[a6 + REC_OFF + REC_SIZE * (SHK_REC_SRC + k):][:REC_SIZE],
             f"{tag}: registro de dano {SHK_REC + k} do Shakunetsu")
    need(mem.read(pac + s6 + ATK_OFF + SPH_SIZE * SHK_ATK, SPH_SIZE) == aku[a6 + ATK_OFF + SPH_SIZE * SHK_ATK_SRC:][:SPH_SIZE],
         f"{tag}: esfera de ataque do Shakunetsu")
    need(mem.read(pac + s6 + XBODY_OFF + SPH_SIZE * SHK_BODY, SPH_SIZE) == aku[a6 + XBODY_OFF + SPH_SIZE * SHK_BODY_SRC:][:SPH_SIZE],
         f"{tag}: esfera de corpo do Shakunetsu")
    for r in range(SHK_REC, SHK_REC + SHK_RECS):                  # o registro novo nao e o do disco da Sakura
        need(sak[s6 + REC_OFF + REC_SIZE * r:][:REC_SIZE] != mem.read(pac + s6 + REC_OFF + REC_SIZE * r, REC_SIZE), f"{tag}: registro {r} nao mudou")
    # 0x308 sem caixas (o golpe no ar usa a animacao dela), 0x303 liberada sem entrada, 0x337 com a entrada nova
    need(mem.r32(box + AIR_ANIM * 4) == 0 and mem.r32(box + SHK_ENTRY_HOME * 4) == 0, f"{tag}: caixas da 0x308/0x303 nao zeradas")
    need(ent_off == s_tab[SHK_ENTRY_HOME], f"{tag}: entrada 0x337 fora do lugar da 0x303")
    # as esferas das entradas dos normais: a 0x202 da Sakura (reg 4, janela 4..11) e a 0x20B comum seguem iguais
    for bid in (NORMAL_MK, 0x20B, NORMAL_HK):
        o = mem.r32(box + bid * 4)
        need(o == s_tab[bid] and o != 0, f"{tag}: entrada de caixas 0x{bid:X} mudou de lugar")
    # 0x201: a entrada do chute fraco antigo (0x302), so com a janela da 0x201
    lk_off = s_tab[NORMAL_LK_HOME]
    lk_len = box_entry_len(s_sec7, lk_off)
    lk_want = bytearray(s_sec7[lk_off:lk_off + lk_len])
    lk_want[14] = NORMAL_LK_WINDOW
    need(s_tab[NORMAL_LK] == 0 and mem.r32(box + NORMAL_LK * 4) == lk_off, f"{tag}: palavra de caixas da 0x201")
    need(mem.read(box + lk_off, lk_len) == bytes(lk_want), f"{tag}: entrada de caixas da 0x201")
    need(lk_want[0] == 3 and lk_want[3:7] == bytes((0x0C, 0x0D, 0x0E, 0x0F)), f"{tag}: registro/esferas do chute fraco")
    need(mem.read(box + s_tab[NORMAL_MK], 22) == s_sec7[s_tab[NORMAL_MK]:][:22], f"{tag}: entrada 0x202 da Sakura mudou")
    need(mem.read(box + s_tab[0x20B], 19) == s_sec7[s_tab[0x20B]:][:19], f"{tag}: entrada 0x20B mudou")
    need(mem.read(box + s_tab[NORMAL_HK], 22) == b_entry(files, NORMAL_HK), f"{tag}: entrada 0x304 nao e a da Blair")
    # PAC inteiro: toda diferenca contra o disco cai no indice do banco, nos trechos liberados, nos remendos
    # de caixas ou nas palavras da tabela de entradas que a receita troca
    allowed = [(bank, bank + 4 * (NEW_TOTAL + 1)), (bank + S_REC0_OFF, bank + S_REC0_OFF + S_REC0_LEN)]
    allowed += [(pac + lo, pac + hi) for lo, hi in freed_regions(sak)]
    allowed += [(pac + lo, pac + hi) for lo, hi in box_patch_ranges(files)]
    allowed += [(box + (bid & 0x3FF) * 4, box + (bid & 0x3FF) * 4 + 4)
                for bid in set(BOX_WORDS) | set(S_ANIMS) | {SHK_ANIM, SHK_ENTRY_HOME, NORMAL_LK}]
    now, was = mem.read(pac, len(sak)), stock.read(pac, len(sak))
    stray = [i for i in range(len(sak)) if now[i] != was[i]
             and not any(lo <= pac + i < hi for lo, hi in allowed)]
    need(not stray, f"{tag}: bytes do PAC fora do que a receita muda, a partir de +0x{stray[0]:X}" if stray else "")
    # handler id 0xF e remendos do handler do Shakunetsu
    c = rec.code
    h = c["shk_handler"]
    need(mem.r32(rec.g(G_HANDLERS) + 4 * SHK_ID) == h, f"{tag}: handler do id 0x{SHK_ID:X}")
    for addr, _old, new in SHK_HANDLER_PATCHES:
        word = mem.r32(h + handler_map(SHK_HANDLER, addr))
        if isinstance(new, int):
            ok = word == new
        elif new[0] == "ori":
            ok = word == ori(REGS[new[1]], 0, new[2])
        elif new[0] == "jal":
            ok = word == j_word(c[new[1]], link=True)
        else:
            ok = (word >> 26) == (15 if new[0] == "hi" else 9) and (word & 0xFFFF) == hi_lo(c["shk_len"])[0 if new[0] == "hi" else 1]
        need(ok, f"{tag}: remendo do handler do Shakunetsu em 0x{addr:08X}")
    words = [mem.r32(h + 4 * k) for k in range(SHK_HANDLER_LEN // 4)]
    need(words.count(ori(A1, 0, SHK_ANIM)) == 3 and 0x24A50313 not in words, f"{tag}: animacao do handler do Shakunetsu")
    need(words.count(ori(A2, 0, SHK_VOICE)) == 1 and words.count(ori(A2, 0, SHK_TYPE)) == 1 and 0x34060019 not in words
         and 0x34060008 not in words, f"{tag}: voz e tipo da magia no handler do Shakunetsu")
    need(0x90A71518 not in words, f"{tag}: argumento da forca na criacao da magia")
    need(j_word(c["w_init"], link=True) in words and j_word(c["w_spawn"], link=True) in words
         and j_word(F_SPAWN, link=True) not in words and j_word(F_SET_ANIM, link=True) not in words, f"{tag}: chamadas desviadas do handler do Shakunetsu")
    # a animacao do Shakunetsu (0x337, indice 0x37) tem 80 quadros e termina em "para", como no Akuma
    g = anim_geometry(aku, 0x13)
    need(g["n"] == 80 and g["term"] == TERM_STOP, f"{tag}: animacao 0x13 do Akuma")


def b_entry(files, bid):
    """Entrada de caixas do id `bid` no PAC da Blair."""
    b6, b7, b_tab, b_sec7 = box_parts(files["blair_pac"])
    return b_sec7[b_tab[bid]:b_tab[bid] + box_entry_len(b_sec7, b_tab[bid])]


def check(files):
    from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    ryu, ryu2 = files["ryu_ovl"], files["ryu_ovl2"]
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    need(len(files["sak_ovl"][0]) == SAKURA_OVL_SIZE == len(files["sak_ovl"][1]), "tamanho do overlay da Sakura")
    code, code_end = code_layout(files)
    layout, _alloc = data_layout(files, code_end)
    need(code_end <= OVL_WINDOW - SAKURA_OVL_SIZE, f"area livre insuficiente para o codigo: fim 0x{code_end:X}")
    need(NEW_TOTAL * 4 + 4 <= S_REC0_OFF + S_REC0_LEN, "indice do banco invade o primeiro registro")
    need(air_proj_table(files) == AIR_PROJ_EXPECTED, f"magia no ar: velocidades {air_proj_table(files)}")
    aku = files["aku_ovl"]
    need(aku[0x1A0:0x1AC] == files["sak_ovl"][0][S_HADOUKEN_CMD - OVL_BASE[0]:][:12], "comando 236+P difere do Zanku")
    for side in (0, 1):
        so = files["sak_ovl"][side]
        for addr, word in ((S_PROJ_RELEASE, j_word(F_VEL, True)), (S_PROJ_MOVE, j_word(F_MOVE, True)),
                           (S_PROJ_INIT, j_word(F_INIT_SPRITE, True)),
                           (S_HADOUKEN_TAIL, 0xA2021517)):
            need(u32(so, addr - OVL_BASE[0]) == word, f"lado {side + 1}: palavra original em 0x{addr:08X}")
    for side in (0, 1):
        for addr, word in PATCHES_OLD.items():
            need(u32(files["sak_ovl"][side], addr - OVL_BASE[0]) == word, f"lado {side + 1}: palavra original em 0x{addr:08X}")

    # Toda palavra que muda entre os arquivos do lado 1 e do lado 2 do Ryu, dentro dos trechos
    # copiados, tem de ser uma palavra que a receita reescreve.
    for side in (0, 1):
        rec = Recipe(side, files)
        written = {op[1] for op in rec.ops if op[0] == "w32"}
        for src_addr, length, dst in ((R_DECISION, R_DECISION_LEN, rec.g(G_DECISION)),
                                      (R_HANDLER, R_HANDLER_LEN, rec.g(G_HANDLER)),
                                      (R_CMD, R_CMD_LEN, rec.g(G_CMD)),
                                      (R_PARAMS, R_PARAMS_LEN, rec.g(G_PARAMS)),
                                      (R_SCRIPT, R_SCRIPT_LEN, rec.g(G_SCRIPT))):
            for o in range(0, length, 4):
                f = src_addr - OVL_BASE[0] + o
                if u32(ryu, f) != u32(ryu2, f):
                    need(dst + o in written, f"lado {side + 1}: palavra relocada sem ajuste em 0x{src_addr + o:08X}")

        mem = stock_mem(side, files)
        rec.apply(mem)
        rec.apply(mem)                       # idempotente
        lo_ovl, hi_ovl = OVL_BASE[side], OVL_BASE[side] + OVL_WINDOW

        # Desvios e chamadas do codigo novo: alvo dentro do proprio trecho, do overlay ou do EXE.
        for name, start, length in (("decisao", rec.g(G_DECISION), R_DECISION_LEN + 8),
                                    ("handler", rec.g(G_HANDLER), R_HANDLER_LEN)):
            code = mem.read(start, length)
            for ins in md.disasm(code, start):
                w = u32(code, ins.address - start)
                op = w >> 26
                if op in (2, 3):
                    tgt = (ins.address & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                    ok = lo_ovl <= tgt < hi_ovl or 0x80101000 <= tgt < 0x801C0000
                    need(ok, f"lado {side + 1} {name}: salto para 0x{tgt:08X} em 0x{ins.address:08X}")
                    if lo_ovl <= tgt < hi_ovl and op == 2:
                        inside = start <= tgt < start + length
                        known = tgt in (S_EXIT + rec.d, S_HOOK_RESUME + rec.d, rec.code["air_block"])
                        need(inside or known, f"lado {side + 1} {name}: j para 0x{tgt:08X}")
                elif op in (1, 4, 5, 6, 7):
                    off = w & 0xFFFF
                    off = off - 0x10000 if off & 0x8000 else off
                    tgt = ins.address + 4 + (off << 2)
                    need(start <= tgt < start + length, f"lado {side + 1} {name}: desvio para fora em 0x{ins.address:08X}")
                elif op == 15 and (w & 0xFFFF) in (0x8004, 0x8005, 0x8009, 0x800A):
                    nxt = u32(code, ins.address - start + 4)
                    lo = nxt & 0xFFFF
                    tgt = ((w & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo)
                    need(rec.gap <= tgt < rec.gap + G_END, f"lado {side + 1} {name}: endereco 0x{tgt:08X} fora da area nova")

        # Animacoes: as tres novas resolvem para os mesmos bytes do Ryu; as 48 antigas nao mudam.
        stock = stock_mem(side, files)
        bank = rec.bank

        def anim(m, i):
            r = (bank + m.r32(bank + 4 * i)) & 0xFFFFFFFF
            n = struct.unpack("<H", m.read(r, 2))[0]
            poses = [(bank + m.r32(r + 8 + 8 * k + 4)) & 0xFFFFFFFF for k in range(n + 1)]
            return m.read(r, 8), [m.r32(r + 8 + 8 * k) for k in range(n + 2)], [m.read(p, 79) for p in poses]

        for i in range(S_ANIM_COUNT):
            if i in FREED_ANIMS:
                k = [a["id"] for a in layout].index(FREED_ANIMS[i])
                need(mem.r32(bank + 4 * i) == mem.r32(bank + 4 * layout[k]["slot"]), f"lado {side + 1}: indice liberado 0x{i:X}")
            elif i == SECRET_RUN:                       # o avanco do Shungoku-Satsu toca a 0x331
                need(anim(mem, i) == anim(mem, S_ANIM_COUNT + 1) and anim(stock, i)[0] != anim(mem, i)[0], f"lado {side + 1}: avanco do Shungoku-Satsu")
            elif i in {r[0] for r in REPLACED_ANIMS}:
                pass                                    # trocado: conferido com as animacoes novas, mais abaixo
            else:
                need(anim(mem, i) == anim(stock, i), f"lado {side + 1}: animacao 0x{i:X} mudou")
        rp = files["ryu_pac"]
        for k, (off, frames) in enumerate(R_REC):
            hdr, durs, poses = anim(mem, S_ANIM_COUNT + k)
            r = PAC_BANK + R_REC_OFF + off
            need(hdr == rp[r:r + 8] and struct.unpack("<H", hdr[:2])[0] == frames, f"lado {side + 1}: registro {k}")
            want = [rp[PAC_BANK + u32(rp, r + 8 + 8 * q + 4):][:79] for q in range(frames + 1)]
            need(poses == want, f"lado {side + 1}: poses da animacao nova {k}")
            rec_addr = (bank + mem.r32(bank + 4 * (S_ANIM_COUNT + k))) & 0xFFFFFFFF
            need(durs[-1] == 0 and mem.r32(rec_addr + 8 + 8 * (frames + 1) + 4) == SENTINEL,
                 f"lado {side + 1}: terminador do registro {k}")
        need(mem.r32(bank + 4 * NEW_TOTAL) == SENTINEL, f"lado {side + 1}: sentinela do indice em 0x{NEW_TOTAL:X}")

        # Animacoes novas e a trocada (0x304 da Blair no indice 4): mesmos bytes de pose e duracoes da
        # origem, terminador correto, operando de salto remapeado para um id novo existente.
        ids_new = {(a["src"], a["sidx"]): 0x300 | a["slot"] for a in layout if a["old"] is None}
        for a in layout:
            pac_src, n = files[a["src"]], a["frames_out"] - 1
            i = a["slot"]
            if a["old"] is not None:
                need(mem.r32(bank + 4 * i) != a["old"] and stock.r32(bank + 4 * i) == a["old"],
                     f"lado {side + 1}: indice 0x{i:X} (0x{a['id']:X}) nao foi trocado")
            rec_addr = (bank + mem.r32(bank + 4 * i)) & 0xFFFFFFFF
            need(rec_addr == rec.at(a["rec_at"]), f"lado {side + 1}: indice 0x{i:X} aponta fora do bloco novo")
            hdr, durs, poses = anim(mem, i)
            want_hdr = struct.pack("<H", n) + pac_src[a["rec"] + 2:a["rec"] + 8]
            need(hdr == want_hdr, f"lado {side + 1}: cabecalho da animacao 0x{a['id']:X}")
            need(durs == [u32(pac_src, a["rec"] + 8 + 8 * q) for q in range(n + 1)] + [0], f"lado {side + 1}: duracoes da animacao 0x{a['id']:X}")
            want = [pac_src[PAC_BANK + u32(pac_src, a["rec"] + 8 + 8 * q + 4):][:POSE_LEN] for q in range(n + 1)]
            need(poses == want, f"lado {side + 1}: poses da animacao 0x{a['id']:X}")
            term = TERM_STOP if a["keep"] is not None else a["term"]
            need(mem.r32(rec_addr + 8 + 8 * (n + 1) + 4) == term, f"lado {side + 1}: terminador da animacao 0x{a['id']:X}")
            if a["jump"]:
                operand = mem.r32(rec_addr + 8 + 8 * (n + 2) + 4)
                need(operand == ids_new.get((a["src"], a["target"] & 0xFF)) and 0x300 <= operand < 0x300 + NEW_TOTAL,
                     f"lado {side + 1}: operando de salto da animacao 0x{a['id']:X}")
            else:
                need(a["term"] in (TERM_STOP, TERM_REPEAT), f"lado {side + 1}: terminador desconhecido 0x{a['id']:X}")
            spans = [(rec.at(c["dst"]), rec.at(c["dst"]) + c["len"]) for c in a["chunks"]]
            for q in range(n + 1):           # ponteiros das poses dentro de um pedaco copiado
                ptr = (bank + mem.r32(rec_addr + 8 + 8 * q + 4)) & 0xFFFFFFFF
                need(any(lo <= ptr and ptr + POSE_LEN <= hi for lo, hi in spans),
                     f"lado {side + 1}: ponteiro de pose fora do bloco (0x{a['id']:X}, quadro {q})")
        box_addr = rec.pac + u32(files["sak_pac"], PAC_W_BOX)
        for bid in BOX_WORDS + tuple(S_ANIMS):
            need(mem.r32(box_addr + (bid & 0x3FF) * 4) == 0, f"lado {side + 1}: caixas do id 0x{bid:X} nao zeradas")
        # O codigo remendado (cenas de pose) e a rotina curta do lugar do sorteio.
        for addr, anim_id in ((PATCH_FLASH, 0x333), (PATCH_FINAL, 0x334), (PATCH_WIN_FIGHT, 0x333),
                              (PATCH_WIN_ROUND, 0x335)):
            need(mem.r32(addr + rec.d) == ori(A1, 0, anim_id), f"lado {side + 1}: remendo 0x{addr:08X}")
        need(mem.r32(PATCH_WIN_TRIGGER + rec.d) == ori(V0, 0, 0x336), f"lado {side + 1}: gatilho 0x{PATCH_WIN_TRIGGER:08X}")
        stub_at = rec.code["win_stub"]
        need(mem.r32(PATCH_RAND + rec.d) == j_word(stub_at, link=True), f"lado {side + 1}: jal da rotina curta")
        stub = [mem.r32(stub_at + 4 * q) for q in range(len(win_stub()))]
        need(tuple(stub) == win_stub() and stub[-2] == 0x03E00008, f"lado {side + 1}: rotina curta")
        for q, ins in enumerate(md.disasm(b"".join(struct.pack("<I", w) for w in stub), stub_at)):
            need(ins.mnemonic in ("lui", "lhu", "nop", "srl", "jr", "xori"), f"lado {side + 1}: rotina curta decodifica {ins.mnemonic}")

        # Tabela de handlers e despacho.
        tab = rec.g(G_HANDLERS)
        for i in range(S_HANDLERS_N):
            need(mem.r32(tab + 4 * i) == stock.r32(S_HANDLERS + rec.d + 4 * i), f"lado {side + 1}: handler {i}")
        for i in TELEPORT_IDS:
            need(mem.r32(tab + 4 * i) == rec.g(G_HANDLER), f"lado {side + 1}: handler do id 0x{i:X}")
        need(mem.r32(tab + 4 * AIR_ID) == rec.code["air_handler"], f"lado {side + 1}: handler do Hadouken no ar")
        check_air(rec, mem, files, md, need, side)
        check_extra(rec, mem, stock, files, md, need, side)
        w0, w1 = mem.r32(S_DISPATCH + rec.d), mem.r32(S_DISPATCH + rec.d + 4)
        lo = w1 & 0xFFFF
        need(((w0 & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo) == tab, f"lado {side + 1}: despacho")

    # Cores: nada fica mais claro (fora o vermelho dos olhos), nada vira transparente, e os olhos
    # das tres roupas ocupam os mesmos texels.
    pac = files["sak_pac"]
    ops, colors = pac_ops(files)
    lum = lambda v: (v & 31) + (v >> 5 & 31) + (v >> 10 & 31)   # noqa: E731
    sec_cluts = {tim_layout(pac, sec)[0] for sec in PAL_SECTIONS}
    # cores escolhidas a mao podem ser mais claras que a original; as outras regras continuam valendo
    by_hand = {tim_layout(pac, sec)[0] + 2 * (pal * 16 + idx) for sec, pal, idx in palette_edits()}
    for op in ops:
        if op[0] != "pal":
            continue
        _, off, n, first, _crc = op
        for i in range(n):
            old, new = u32(pac, off + 2 * i) & 0xFFFF, colors[first + i]
            eye = off in sec_cluts and i // 16 == 0 and i % 16 == EYE_INDEX
            need((old == 0) == (new == 0), f"cor 0x{off + 2 * i:X}: transparencia mudou")
            need((old & 0x8000) == (new & 0x8000) or eye, f"cor 0x{off + 2 * i:X}: bit STP mudou")
            need(eye or off not in sec_cluts or off + 2 * i in by_hand or lum(new) <= lum(old), f"cor 0x{off + 2 * i:X}: ficou mais clara")
    # Hadouken roxo escuro: paletas 0 e 1 da secao 4, cores esperadas, CRC das originais, transparencia
    # e STP preservados; nenhuma cor mais clara que a da mesma posicao na paleta 1 azul.
    fx_clut = tim_layout(pac, FX_SECTION)[0]
    fx_ops = [op for op in ops if op[0] == "pal" and op[1] not in sec_cluts]
    need(len(fx_ops) == len(FX_PALS), "hadouken: operacoes de paleta")
    blue = struct.unpack_from("<16H", pac, fx_clut + 32 * FX_BASE_PAL)
    for pal, op in zip(FX_PALS, fx_ops):
        need(op[1] == fx_clut + 32 * pal and op[2] == 16, "hadouken: posicao da paleta")
        need(op[4] == FX_CRCS[pal], f"hadouken: CRC das cores originais 0x{op[4]:08X}")
        new = tuple(colors[op[3]:op[3] + 16])
        need(new == FX_EXPECTED, "hadouken: cores diferentes das esperadas")
        orig = struct.unpack_from("<16H", pac, op[1])
        for i, (o, n, b) in enumerate(zip(orig, new, blue)):
            need((o == 0) == (n == 0) and (b == 0) == (n == 0), f"hadouken pal {pal}[{i}]: transparencia mudou")
            need((o & 0x8000) == (n & 0x8000), f"hadouken pal {pal}[{i}]: bit STP mudou")
            need(lum(n) <= lum(b), f"hadouken pal {pal}[{i}]: mais clara que a azul")
    patched = apply_pac_ops(files, pac)
    diff_fx = [i for i in range(0, 32 * 16, 2) if pac[fx_clut + i:fx_clut + i + 2] != patched[fx_clut + i:fx_clut + i + 2]]
    need(all(i // 32 in FX_PALS for i in diff_fx), "hadouken: mudou fora das paletas escolhidas")
    need(apply_pac_ops(files, patched) == patched, "hadouken: nao idempotente")
    spans = eye_spans(pac)
    need(len(spans) == 2 * len(EYE_ROWS), "olhos: linhas sem interior")
    for sec in PAL_SECTIONS:
        _c, pix, stride = tim_layout(pac, sec)
        _c0, pix0, _s = tim_layout(pac, PAL_SECTIONS[0])
        need(pac[pix + 30 * stride:pix + 56 * stride] == pac[pix0 + 30 * stride:pix0 + 56 * stride],
             f"olhos: textura do rosto difere na secao {sec}")
        for y in range(256):
            row = pac[pix + y * stride:pix + (y + 1) * stride]
            if y < 72:
                need(all((b & 15) != EYE_INDEX for b in row[:48]) and all((b >> 4) != EYE_INDEX for b in row[:48]),
                     f"olhos: indice {EYE_INDEX} ja usado no rosto (linha {y})")
    need(apply_pac_ops(files, apply_pac_ops(files, pac)) == apply_pac_ops(files, pac), "cores: nao idempotente")
    for y, x0, x1, idx in face_edits():
        need(0 <= y < FACE_BOX[1] and 0 <= x0 <= x1 < FACE_BOX[0] and 0 <= idx < 16,
             f"retoque fora do rosto ou indice invalido: {(y, x0, x1, idx)}")

    _lay, alloc = data_layout(files, code_end)
    room = alloc.room()
    print(f"espaco livre na area nova: {sum(r[2] for r in room)} bytes em {len(room)} trechos; codigo ate +0x{code_end:X}"
          f" de +0x{OVL_WINDOW - SAKURA_OVL_SIZE:X}; fim do arquivo do overlay: {OVL_TAIL} bytes")
    for p in problems:
        print("FALHA:", p)
    return not problems


# --- cabecalho C -------------------------------------------------------------------------------
def emit_header(files):
    out = ["/* Gerado por tools/evil_sakura_recipe.py: nao editar. */",
           "/* Receita da Evil Sakura: posicoes, tamanhos, CRCs e palavras novas. Sem bytes do jogo. */",
           "#ifndef EVIL_SAKURA_RECIPE_H", "#define EVIL_SAKURA_RECIPE_H", "", "#include <stdint.h>", "",
           "enum { ES_OP_COPY, ES_OP_RAMCOPY, ES_OP_W32, ES_OP_W32_GUARD, ES_OP_REBASE, ES_OP_PAL, ES_OP_NIB,",
           "       ES_OP_CRC, ES_OP_PATCH, ES_OP_W8 };",
           "enum { " + ", ".join(f"ES_SRC_{k.upper()}" for k in SRC_ORDER) + ", ES_SRC_COUNT };",
           "", "typedef struct { uint8_t op; uint8_t src; uint32_t a, b, c, d; } EsOp;", "",
           "static const char* const es_src_path[ES_SRC_COUNT] = {"]
    out += [f'    "{SRC_FILES[k]}",' for k in SRC_ORDER]
    out += ["};", "static const uint32_t es_src_size[ES_SRC_COUNT] = {"]
    out += [f"    {len(files[k])}u," for k in SRC_ORDER]
    out += ["};", "",
            "/* Trechos do PAC da Sakura (deslocamento a partir da base do PAC) liberados pelas animacoes",
            "   que a Evil Sakura deixou de usar: destino permitido para copias, alem da area livre. */",
            "static const uint32_t es_pac_free[][2] = {"]
    out += [f"    {{0x{lo:X}u, 0x{hi:X}u}}," for lo, hi in freed_regions(files["sak_pac"])]
    out += ["};", "",
            "/* Fim do arquivo do overlay da Sakura (zeros, sem referencias): destino permitido para copias, antes",
            "   da area livre. */",
            f"#define ES_OVL_TAIL 0x{OVL_TAIL:X}u", "",
            "/* Trechos do PAC (deslocamento a partir da base do PAC) que ES_OP_PATCH e ES_OP_W8 podem escrever:",
            "   esferas, registros e entradas de caixas. Cada um e conferido por CRC antes (ES_OP_CRC). */",
            "static const uint32_t es_pac_patch[][2] = {"]
    out += [f"    {{0x{lo:X}u, 0x{hi:X}u}}," for lo, hi in box_patch_ranges(files)]
    out += ["};", ""]
    for side in (0, 1):
        rec = Recipe(side, files)
        out.append(f"/* Lado {side + 1}: area livre em 0x{rec.gap:08X}, PAC em 0x{rec.pac:08X}. */")
        out.append(f"static const EsOp es_ops_side{side + 1}[] = {{")
        for op in rec.ops:
            if op[0] == "copy":
                _, src, off, length, dst, crc = op
                out.append(f"    {{ES_OP_COPY, ES_SRC_{src.upper()}, 0x{off:X}u, 0x{length:X}u, 0x{dst:08X}u, 0x{crc:08X}u}},")
            elif op[0] == "ramcopy":
                _, src, length, dst = op
                out.append(f"    {{ES_OP_RAMCOPY, 0, 0x{src:08X}u, 0x{length:X}u, 0x{dst:08X}u, 0}},")
            elif op[0] == "w32":
                _, addr, new, old = op
                if old is None:
                    out.append(f"    {{ES_OP_W32, 0, 0x{addr:08X}u, 0x{new:08X}u, 0, 0}},")
                else:
                    out.append(f"    {{ES_OP_W32_GUARD, 0, 0x{addr:08X}u, 0x{new:08X}u, 0x{old:08X}u, 0}},")
            elif op[0] == "rebase":
                _, addr, count, delta = op
                out.append(f"    {{ES_OP_REBASE, 0, 0x{addr:08X}u, {count}u, 0x{delta:08X}u, 0}},")
            elif op[0] == "crc":
                _, addr, length, crc_old, crc_new = op
                out.append(f"    {{ES_OP_CRC, 0, 0x{addr:08X}u, {length}u, 0x{crc_old:08X}u, 0x{crc_new:08X}u}},")
            elif op[0] == "patch":
                _, src, off, length, dst, crc = op
                out.append(f"    {{ES_OP_PATCH, ES_SRC_{src.upper()}, 0x{off:X}u, {length}u, 0x{dst:08X}u, 0x{crc:08X}u}},")
            elif op[0] == "w8":
                _, addr, val = op
                out.append(f"    {{ES_OP_W8, 0, 0x{addr:08X}u, {val}u, 0, 0}},")
        out += ["};", ""]
    ops, colors = pac_ops(files)
    out.append("/* Cores: paletas novas das tres roupas e o interior dos olhos (deslocamentos no PAC). */")
    out.append(f"static const uint16_t es_colors[{len(colors)}] = {{")
    for i in range(0, len(colors), 16):
        out.append("    " + ", ".join(f"0x{v:04X}" for v in colors[i:i + 16]) + ",")
    out += ["};", "static const EsOp es_pac_ops[] = {"]
    for op in ops:
        if op[0] == "pal":
            _, off, n, first, crc = op
            out.append(f"    {{ES_OP_PAL, 0, 0x{off:X}u, {n}u, {first}u, 0x{crc:08X}u}},")
        else:
            _, row, x0, x1, idx = op
            out.append(f"    {{ES_OP_NIB, 0, 0x{row:X}u, {x0}u, {x1}u, {idx}u}},")
    out += ["};", "", "#endif", ""]
    return "\n".join(out)


# --- aplicacao pela porta de debug ---------------------------------------------------------------
def apply_live(files, side, port):
    import auto_session as AS

    def cmd(name, **kw):
        req = {"id": 1, "cmd": name}
        req.update(kw)
        return AS.send_command(port, req)

    def rd(addr, length):
        out = b""
        while len(out) < length:
            n = min(256, length - len(out))
            r = cmd("read_ram", addr=f"0x{addr + len(out):08X}", len=n)
            if not r.get("ok"):
                raise SystemExit(f"read_ram falhou: {r}")
            out += bytes.fromhex(r["hex"])
        return out

    rec = Recipe(side, files)
    mem = Mem()
    mem.map(OVL_BASE[side], rd(OVL_BASE[side], OVL_WINDOW))
    # No PAC so se le o que as operacoes leem ou escrevem (indice do banco, trechos liberados, caixas, ...).
    lo_pac, hi_pac = PAC_BASE[side], PAC_BASE[side] + len(files["sak_pac"])
    need = sorted(op_ranges(rec))
    merged = []
    for start, length in need:
        if not lo_pac <= start < hi_pac:
            continue
        if merged and start <= merged[-1][0] + merged[-1][1] + 64:
            merged[-1][1] = max(merged[-1][1], start + length - merged[-1][0])
        else:
            merged.append([start, length])
    for start, length in merged:
        mem.map(start, rd(start, length))
    before = [(b, bytes(buf)) for b, buf in mem.regions]
    if mem.read(OVL_BASE[side], SAKURA_OVL_SIZE) != files["sak_ovl"][side] and mem.r32(S_HOOK + rec.d) != j_word(rec.g(G_DECISION)):
        raise SystemExit("o overlay em RAM nao e o da Sakura (lado errado ou luta nao carregada)")
    rec.apply(mem)
    writes = 0
    # Dados do PAC primeiro; o overlay por ultimo e de tras para frente (o desvio so apos o destino existir).
    for (base, old), (_b, new) in sorted(zip(before, mem.regions), key=lambda t: t[0][0] == OVL_BASE[side]):
        idx = [i for i in range(len(old)) if old[i] != new[i]]
        for i in (reversed(idx) if base == OVL_BASE[side] else idx):
            r = cmd("write_ram", addr=f"0x{base + i:08X}", val=f"0x{new[i]:02X}")
            if not r.get("ok"):
                raise SystemExit(f"write_ram falhou: {r}")
            writes += 1
    print(f"lado {side + 1}: {writes} bytes gravados")


def op_ranges(rec):
    """[(endereco, tamanho)] de tudo o que as operacoes de uma receita leem ou escrevem."""
    out = []
    for op in rec.ops:
        if op[0] == "copy":
            out.append((op[4], op[3]))
        elif op[0] == "ramcopy":
            out += [(op[1], op[2]), (op[3], op[2])]
        elif op[0] == "w32":
            out.append((op[1], 4))
        elif op[0] == "rebase":
            out.append((op[1], 8 * (op[2] - 1) + 4))
        elif op[0] in ("crc", "patch"):
            out.append((op[1], op[2]) if op[0] == "crc" else (op[4], op[3]))
        elif op[0] == "w8":
            out.append((op[1], 1))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    pv = sub.add_parser("preview", help="grava o PAC com as cores novas (para ver fora do jogo)")
    pv.add_argument("out")
    ef = sub.add_parser("export-face", help="exporta a textura do rosto para retoque")
    ef.add_argument("out")
    imf = sub.add_parser("import-face", help="le o PNG retocado e grava evil_sakura_face_edits.json")
    imf.add_argument("png")
    h = sub.add_parser("header")
    h.add_argument("out", nargs="?", default=str(TOOLS_DIR.parent / "extra_mods" / "extra_characters" / "evil_sakura" / "evil_sakura_recipe.h"))
    lv = sub.add_parser("live")
    lv.add_argument("--port", type=int, required=True)
    lv.add_argument("--side", type=int, choices=(1, 2), required=True)
    args = ap.parse_args(argv)
    files = load_files()
    if args.cmd == "check":
        ok = check(files)
        print("receita conferida: OK" if ok else "receita com falhas")
        return 0 if ok else 1
    if not check(files):
        return 1
    if args.cmd == "export-face":
        export_face(files, args.out)
        return 0
    if args.cmd == "import-face":
        import_face(files, args.png)
        return 0 if check(files) else 1
    if args.cmd == "preview":
        Path(args.out).write_bytes(apply_pac_ops(files, files["sak_pac"]))
        print(f"gerado {args.out}")
        return 0
    if args.cmd == "header":
        Path(args.out).write_text(emit_header(files), encoding="utf-8", newline="\n")
        print(f"gerado {args.out}")
        return 0
    apply_live(files, args.side - 1, args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())

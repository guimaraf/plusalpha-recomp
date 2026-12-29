"""Textura propria de um lutador importado do EX2 Plus: aplicacao das diferencas guardadas no repositorio.

So biblioteca padrao (o pacote portatil do Model View nao leva o PIL). Os arquivos de diferencas (`tools/<lutador>_texture_edits.json`,
um por par de EDITS) sao gravados por `tools/ex2_texture_recipe.py import`; este modulo so le e aplica, sobre a TIM da roupa que
`ex2_to_alpha.costume_tim` monta (pagina do KAO + as 16 paletas do conjunto da roupa). O plugin faz o mesmo em C
(`extra_mods/extra_characters/ex2/ex2_texture.c`, com paridade testada).

Formato do JSON (`formato` 1):
    {"formato": 1, "ex2_id": 22, "slot": 12, "pagina_crc32": <crc32 da pagina original>,
     "roupas": [{"paletas_crc32": <crc32 das 16 paletas originais da roupa>,
                 "paletas": {"<n>": [16 cores BGR555], ...},        # paletas novas inteiras (so as que o modelo usa)
                 "trechos": [[linha, x0, "<um digito hexa de indice por texel>"], ...],
                 "rosto": [16 indices novos],                       # so no Blanka: indice original -> novo no rosto do choque
                 "resultado": {"pagina_crc32": ..., "paletas_crc32": ...}}, ...]}
So valem para o par (lutador do EX2, slot) do arquivo. Se a pagina ou as paletas da TIM nao baterem com os CRCs, nada e aplicado
(o jogo cai na textura original do EX2) e o estado volta como "guarda".
"""
import json
import struct
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
EDITS = {                    # (lutador do EX2, slot do alpha) -> arquivo de diferencas
    (0x16, 0x0C): HERE.parent / "sagat_texture_edits.json",
    (0x1E, 0x01): HERE.parent / "hayate_texture_edits.json",
    (0x10, 0x08): HERE.parent / "blanka_texture_edits.json",
    (0x00, 0x00): HERE.parent / "kairi_texture_edits.json",
}
FORMAT = 1
CLUT_AT = 20                 # primeira paleta da TIM do slot (cabecalho de 8 bytes + bloco CLUT de 12 + 512)
CLUT_BYTES = 512
PAGE_AT = 8 + 12 + CLUT_BYTES + 12
PAGE_BYTES = 0x8000          # 256 x 256, 4 bits por texel, dois por byte (o da esquerda no nibble baixo)
STRIDE = 128


class TextureError(ValueError):
    pass


def load(path):
    """Dicionario do JSON, ou None se o arquivo nao existe."""
    path = Path(path)
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("formato") != FORMAT or len(data.get("roupas", ())) != 3:
        raise TextureError(f"{path.name}: formato inesperado")
    return data


def crc(data):
    return zlib.crc32(bytes(data)) & 0xFFFFFFFF


def page_of(tim):
    return tim[PAGE_AT:PAGE_AT + PAGE_BYTES]


def palettes_of(tim):
    return tim[CLUT_AT:CLUT_AT + CLUT_BYTES]


def get_texel(page, x, y):
    b = page[y * STRIDE + (x >> 1)]
    return b >> 4 if x & 1 else b & 15


def patch(tim, roupa):
    """TIM com as paletas e os indices da roupa (`roupa` = um item de `roupas`), sem conferir nada."""
    out = bytearray(tim)
    for pal, colors in roupa["paletas"].items():
        struct.pack_into("<16H", out, CLUT_AT + 32 * int(pal), *colors)
    for y, x0, digits in roupa["trechos"]:
        for k, d in enumerate(digits):
            x, v = x0 + k, int(d, 16)
            at = PAGE_AT + y * STRIDE + (x >> 1)
            out[at] = ((out[at] & 0x0F) | v << 4) if x & 1 else ((out[at] & 0xF0) | v)
    return bytes(out)


def apply_edits(tim, edits, costume):
    """(TIM nova, estado). Estado: "aplicada" ou "guarda" (a TIM nao e a original esperada; devolve a mesma)."""
    roupa = edits["roupas"][costume]
    if crc(page_of(tim)) != edits["pagina_crc32"] or crc(palettes_of(tim)) != roupa["paletas_crc32"]:
        return bytes(tim), "guarda"
    out = patch(tim, roupa)
    res = roupa["resultado"]
    if crc(page_of(out)) != res["pagina_crc32"] or crc(palettes_of(out)) != res["paletas_crc32"]:
        raise TextureError("o resultado da aplicacao nao bate com o CRC gravado no JSON (rode `import` de novo)")
    return out, "aplicada"


def apply_to_tim(tim, ex2_id, slot_id, costume, texture="auto"):
    """Ponto de entrada do `ex2_to_alpha.build`: `texture` e "auto" (le o arquivo do par em EDITS), None/False (desligado) ou um
    dicionario ja carregado. Devolve (TIM, estado); estado None quando nao ha o que aplicar para este par."""
    if texture is None or texture is False:
        return bytes(tim), None
    if texture == "auto":
        path = EDITS.get((ex2_id, slot_id))
        texture = load(path) if path else None
    edits = texture
    if not edits or (edits["ex2_id"], edits["slot"]) != (ex2_id, slot_id):
        return bytes(tim), None
    return apply_edits(tim, edits, costume)

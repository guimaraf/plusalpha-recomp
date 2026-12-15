# Evil Sakura (variante da Sakura no Versus)

Mod do próprio port, no catálogo do launcher (**Mods → Evil Sakura**, grupo Gameplay). Vem desligado por padrão. Quando está ligado, o **Versus offline** ganha uma variante da Sakura, escolhida como o jogo já faz com as variantes ocultas de Akuma, M. Bison e Garuda:

1. Leve o cursor até a Sakura e **segure Select**. O cursor e a moldura do retrato ficam amarelos.
2. Confirme com qualquer botão. O botão escolhe a roupa, como na Sakura normal.

A Evil Sakura tem:

- **cores mais escuras** nas três roupas, com a pele no tom do Evil Ryu, blusa cinza escuro e faixa preta;
- **olhos vermelhos**, preenchidos como os do Evil Ryu;
- o **teleporte** do Akuma e do Evil Ryu, com os mesmos comandos e a mesma animação: 623 ou 421 + três socos, 623 ou 421 + três chutes.

O restante é a Sakura: golpes, nome, retrato, voz, cenário e música. Sakura normal contra Evil Sakura funciona, e as duas podem ser Evil Sakura. Arcade, Survival, Team Battle, Practice e as partidas online continuam com a Sakura original.

## Arquivos

| Arquivo | Papel |
|---|---|
| `PlusAlphaProject/evil_sakura.c` | Plugin `explusalpha.evil-sakura` (callbacks de instrução) |
| `PlusAlphaProject/evil_sakura_recipe.h` | Receita gerada: posições, tamanhos, CRCs, palavras novas e cores |
| `PlusAlphaProject/tools/evil_sakura_recipe.py` | Gera e confere a receita (`check`, `header`, `preview`, `live`) |
| `PlusAlphaProject/mods/preloaded/packages/explusalpha.versus.evil-sakura/1.0.0/manifest.toml` | Feature e plugin |
| `PlusAlphaProject/game.toml` | Seis endereços novos em `[recompiler] mod_instruction_sites` |
| `PlusAlphaProject/CMakeLists.txt` | Fonte do plugin |

## Desenho

### Mesmo id, sinal por lado

A variante **mantém o id `0x19`**. O id `0x1A` já tem uso no jogo (célula Random da grade e o banco `SND/DEMO.PAC`), e um id novo exigiria crescer tabelas de 26 entradas no executável e em todos os overlays. O plugin guarda, por lado, se a variante foi escolhida. Cada lado carrega a sua cópia do PAC e do overlay, então a mudança vale só para o lado que escolheu.

### Sem bytes do jogo no repositório

O código e as animações do teleporte são copiados **do disco do próprio jogador**, em tempo de execução, dos arquivos do Ryu (`OVL/PL0C_1.OVL` e `PL/P0C.PAC`) e do PAC da Sakura (`PL/P19.PAC`). A receita guarda só posições, tamanhos, o CRC de cada trecho e as palavras que a ferramenta calcula (saltos e endereços). As cores novas são calculadas pela ferramenta a partir das paletas da Sakura.

### Seleção (SLUS-00548)

| Endereço | Instrução | O que o plugin faz |
|---|---|---|
| `0x80178E38` | `sb v0, 0(at)` | Grava o id sob o cursor. O plugin anota se Select está apertado na célula da Sakura (`s0` = lado, `s4` = controle). |
| `0x80178EAC` | `sb v1, 0(at)` | Grava o id confirmado. O plugin fixa a escolha da variante para o lado. |
| `0x8017AC60` | `lui v1, 0x801D` | `s1` é o índice da cor do cursor (tabela `0x801B652C`: 0 branco, 1 vermelho, 2 amarelo). Com a variante sob o cursor, o plugin põe 2. |

- Select é o bit `0x0100` de `0x801E9970 + 2 × controle`. A célula fica em `0x801DC9D1 + lado` (`0x17` = Random, que não conta).
- O jogo faz as próprias variantes em `0x80187B30`, com três comparações fixas de id, sem tabela. Por isso a Sakura entra por gancho.
- A roupa é decidida depois da confirmação, em `0x80187BDC`, pelos botões, e não depende do id nem de Select.

### Cores e olhos

Aplicados na primeira instrução depois da leitura do PAC de cada lado (`0x8018E4F0` no lado 1, `0x8018E5D0` no lado 2), antes de a textura ir para a VRAM.

- O PAC não é comprimido. Cada roupa é uma seção TIM de 4 bits (seções 3, 9 e 10): página de 256×256 e 16 paletas de 16 cores, das quais a Sakura usa 6.
- Regras das cores (em `evil_color`):
  - a rampa de pele usa a troca Ryu → Evil Ryu, cor a cor, estendida um passo em cada ponta;
  - a faixa da testa vai para preto e a rampa branca da blusa para cinza escuro, como a faixa e o gi do Evil Ryu;
  - o cabelo e as demais cores são escurecidos.

  A conferência garante que nenhuma cor fica mais clara, que nada vira transparente e que o bit STP não muda.
- Olhos: o Evil Ryu troca o olho inteiro por uma cor só. Aqui o interior dos olhos (linhas 38 a 47 da página, entre o primeiro e o último texel de branco ou íris) passa a usar o índice 15 da paleta 0, que recebe o vermelho do Evil Ryu (`0x001D`). Esse índice repetia a cor do índice 10 e não aparecia no rosto.
- Retoque manual: 38 texels em volta dos olhos, feitos pelo dono do projeto com as cores já presentes no rosto, completam o preenchimento (`tools/evil_sakura_face_edits.json`; ver "Retoque manual do rosto").

### Teleporte

Aplicado na primeira instrução depois da leitura do overlay (`0x8018ED60`, dentro de `0x8018ECF8`), que é a última carga da luta.

- **Onde fica:** o overlay da Sakura tem `0x8000` bytes numa janela de `0xB800` (o PAC começa em `0x8004E800` no lado 1). A receita usa cerca de 6,6 KB dessa sobra, a partir de `0x8004B000` (lado 1) e `0x80094A00` (lado 2).
- **O que é copiado do overlay do Ryu:**
  - as quatro tabelas de comando (`0x8004320C`);
  - os parâmetros das quatro variações (`0x80043060`) e o roteiro de velocidade (`0x8004336C`);
  - os quatro blocos de teste da rotina de decisão (`0x80044D24` a `0x80044ED0`, ids `0xA` a `0xD`);
  - o handler por quadro (`0x80047400` a `0x800476C8`).
- **Ajustes:** 27 palavras por lado (pares `lui`/`addiu` das tabelas, os `j` internos, o `j` de saída e a chamada do objeto de efeito). São exatamente as palavras que diferem entre `PL0C_1.OVL` e `PL0C_2.OVL` nesses trechos, e a ferramenta confere isso. Com todas reescritas, o arquivo do lado 1 serve aos dois lados.
- **Encaixe na Sakura:**
  - `0x80044BD8`: o início do bloco do 623 + soco desvia para os blocos novos, que no fim devolvem o controle a `0x80044BE0`. É a mesma posição que o teleporte ocupa na rotina do Evil Ryu (depois dos supers, antes do 623 + soco).
  - `0x80044F00`: o despacho do estado `0x13` passa a usar uma tabela de 14 handlers (os 9 da Sakura e o teleporte nos ids `0xA` a `0xD`).
- **Animações:** as três animações do teleporte (`0x331` a `0x333` no Ryu, de 6, 33 e 15 quadros) entram na Sakura como `0x330` a `0x332`. O formato de pose é comum aos lutadores (79 bytes por pose).
  - O índice do banco de animações cresce três entradas. Para abrir espaço, o registro da animação 0 da Sakura é copiado para a área livre.
  - As entradas `0x330` a `0x332` da tabela de caixas de colisão são zeradas, como no Ryu.
- **Efeito e som:** o rastro é o objeto de efeito tipo `0x18`, tratado pelo executável; a Sakura tem a mesma rotina que o cria (`0x800478B0`).

### Garantias do plugin

- Só age com o modo Versus (`0x801DC9D0 == 1`), o id `0x19` e a variante confirmada naquele lado.
- Antes de escrever, confere o CRC de cada trecho de origem e as palavras originais dos pontos de encaixe. Se algo não bate, não escreve nada e a Sakura fica normal.
- O jogo tem um segundo carregador de lutadores (`0x8018E778`), sem gancho de cores. O único chamador (`0x8016CBA8`) fixa o lado 1 no Ryu (id `0x0C`), então ele não serve ao Versus com a Sakura escolhida pelo jogador.
- Contadores (`{"cmd":"mod_counters"}` na porta de debug): `evil_sakura.selected`, `colors_applied`, `colors_guard`, `teleport_applied`, `teleport_guard` e `teleport_no_source`.

## Limites

- **Interpretador:** o overlay da Sakura alterado deixa de casar com a versão compilada e roda no interpretador enquanto a variante está em jogo. A Sakura normal e os outros lutadores não mudam.
- **Online:** o framework limpa o plano de mods no netplay, então a variante não existe nas partidas online.
- **Nome, retrato e voz:** são os da Sakura. Nome e retrato próprios exigiriam arte nova no atlas da tela de seleção.

## Ferramenta

```
cd PlusAlphaProject
python tools/evil_sakura_recipe.py check                    # confere a receita contra o disco
python tools/evil_sakura_recipe.py header                   # regenera evil_sakura_recipe.h
python tools/evil_sakura_recipe.py preview saida.PAC        # PAC da Sakura com as cores novas
python tools/evil_sakura_recipe.py live --port P --side N   # aplica o teleporte num jogo aberto
```

`check` confere, nos dois lados: as palavras relocadas, os alvos de todos os desvios do código novo, as 48 animações antigas intactas, as três novas iguais às do Ryu, a tabela de handlers, o despacho e as regras das cores. `live` aplica a parte do teleporte pela porta de debug, numa luta já carregada com a Sakura; serve para testar uma mudança na receita sem compilar.

Para mudar os tons, edite as constantes de cor no começo da ferramenta, rode `header` e recompile.

### Retoque manual do rosto

```
python tools/evil_sakura_recipe.py export-face <pasta fora do repositório>
python tools/evil_sakura_recipe.py import-face <pasta>/evil_sakura_rosto_EDITAR.png
python tools/evil_sakura_recipe.py header
```

- `export-face` grava três PNGs indexados de 256×256 (Evil Sakura para editar, Evil Ryu como referência e a Sakura original) e uma comparação ampliada. São texturas do jogo: ficam fora do repositório.
- A edição vale só na região do rosto (104×72 no canto superior esquerdo) e só com as 16 cores da paleta do rosto. Não redimensione a imagem.
- `import-face` compara o PNG com a página sem retoque e grava os texels trocados em `tools/evil_sakura_face_edits.json` (linha, intervalo e índice de paleta). O retoque vale para as três roupas, que têm o mesmo rosto.

## Atalho do seletor de save states

O padrão do atalho de controle do seletor de save states passou de Select + R1 para **Start + R1** (`psxrecomp/runtime/src/main.cpp`, `PSX_HOTKEY_PAD_START_R1`). Neste jogo, Select + botão de ataque escolhe as variantes ocultas na tela de seleção, e R1 é um desses botões. Quem já tem `settings.toml` com o atalho salvo mantém o valor salvo; a troca é feita em **Controls** no launcher.

## Validação (2026-12-15)

- **Build:** `build-auto-20261215-152207` (incremental). Os oito endereços de `mod_instruction_sites` foram emitidos uma vez cada, e a auditoria de codegen saiu `STATUS CLEAN`.
- **Rotas no monitor 1, pelo fluxo real de seleção:**
  - Evil Sakura (P1) contra Sakura normal (P2): só o P1 recebe cores e teleporte; no P2, 623 + três socos continua sendo o Shouoken.
  - As duas como Evil Sakura, nas três roupas: cores e teleporte nos dois lados.
  - As duas Sakuras sem Select, com o mod ligado: nenhum contador do mod aparece.
  - Arcade: o modo usa outra tela de seleção, e os ganchos do mod não são chamados.
  - Em todas: nenhum abort do interpretador, nenhum PC do executável interpretado fora das quarentenas já existentes, saves intactos.
- **Teleporte:** entra no estado `0x13` com os ids `0xA` a `0xD`, passa pelas animações `0x330`, `0x331` e `0x332` e volta ao estado normal. Hadouken, Shouoken, Shunpukyaku e o super continuam saindo.
- **Revisão independente do código:** sem achados bloqueantes. **Verificador independente:** aprovado.
- **Teste manual do usuário:** teleporte "perfeito", com as distâncias iguais; cursor amarelo como deveria; olhos vermelhos; cores boas como ponto de partida, com a calibração final à espera de uma ferramenta de prévia.
- **Não coberto por rota automática:** fim de round, pose de vitória e revanche (cobertos só pela sessão manual, sem problema percebido) e o mod desligado no launcher.
- **Testes das ferramentas:** 205 de 207 passam. As duas falhas (`test_seed_preview_overlay.RealDisc`) já existiam antes desta mudança e são de seeds.
- **Evidências** (fora do repositório): `relatorios/evil_sakura/`.

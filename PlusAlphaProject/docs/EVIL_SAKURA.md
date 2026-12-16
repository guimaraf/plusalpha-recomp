# Evil Sakura (variante da Sakura no Versus)

Mod do próprio port, no catálogo do launcher (**Mods → Evil Sakura**, grupo Gameplay). Vem desligado por padrão. Quando está ligado, o **Versus offline** ganha uma variante da Sakura, escolhida como o jogo já faz com as variantes ocultas de Akuma, M. Bison e Garuda:

1. Leve o cursor até a Sakura e **segure Select**. O cursor e a moldura do retrato ficam amarelos.
2. Confirme com qualquer botão. O botão escolhe a roupa, como na Sakura normal.

A Evil Sakura tem:

- **cores mais escuras** nas três roupas, com a pele no tom do Evil Ryu, blusa cinza escuro e faixa preta;
- **olhos vermelhos**, preenchidos como os do Evil Ryu;
- o **teleporte** do Akuma e do Evil Ryu, com os mesmos comandos e a mesma animação: 623 ou 421 + três socos, 623 ou 421 + três chutes;
- **Hadouken roxo escuro**, como o do Akuma;
- o **fim do especial secreto** (nível 3, `LP LP 6 LK HP`) com a animação do Evil Ryu: no flash ela fica de braços cruzados, de costas para a câmera, e depois faz a pose final do Evil Ryu;
- **vitória do round** com a pose da Kairi (reverência e braço erguido);
- **vitória da luta** com a pose do Evil Ryu (braços cruzados, de costas).

O restante é a Sakura: vozes, golpes, nome, retrato, cenário e música continuam os dela. Sakura normal contra Evil Sakura funciona, e as duas podem ser Evil Sakura. Arcade, Survival, Team Battle, Practice e as partidas online continuam com a Sakura original.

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

O código e as animações do teleporte são copiados **do disco do próprio jogador**, em tempo de execução, dos arquivos do Ryu (`OVL/PL0C_1.OVL` e `PL/P0C.PAC`) e do PAC da Sakura (`PL/P19.PAC`) e do PAC da Kairi (`PL/P00.PAC`, só para as poses de vitória). A receita guarda só posições, tamanhos, o CRC de cada trecho e as palavras que a ferramenta calcula (saltos e endereços). As cores novas são calculadas pela ferramenta a partir das paletas da Sakura.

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

### Magia (Hadouken)

- A magia fica na seção 4 do PAC: TIM 4 bpp (imagem indexada de 4 bits por pixel), página de 256×128 e 16 paletas. O jogo desenha o Hadouken sempre com a **paleta 0** dessa seção. O índice vem de uma constante do overlay de cada lutador (`0x01F0`, linha 496 da CLUT, a tabela de paletas da VRAM), igual em todos, e a cor depende só do PAC. Por isso o Hadouken do Ryu é azul e o da Sakura é rosa/vermelho no jogo original. A paleta 1 da Sakura, azul, aparece no Super 236236+P.
- A Evil Sakura recolore as paletas 0 e 1 para roxo escuro: `0000 9803 9C03 A004 A004 A805 AC06 B807 B807 BC08 C008 C429 D42C DC4D E890 F0D2`. O roxo é calculado a partir da paleta 1 azul da Sakura: a luminância é mapeada num degradê roxo, com âncoras nas constantes `FX_STOPS` da ferramenta. A paleta do Akuma serviu só de referência de tom, porque as páginas de textura são diferentes.
- É aplicado no mesmo ponto das roupas (depois da leitura do PAC, antes do envio para a VRAM), só no lado que escolheu a variante.
- Não existe paleta global de magias. O `TEX/EFFT.PAC` é um banco comum, mas só de faíscas de impacto e textos da HUD.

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

### Animações do especial e das vitórias

- **Formato do registro de animação:** u16 de quadros n, u16, u32 de flags; n+1 pares (duração, ponteiro da pose relativo ao banco); depois um par terminador (0, X). X = `0x08000000` para no último quadro, `0x08000001` repete, `0x08000002` salta para o id do par seguinte. A cópia leva o terminador e o operando, e o operando do salto é remapeado para o id novo. Sem isso a animação entra em laço sem fim.
- **Ids novos** no banco 3 da Sakura, depois do teleporte (a sentinela passa para o índice `0x37`):

| Id | Origem | Uso |
|---|---|---|
| `0x333` | Ryu `PL/P0C.PAC`, índice `0x24` (40 quadros) | flash do especial secreto e vitória da luta |
| `0x334` | Ryu, índice `0x38` (29 quadros) | final do especial secreto |
| `0x335` | Kairi `PL/P00.PAC`, índice `0x2D` (6 quadros; salta para `0x336`) | vitória do round, parte 1 |
| `0x336` | Kairi, índice `0x2E` (4 quadros) | vitória do round, parte 2 |

- O Evil Ryu usa as mesmas animações do Ryu: o banco de animações de `P12.PAC` é idêntico ao de `P0C.PAC`, e só as texturas mudam. Já o overlay do Evil Ryu (`PL12`) é um arquivo próprio.
- As entradas desses ids na tabela de caixas de colisão são zeradas, como no teleporte.

**Remendos no overlay da Sakura** (lado 1; o lado 2 soma `0x49A00`), cada um com guarda na palavra original:

| Endereço | Antes | Depois |
|---|---|---|
| `0x800472F4` | `ori a1,zero,0x324` | `0x333` (flash do especial secreto) |
| `0x800475F4` | `ori a1,zero,0x325` | `0x334` (final do especial secreto) |
| `0x800476C8` | `jal 0x801938B0` (sorteio) | `jal` para uma rotina de 5 instruções na área livre |
| `0x800476E4` | `ori a1,zero,0x315` | `0x333` (vitória da luta) |
| `0x800476FC` | `ori a1,zero,0x316` | `0x335` (vitória do round) |
| `0x800477D8` | `ori v0,zero,0x32E` | `0x336` (mantém o gatilho do quadro 1 da segunda parte) |

- Vitória de round e de luta usam o mesmo handler do overlay (`0x80047664`), que antes sorteava entre duas poses da Sakura (`rand() & 1`). A diferença entre as duas é o bit `0x400` de `0x801D39E4` (partida decidida), que já está ligado quando a pose começa. A rotina nova (`lui v0,0x801D; lhu v0,0x39E4(v0); srl v0,v0,10; jr ra; xori v0,v0,1`) devolve 1 na vitória de round (ramo com os efeitos de pétalas da Sakura e a voz `0x55`) e 0 na vitória da luta (ramo sem efeitos, voz `0x53`).
- O handler espera tempos fixos, e não o fim da animação, então a duração das poses novas não muda o ritmo da luta.
- O flash do especial secreto do Evil Ryu mostra os kanji 滅 e 天. Eles são efeitos do handler dele, e não da animação, então não aparecem na Evil Sakura.
- **Espaço:** a área livre depois do overlay vai até `0x3800`. O teleporte usa até `0x19F4`; as quatro animações novas e a rotina vão até `0x3698`. Sobram `0x168` bytes (360). Qualquer acréscimo futuro precisa liberar espaço, por exemplo reaproveitando as poses da Sakura que deixaram de ser usadas (`0x315`, `0x316`, `0x32E`, `0x324`, `0x325`). A pose de guarda da Kairi (`0x2F`/`0x30`, cerca de 2,4 KB) ficou de fora por isso.

### Garantias do plugin

- Só age com o modo Versus (`0x801DC9D0 == 1`), o id `0x19` e a variante confirmada naquele lado.
- Antes de escrever, confere o CRC de cada trecho de origem e as palavras originais dos pontos de encaixe. Se algo não bate, não escreve nada e a Sakura fica normal.
- O jogo tem um segundo carregador de lutadores (`0x8018E778`), sem gancho de cores. O único chamador (`0x8016CBA8`) fixa o lado 1 no Ryu (id `0x0C`), então ele não serve ao Versus com a Sakura escolhida pelo jogador.
- Contadores (`{"cmd":"mod_counters"}` na porta de debug): `evil_sakura.selected`, `colors_applied`, `colors_guard`, `teleport_applied`, `teleport_guard` e `teleport_no_source`.

## Limites

- **Interpretador:** o overlay da Sakura alterado deixa de casar com a versão compilada e roda no interpretador enquanto a Evil Sakura está em jogo. A Sakura normal e os outros lutadores não mudam. Medida de 2026-12-15: numa sessão com a Evil Sakura no lado 1, 43 PCs do overlay dela foram interpretados, com 3.576.683 instruções, cerca de 52% de todas as instruções interpretadas da sessão (contagem desde o boot, menus incluídos). Com o mod desligado, nenhum PC de overlay é interpretado. A próxima etapa planejada é compilar também a versão alterada do overlay como variante, para a Evil Sakura rodar nativa; isso está anotado em `features.md` (arquivo local).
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

Para mudar os tons, edite as constantes de cor no começo da ferramenta, rode `header` e recompile. Para mudar o tom do roxo da magia, basta editar as constantes `FX_STOPS` (e os valores esperados `FX_EXPECTED`, que o `check` confere) e rodar `header`. Com a mistura aditiva do jogo, a magia sempre aparece mais clara na tela do que na paleta.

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

## Validação (2026-12-15, segunda rodada)

- **Build:** `build-auto-20261215-152207` (incremental, 40,6 s). A auditoria de codegen saiu `STATUS : CLEAN`.
- **Rotas no monitor 1, com a Evil Sakura nos dois lados:**
  - especial secreto com `0x333` e depois `0x334`;
  - vitória do round `0x335` → `0x336`, sem laço sem fim;
  - vitória da luta com `0x333` e o banner WINNER. Nos primeiros 150 a 200 quadros dela, a câmera faz o giro de vitória normal;
  - a Sakura normal continua com `0x324` e `0x325`;
  - com o mod desligado: nenhum contador do mod e nenhum PC de overlay interpretado;
  - contadores sem `*_guard`; saves intactos.
- **Não coberto por rota automática:** o especial secreto da Evil Sakura como P2 (a entrada pela porta 2 não disparou o comando nem com a Sakura normal).
- **Teste manual do dono:** especial secreto, vitória do round e vitória da luta "exatamente as que eu queria".
- **Magia roxa:** a primeira versão (só a paleta 1) não mudava o Hadouken, que usa a paleta 0; com o mod desligado a magia da Sakura normal já sai rosa, o que mostrou que não havia vazamento entre as duas. Com as paletas 0 e 1 recoloridas, `vram_peek` mostra o roxo nas linhas 496 e 497 só no lado da Evil Sakura (P1 e P2) e as cores originais no outro lado, antes, durante e depois do Hadouken. Na tela a bola sai roxa na Evil Sakura e rosa na Sakura normal. Com o mod desligado, as duas linhas ficam originais nos dois lados e nenhum PC de overlay é interpretado. Build de 28,6 s, auditoria `STATUS : CLEAN`, contadores sem `*_guard`, saves intactos.
- **Evidências** (fora do repositório): `relatorios/evil_sakura/v2/`.

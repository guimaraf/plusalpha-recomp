# Roteiro para importar o próximo lutador do EX2 Plus

O Sagat (primeiro lutador importado do EX2 Plus para o EX Plus Alpha) foi **concluído em 2026-12-17**: modelo, correção do modelo, animações, normais, colisores, combos, arremessos, especiais, supers, Tiger Storm (nível 3), movimentação, vozes e nome na luta. O mini-jogo de timing do Tiger Storm foi descartado.

O segundo foi o **Hayate**, no slot da Hokuto, concluído em 2026-12-25 ([HAYATE.md](HAYATE.md)). Ele trouxe ferramentas que o Sagat não tinha: tradução automática das rotinas do EX2 (`tools/ex2_translate.py`) e o robô de golpes (`tools/xc_probe.py`).

O terceiro é o **Blanka**, no slot do C. Jack, desde 2026-12-25, refinado no mesmo dia ([BLANKA.md](BLANKA.md)). Com ele a receita de golpes virou motor comum (`tools/ex2_moves_recipe.py`): a do lutador novo só declara rotinas, tabelas, comandos e exceções.

O quarto é o **Kairi**, na própria célula, desde 2026-12-29 ([KAIRI.md](KAIRI.md)). É o primeiro com objetos (magias) traduzidos pelo tradutor de `tools/ex2_patch.py` dentro do motor de golpes: molde para lutadores com projétil (`TRANSLATOR`, `COMMAND_TYPES`, `EXE_UNITS`, folha de efeitos no `finish` do modelo).

Este roteiro serve para o próximo lutador, **no futuro (sem data)**. Ele diz o que já está pronto e só precisa de parâmetros (genérico), o que muda a cada lutador (próprio), a ordem do trabalho e o que deu errado no Sagat. Os detalhes técnicos de cada ponto estão em [IMPORTAR_LUTADOR_EX2.md](IMPORTAR_LUTADOR_EX2.md) (citado abaixo como "o guia", com o título da seção); aqui não se repetem.

Documentos vizinhos: [MODEL_VIEW2.md](MODEL_VIEW2.md) (formatos do EX2), [EVIL_SAKURA.md](EVIL_SAKURA.md) (variante com Select), `extra_mods/README.md` (pastas e ligações de um personagem novo).

## O que é genérico e o que é próprio

| Genérico (já pronto; só parametrizar com o id do lutador e o slot) | Ferramenta ou arquivo |
|---|---|
| Comparação de animações do EX2 com as do α e herança de nomes | `tools/model_view2/alpha_map.py` |
| Gravador de ações no EX2 (nomeia as animações novas) | `tools/model_view2/record_moves2.py` |
| Conversor do PAC (modelo, textura, esqueleto, pele das juntas, normais, banco de animações, colisores e dano) | `tools/model_view2/ex2_to_alpha.py` (referência), `ex2_anims.py`, `ex2_hits.py`; em C: `extra_mods/extra_characters/ex2/ex2_fighter.c` |
| Disco do EX2 como mídia doadora (recurso `ex2-disc`, tamanho e SHA-256 conferidos) | manifesto em `mods/preloaded/packages/explusalpha.versus.extra-characters/1.0.0/manifest.toml` |
| Tradução de registros de golpe (b0, b1, velocidade de lançamento) | regras 4 a 14 de `ex2_hits.py`, espelhadas em `ex2_fighter.c` |
| Mecanismo de receitas e blocos de overlay (tradução MIPS do EX2 para o α, guardas, `check`, cabeçalho gerado só com palavras) | `tools/sagat_{throw,special,super,voice}_recipe.py` (cada uma gera um `*_recipe.h`) |
| Vozes (banco `PLSND/PxxS.PAC` e linhas de voz e de dor) | `ex2_voice` em `ex2_fighter.c`, `sagat_voice.c`, `tools/sagat_voice_recipe.py` |
| Nome na luta (sprite 48x8 do atlas de efeitos) | `tools/fighter_names/`, `tools/fighter_names_recipe.py` |
| Rosto e nome no painel da seleção (PNG 48x30 e letras da fonte do jogo) | `tools/select_faces_recipe.py`, `select_faces/select_faces.c`; receita em [ROSTO_E_NOME_NA_SELECAO.md](ROSTO_E_NOME_NA_SELECAO.md) |
| Folha de golpes da pausa (texto e ícones do próprio jogo) | `tools/command_list_recipe.py`, `command_list/command_list.c`; receita em [FOLHA_DE_GOLPES.md](FOLHA_DE_GOLPES.md) |
| Núcleo do mod, seleção por Select e despacho dos passos de carga | `extra_mods/extra_characters/extra_characters.c` / `.h` |
| Teste de overlay por simulador MIPS | `tools/tests/mips_sim.py` |
| Tradução das rotinas do overlay do EX2 (feita para o Hayate) | `tools/ex2_translate.py` e o motor comum `tools/ex2_moves_recipe.py`; exemplos de uso: `tools/hayate_moves_recipe.py` e `tools/blanka_moves_recipe.py` |
| Robô de golpes: entra no Versus, executa um roteiro, mede dano, barra e estados | `tools/xc_probe.py` |

| Próprio de cada lutador (decidir e escrever de novo) | Onde aparece |
|---|---|
| Escolha do slot do α e do que ele traz (o Sagat entrou no slot do Ryu) | guia, "Decisões" |
| Mapeamento de animações (tabela `MAPPINGS`, apelidos, ids extras) | `ex2_anims.py`; guia, "Animações" |
| Estados livres do overlay do slot (quais estados do lutador do α podem ser reaproveitados, quais golpes dele ficam inalcançáveis) | guia, "Especiais" e "Guard Break e supers" |
| Espaço livre do overlay (blocos novos entre o fim do overlay e o PAC; áreas mortas de golpes que o novo lutador não alcança) | guia, "Arremessos" (bloco), "Especiais", "Guard Break e supers" |
| Receitas de golpes (traduzir as rotinas do overlay `OVL/PLxx_1.OVL` do EX2 para o overlay do slot) | `tools/<lutador>_*_recipe.py` novos |
| Constantes de cada golpe (bola, alturas, quadros, voz) e a movimentação | guia, "Movimentação" |
| Auditoria das chamadas de voz do slot | guia, "Auditoria das chamadas de voz do α" |

## Ordem do trabalho

Esta foi a ordem que deu certo no Sagat: **normais e colisores, tempos, especiais, supers, nível 3, links, movimentação, vozes** (o nome na luta entrou junto das vozes). Nos itens abaixo, a coluna "verificar" soma o que existe de cada etapa; o teste manual do usuário fecha cada uma.

### 0. Decidir (antes de qualquer arquivo)

- **Entrada:** lutador, slot do α que o hospeda e como o jogador o escolhe (variante com Select, como a Evil Sakura). Conferir os espaços do slot: PAC (`0x4C39C` no Ryu), janela do overlay, seções.
- **Ferramenta:** guia, "Decisões"; `extra_mods/README.md`, "Como adicionar um personagem novo".
- **Verificar:** o lutador do EX2 cabe na janela do slot (guia, "Memória do lutador"); sem Excel; nível 3 só depois.
- **Armadilhas:** o PAC convertido não pode passar da janela, e a área de desenho (seção 3) tem de acabar antes do overlay do lado 2.

### 1. Gravar e nomear as animações

- **Entrada:** disco do EX2 (`disc-ex2/`) e do α (`disc-a/`).
- **Ferramenta:** `alpha_map.py` (etapa 1 do guia) e `record_moves2.py` (etapa 2); o EX2 precisa da build de análise (guia, "Build de análise do EX2" e "Endereços do EX2 para o gravador").
- **Verificar:** `tools/tests/test_alpha_map.py`; gravação do lutador novo e do hospedeiro com as mesmas chaves.
- **Armadilhas:** os endereços do gravador foram medidos ao vivo; conferi-los antes de gravar.

### 2. Modelo, textura e esqueleto no jogo (prova visual)

- **Entrada:** `PL/PxxX.PAC` e `PLTEX/KAO_*.DP` do EX2.
- **Ferramenta:** `ex2_to_alpha.py` (`--check`, `--out` geram o PAC de referência), depois o mesmo em C (`ex2_fighter.c`), a pasta `extra_characters/<lutador>/` e a ligação no núcleo.
- **Verificar:** `tools/tests/test_ex2_to_alpha.py` (os de disco real pulam sem os dois discos); paridade C × Python do PAC nas três roupas; rotas no monitor 1 e `mod_counters` (`<lutador>.selected`, `.built`, `.pac_applied`, `.skeleton_applied`).
- **Armadilhas (do guia, "Conversão" e "Memória do lutador"):** a ordem dos grupos de pacotes da malha tem de ser a do montador (senão o lutador aparece em pedaços); a área de desenho pode sobrescrever o cabeçalho do overlay do lado 2; normais gravadas do EX2 apontam para dentro (recalcular); pele das juntas exige gancho a cada quadro; objetos do lutador do slot (faixa, cinto do Ryu) precisam ser desligados no lado do novo.

- **Peças montadas por código:** compare o lutador com o EX2 parado, andando e pulando, de costas e de lado. Cabelo, faixas e saias costumam ficar fora do
  modelo, num objeto do overlay dele, e não aparecem em nenhuma contagem de polígonos. O cabelo comprido do Kairi faltou por isso até 2027-01-02. Modelo
  pronto: pele sobre elos próprios (`kairi_cloth` e `kairi_hair.h`). Confira também se o desenho da peça não divide a textura com a pele.

### 3. Animações (banco de poses)

- **Ferramenta:** `ex2_anims.py` e o bloco "animation bank" de `ex2_fighter.c`; ganchos em `extra_characters.c`.
- **Verificar:** paridade C × Python; teste manual de andar e de todos os normais (em pé, agachado, no ar).
- **Armadilhas:** as poses ficam fora da RAM (o formato do α é maior); os quatro leitores de pose leem o token no registro de quadro, não pela diferença para a base (o primeiro teste do Sagat mostrou poses de lixo por isso); ids de banco comum (golpes fracos e andar) precisam do gancho de troca; poses de vitória que o EX2 não tem exigem apelidos e, se for o caso, divisão da animação (guia, "Animações").

### 4. Normais e colisores (fase 1 de golpes)

- **Ferramenta:** `ex2_hits.py` (mesmo gerador, só dados no PAC: seções 6 e 7).
- **Verificar:** `test_ex2_to_alpha.py` (índices do slot intactos, mapa de b1 recalculado dos EXEs); teste manual de alcance e dano de cada normal.
- **Armadilhas:** índices usados por posição fixa no EXE (registros `0x1A..0x1C` da bola) não podem mudar; reações do EX2 acima de `0x52` e `0x1C`/`0x1D` não existem no α (ver "Lições aprendidas").

### 5. Tempos

**Meça o golpe no EX2 antes de comparar o dano:** quadro de cada acerto, dano de cada acerto e deslocamento. Quando o total ou o intervalo entre acertos não bate, compare as tabelas dos dois executáveis antes de mexer na rotina. Já conferidas (2026-12-25): a pausa do acerto (byte 8 do registro; α `0x801B2AF4` e `0x801B2B34`, EX2 `0x801D4EA4` e `0x801D4EE4`) é igual, menos a classe 9 do atacante: 5 quadros no EX2, 0 no α. Só o Blanka a usa, na Ground Shave (gancho `0x80152180`).

Os números de quadro, velocidades e durações vêm do EX2 sem encurtar (ver "Lições aprendidas"). Medi-los antes de escrever a receita: guia, "Sequência (EX2 `0x800301C4`)" como exemplo de como ler os subestados.

### 6. Arremessos e especiais

- **Entrada:** rotinas do EX2 em `OVL/PLxx_1.OVL`.
- **Ferramenta:** receitas novas no molde de `sagat_throw_recipe.py` e `sagat_special_recipe.py` (assembler MIPS e traduções instrução por instrução, `check`, `header`); plugin: `<lutador>_apply_throws` e `<lutador>_apply_specials`.
- **Verificar:** `python tools/<lutador>_*_recipe.py check`; `python -m unittest` nos testes `tools/tests/test_<lutador>_*_recipe.py` (diferencial EX2 × tradução no `mips_sim.py`); `python tools/auto_session.py build --reuse-build` (build incremental) e rotas; teste manual.
- **Armadilhas:** guardas por palavra (se qualquer palavra original não conferir, nada é gravado); o bloco novo tem de caber entre o fim do último setor lido do overlay e o PAC; a decisão de comando original do slot continua e os comandos novos entram depois; golpes do hospedeiro que o novo lutador não tem precisam ser neutralizados (ex.: Sempuu-Kyaku do Ryu).

**Arremessos de chão (regra do usuário, 2026-12-25):** todo lutador arremessa com soco e com chute, mesmo que o jogo de origem não tenha os dois. Com soco, cada um fica no seu lado; com chute, trocam de lado. Confira também a queda do adversário até ele parar no chão.

- **Queda pelo chão:** veja o byte 0 (reação) dos registros que os arremessos usam. O conversor troca por `0x08` toda reação que só o EX2 tem (`0x1C`, `0x1D` e acima de `0x52`), e a `0x08` é um golpe de chão, que nunca procura o piso. Para quem é solto no ar, use a `0x45` do α (arremesso do Ryu), como em `blanka_throw_release` (`blanka_model.c`). Ela também dá dano na queda: compare com a rotina do EX2 e zere se lá não houver.
- **Arremesso de chute que o EX2 não tem:** o mesmo do soco, com a dupla girando meia volta em torno do meio antes do primeiro acerto (`kick_bite`, em `blanka_moves_recipe.py`). Só o chute forte sozinho; dois chutes juntos são de outro golpe.

### 7. Supers (e Guard Break)

**Custo de barra (regra do usuário, 2026-12-25; vale para todo lutador, mesmo que o jogo de origem seja diferente):** todo super gasta 1 barra (50), o nível 3 gasta 3 (150) e o Guard Break gasta 1 (50). Confira no jogo a barra antes e depois de cada um. O robô acertar o comando não basta: no Blanka, os supers de uma barra saíram no robô e não na mão do usuário. Teste também com tempos folgados e direções imprecisas.

**Ritmo de gente (Blanka, 2026-12-25):** o combinador do α dá 10 quadros por direção. Teste cada super com: 9 e 14 quadros por direção; mão parada 4 quadros entre as direções; botão 2 e 5 quadros **antes** da última direção; botão 12 depois; carga justa. Veja o que sai no lugar: no Blanka era o Rolling. A folga pronta para copiar é o bit `B_EASY` de `blanka_moves_recipe.py` (tabela em [BLANKA.md](BLANKA.md), "Folga").

- **Ferramenta:** molde de `sagat_super_recipe.py`; as áreas mortas do lutador hospedeiro (handlers de golpes inalcançáveis) viram espaço para os blocos, desde que o `check` prove que estão mortas nos dois lados e no executável.
- **Verificar:** `check`; testes de receita; build incremental; rotas com barra cheia; teste manual (a barra, o flash e a voz).
- **Armadilhas:** a regra da dupla da bola do Hadou-Ken recusa uma segunda bola; chamar `ball_slot` do hospedeiro nem sempre serve (guia, "Defeitos do primeiro teste"); a barra do super é debitada pelo efeito do flash.

**Cor do clarão e bola do Guard Break (regra do usuário, 2027-01-02; vale para todo lutador e todo golpe novo):**

- **Uma barra é azul e o nível 3 é vermelho.** A cor sai do byte `+0x1516` do lutador (EX2 `+0x17AE`), que conta os supers em sequência: 1 azul, 2 amarelo, 3 vermelho. O efeito tipo 8 (`0x8013051C`) soma 1 se a conta for menor que 3, e o jogo a zera quando o lutador sai do golpe. O amarelo no segundo super da sequência é do jogo original e fica.
- **Nível 3:** grave 3 em `+0x1516` antes de criar o clarão, como o Akuma (`0x80047E5C`). As rotinas traduzidas do EX2 já fazem isso; as escritas à mão, não.
- **Super de uma barra com o corpo de um nível 3:** a rotina do EX2 traz o 3 junto. Devolva a conta ao que era, como em `super`, em `guile_patch_recipe.py`.
- **Guard Break:** no alpha todos têm a bola (`0x80140CEC`, objeto `0x10`), e quase todos as partículas no mesmo osso (`0x8015C000`). No EX2 a chamada da bola é `0x8017122C`, e o osso é o último dos quatro números em `0x801D43F4 + 8 * id`. Quem usa `ex2_moves_recipe.py` ganha as duas com `M.gb_ball(osso, dono)` em `ASM_CONSTS`; `dono` é um lutador do alpha com o mesmo osso em `0x801B2394`.
- **Conferir no jogo:** cada super e o Guard Break dos dois lados, pela cor e por foto.

### 8. Nível 3

Fazer só depois de supers aprovados. Se o golpe pede um objeto do hospedeiro (o Tiger Storm usou o projétil tipo 6 do Shinku-Hado do Ryu), **ler o handler antes** (ver "Lições aprendidas"). Sem mini-jogo: o do Tiger Storm foi descartado.

### 9. Links e cancelamentos (obrigatório)

**Regra do usuário (2026-12-25): todo lutador adaptado tem os links conferidos na própria adaptação.** Não espere o teste manual para descobrir. Aconteceu nos dois: no Sagat, a janela de um golpe; no Hayate, nenhum super cancelava nada, embora cada golpe sozinho estivesse certo.

"Links" aqui é toda passagem de um golpe para outro. Confira cada linha no EX2 (código da decisão) e no jogo (robô):

| De | Para | O que conferir |
|---|---|---|
| normal | outro normal | cadeias da tabela de continuação (`0x8015D584`) |
| normal | especial | limite 6 da permissão |
| normal | super | limite do EX2 (`0x11` no Hayate) |
| especial | super | cada especial com cada super; no chão, na subida, no ar e ao pousar |
| super | outro super | nos dois sentidos, e o nível 3 a partir de especial |
| golpe defendido | super | tem de cancelar |
| golpe no vazio | super | não pode cancelar |

Faça também a emenda curta (236 + soco, 236 + chute vira super), as três forças e os dois lados da tela.

**Como o motor do α decide** (`0x8015D718`, a permissão; `a1` = limite, `a2` = estado pedido):

- A partir de um normal (modo `0x12`): aceita se `+0x1521 & 0x7F` ≤ limite. O contador começa em 0 com o golpe e para durante a pausa do acerto.
- A partir de especial ou super (modo `0x13`): só com o limite `0xF` ou `0x63`; o contador tem de ser pelo menos `0xB`, o estado tem de ser outro e o golpe tem de ter acertado (`+0x70 & 0x4000`).
- A marca `0x4000` vem do registro do golpe (`+0xC`, com o bit `0x20` desligado). Se o golpe do EX2 tem a marca, o convertido também precisa ter; se não tem (Orochi-Fujin), o golpe não cancela mesmo.

**Os três erros já cometidos, para procurar primeiro:**

1. Copiar o limite do EX2 para os supers. O EX2 usa `0x11` e o α recusa esse valor no modo `0x13`: peça `0xF`.
2. Pular o combinador (`0x8015830C`) quando o lutador está no ar ou no chão. Ele anda uma direção por quadro e tem de rodar em todos os quadros; o teste de chão ou ar vem depois dele. Senão, o comando começado no chão se perde ao subir.
3. Zerar os contadores dos supers em qualquer comando. Zere só o que o EX2 zera.

**Verificar:**

- **Teste de receita:** use como molde `test_a_super_cancels_specials_and_other_supers` (roda a permissão real do executável), `test_every_command_is_read_on_the_ground_and_in_the_air` e `test_only_a_super_clears_a_half_done_super`, em `tools/tests/test_hayate_moves_recipe.py`.
- **Robô:** `python tools/xc_probe.py --build-dir <build> --p1 <lutador> --p2 0C --out <pasta> --script <roteiro.json>`, com passos no estado `"barra"`. O link saiu se, em `passos/*.json`, o `modo` 19 (`0x13`) troca de `estado` sem passar pela postura e a barra desce.

  ```json
  [{"nome": "hisen_tsumuji", "estado": "barra", "dist": 170, "quadros": 230,
    "p1": [[6,[],2],[2,[],2],[3,[],1],[3,["HP"],4], [5,[],12],
           [2,[],2],[1,[],2],[4,[],2],[2,[],2],[1,[],2],[4,[],1],[4,["HP"],4]]}]
  ```

- **Faça os links com tempo de reação:** golpe, 3 quadros parado, comando com 4 quadros por direção. Nos especiais de carga, varie a espera (12, 24, 36 e 48 quadros). A marca `0x4000` de `+0x70` nunca acende em golpe normal; para saber se um normal acertou, olhe o modo do adversário (`+0x1512 == 0x1C`).
- **Se um link não sair no robô, descarte o robô antes de culpar o jogo.** O botão pode ter caído antes do acerto ou durante a parada do super; uma direção de 2 quadros pode se perder (use 4); entre uma direção e outra há no máximo 10 quadros. Compare com o mesmo comando feito parado: foi assim que o erro 2 apareceu.
- **Registre** no documento do lutador uma tabela "de, para, quando", como em [HAYATE.md](HAYATE.md), "Cancelamentos".
- **Teste manual:** o usuário fecha esta etapa, como as outras.

Para **criar** um link que o lutador não tem (golpe normal em golpe normal), siga [LINKS.md](LINKS.md).

### 10. Movimentação

Bloco de 11 palavras do overlay do hospedeiro (caminhada e pulos); trocar só as que diferem. Guarda por idempotência. Guia, "Movimentação". Teste: `tools/tests/test_sagat_motion.py` como molde.

### 11. Vozes e nome na luta

- **Ferramenta:** `ex2_voice` (`ex2_fighter.c`), `<lutador>_voice.c`, `tools/<lutador>_voice_recipe.py` (a auditoria do `check` exige que cada `jal 0x80168788` do disco esteja numa tabela); `fighter_names_recipe.py` e o PNG em `tools/fighter_names/`.
- **Verificar:** `check`; testes; `mod_instruction_sites` em `game.toml` atualizado (o código gerado precisa ser regenerado); contadores de voz (`voice_unmapped` deve ficar em 0); teste manual de vozes de cada golpe, vitória, provocação e dor.
- **Armadilhas:** o banco novo precisa caber na SPU contra o mesmo lutador; a fala de vitória do EX2 **não** está no banco de luta: é a segunda lista (`ex2_victory`, `PLWSND/PxxW.PAC`), só no fim da partida, e o fim do round é mudo; o tratador de vitória do hospedeiro também toca **efeitos** (`0x801690D4`), que precisam sair se o gesto é dele; meça os sons dos dois jogos com `spu_events`; um golpe do hospedeiro que o novo ainda alcança não pode tocar índice do hospedeiro sobre as linhas novas.

### 12. Folha de golpes (obrigatório)

- **O que é:** a Command List da pausa com o título, os nomes e os comandos do lutador novo. Sem ela, aparece a folha do dono da casa.
- **Ferramenta:** `tools/command_list_recipe.py`; passo a passo em [FOLHA_DE_GOLPES.md](FOLHA_DE_GOLPES.md). São um bloco de texto em `FIGHTERS` e duas linhas em `command_list.c`.
- **Quando:** depois dos links aprovados, com os comandos que ficaram no port (não os da folha do jogo de origem).
- **Verificar:** `check`; `test_command_list_recipe`; no jogo, todas as páginas nos dois lados e o dono da casa normal com a folha dele.

### 13. Textura própria (opcional)

- **Ferramenta:** `tools/ex2_texture_recipe.py` (`import`/`check`/`header`/`preview <lutador>`); lutador novo entra em `FIGHTERS` e em `EDITS` (`ex2_texture.py`). PNGs repintados (fora do Git) viram `tools/<lutador>_texture_edits.json` (paletas novas e índices dos texels cobertos por polígonos, com CRCs da página e das paletas originais do EX2), `ex2_texture.py` aplica no Python (`ex2_to_alpha.build`), `ex2/ex2_texture.c` aplica no jogo com a mesma guarda (chamar no `finish` do lutador, antes de qualquer outra mudança no PAC), e a paridade entra em `test_ex2_pair_parity`. Guias: "Textura própria do Sagat" e "Textura própria do Hayate e do Blanka" em `IMPORTAR_LUTADOR_EX2.md`.
- **Conferir:** se algum efeito do lutador envia pedaços da página original (o rosto do choque do Blanka), converter esse pedaço também; o corpo do lado 1 fica na página 8 da VRAM e o do lado 2 na 10.

### 14. Rosto e nome na seleção

- **Objetivo:** o painel do Versus mostra o rosto e o nome do lutador enquanto Select está segurado.
- **Ferramenta:** `tools/select_faces_recipe.py`; passo a passo em [ROSTO_E_NOME_NA_SELECAO.md](ROSTO_E_NOME_NA_SELECAO.md), "Lutador novo".
- **Arte:** o dono do projeto entrega o PNG de 48x30, que parece esticado no arquivo e aparece quadrado (30x30) no jogo.
- **Atenção:** a fonte da tela não tem `Q V W X`, que já estão cadastradas como desenho; o nome cabe em 128 pixels.

### 15. Model View (no fim)

Depois de aprovado no jogo, inclua o lutador no Model View 1: [MODEL_VIEW.md](MODEL_VIEW.md#acrescentar-um-lutador-do-ex2).

### Ritmo de cada etapa

1. Implementar, rodar `check` e os testes, `python aot/gen_profile.py` quando um `*_recipe.h` mudar (o código do lutador roda nativo por variantes geradas: [NATIVO_VARIANTES.md](NATIVO_VARIANTES.md); lutador novo precisa entrar no `tools/xc_variant_images.py`), e a build incremental (`python tools/auto_session.py build --reuse-build`; uma build pesada por vez).
2. Teste manual do usuário.
3. **Só depois do teste manual**: versionar e registrar a etapa no `IMPORTAR_LUTADOR_EX2.md` (ou em um guia novo, para o lutador novo), com data.

## Lições aprendidas (Sagat)

Cada item: o que aconteceu, o que fazer no próximo lutador.

1. **Força de lançamento (`b3` do registro de golpe).** A tabela de chão (`0x801B5258`) é igual nos dois jogos; a de ar coincide por índice a partir de `0xA` (EX2 `0x801D8180[hi + 16 * classe]`, α `0x801B5298[hi - classe]`: com `hi = 0xF` dão 68/64/60/56 nas classes 0 a 3) e abaixo diverge (índice 1: 42 no EX2, 27 no α); além disso o α subtrai a classe do defensor (`0x801B5150`) salvo quando o bit `0x800` de `rec+0xC` está ligado. **Traduza pelo valor** (px/quadro desejado), nunca copie `b3`. A primeira versão do Tiger Storm copiou `b3` e o adversário foi lançado longe. `b5` é a elevação (`b5 << 7`; 8 é vertical pura). Guia: regras 11, 12 e 14 em `ex2_hits.py`; "Tiger Storm", reações dos três chutes.
2. **Reações do EX2 que não existem no α.** Reações acima de `0x52` (e `0x1C`/`0x1D`) viram `0x08` por padrão (regra 4). Para um golpe que importa, escolha a reação do α mais próxima e ajuste vetor e força (ex.: `0x58` do K2 do Tiger Storm virou `0x0E`, vertical, a 31 px/quadro). O teleporte e o giro próprios da reação não são reproduzidos.
3. **Não encurtar os tempos do EX2.** `STORM_S4_END` e `STORM_FIRE` encurtados fizeram a bola sair antes de o adversário cair. Valores atuais: 124 e `0x39`, os do EX2.
4. **Objeto emprestado do lutador hospedeiro: ler o handler primeiro.** O projétil tipo 6 do Shinku-Hado do Ryu tem comportamento fixo: o desenho 3D só acontece com `+7 != 0`; a soltura teleporta o objeto para um deslocamento fixo (`+0x170` à frente, y − `0x130`); a colisão exige o bit 1 de `+0x10C1`; o raio `+0x10C0` é também o tamanho do brilho 2D. Sem isso a mão brilhava e a bola não aparecia. Guia: "Final = projétil tipo 6..." e "Por que a bola na mão não aparecia".
5. **Método que resolveu os casos difíceis.**
   - **Vídeo de referência do EX2**, gravado pelo usuário e analisado quadro a quadro (ffmpeg: recorte da janela do jogo e mosaico, 8 fps), dos dois lados da tela.
   - **Coleta ao vivo pela porta de depuração** (`--debug-port`; comandos `read_ram`, `frame`, `set_snapshot`, `read_frame_ram_range`) com o jogo visível enquanto o usuário joga. Foi o que mostrou a bola existindo, mas longe e invisível, quando a leitura estática não explicava. O script usado fica em `.tmp/claude/sagat/storm/hold/coleta.py` (fora do Git); **vale promovê-lo a ferramenta em `tools/` no próximo lutador** (parametrizar lutador, lado, endereços e janelas).
6. **Versionar só depois do teste manual do usuário** e registrar cada etapa no guia, com data. Entregas que "passaram em tudo" estaticamente falharam na primeira partida mais de uma vez (poses de lixo, bola invisível, Cannon sem bola).
7. **Gancho que não dispara não avisa** (Blanka, 2026-12-25). O endereço precisa estar em `mod_instruction_sites` (`game.toml`), e o runtime aceita um só retorno de vblank por plugin: use o contador do núcleo (`xc_vblanks`). Confira por contador (`mod_counters`) que cada gancho novo rodou.
8. **Cobertura estática não é execução.** Rotas e contadores (`mod_counters`) provam que um caminho rodou; a leitura do código só diz que ele deveria rodar. O guia marca o que foi só lido (estado 8 da vitória, estado 16 do modo `0x13`).
9. **Sequências que dependem da distância: reposicionar o adversário enquanto ele está fora da tela** (ideia do usuário, Tiger Storm, 2026-12-18). Ajustar empurrões e raios não bastou: a bola na mão ainda falhava conforme a distância inicial e o tamanho do adversário. O que resolveu foi a rotina do golpe regravar o x do adversário (`fighter+0x68` → `+0x10`) a uma distância fixa do atacante enquanto ele está lançado para o alto (janela de quadros + limiar de y), somada a um raio um pouco maior (0x68). Aprovado com personagens pequenos e grandes. No próximo lutador, para golpes de várias etapas com acerto final por posição, use o mesmo recurso antes de mexer em forças de reação.

## Ordem de dependências entre arquivos (resumo)

`ex2_to_alpha.py` e `ex2_anims.py`/`ex2_hits.py` (dados) → `ex2_fighter.c` (mesmos bytes em C; paridade testada) → `extra_characters/<lutador>/` (`<lutador>_model.c`, `<lutador>_moves.c`, `<lutador>_voice.c`, receitas `.h`) → núcleo `extra_characters.c` e `CMakeLists.txt`/`game.toml` → build incremental → rotas → teste manual.

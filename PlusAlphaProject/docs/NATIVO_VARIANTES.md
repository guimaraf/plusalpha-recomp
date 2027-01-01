# Variantes nativas dos lutadores modificados (Sagat, Evil Sakura, Hayate, Blanka e Kairi do EX2)

Em 2026-12-18, o código que o mod Extra Characters grava nos overlays de lutador passou a rodar compilado (AOT), e não mais no interpretador.

## Problema

O plugin grava código nos overlays do lutador, na RAM, logo depois de o overlay ser lido do disco (gancho `0x8018ED60`):

- o Sagat, no overlay do Ryu (`PL0C`);
- a Evil Sakura, no overlay da Sakura (`PL19`);
- o Hayate, no overlay da Hokuto (`PL01`), desde 2026-12-25;
- o Blanka, no overlay do C. Jack (`PL08`), desde 2026-12-25;
- o Kairi do EX2, no overlay do próprio Kairi (`PL00`), desde 2026-12-29 (`KAIRI_1.bin` e `KAIRI_2.bin`; 0 PCs interpretados no lado 1).

Ele grava nos lados 1 (`0x80043000`) e 2 (`0x8008CA00`).

O runtime escolhe a versão compilada de cada função comparando o CRC dos bytes vivos com o CRC das variantes compiladas. Como nenhuma variante tinha os bytes alterados, esse código rodava no interpretador. Medida de 2026-12-15, com a Evil Sakura no lado 1: 43 PCs interpretados e cerca de 3,58 M de instruções.

## Solução

O runtime não mudou. A build passou a gerar e compilar as quatro versões alteradas da janela de código, como imagens extras do perfil AOT.

1. **Gerador:** `tools/xc_variant_images.py` monta, para Sagat e Evil Sakura nos lados 1 e 2, a janela do overlay exatamente como o plugin a deixa.
   - **Origem dos bytes:**
     - o overlay de estoque, lido do disco do Plus Alpha em setores inteiros;
     - as palavras dos `*_recipe.h`, aplicadas na mesma ordem do C.
   - **Disco do EX2 na build:** não é necessário. Do EX2 só vêm dados em tempo de execução: modelo, animações e voz.
   - **Faixas excluídas:** são preenchidas com zero e declaradas como excluídas no manifesto:
     - a cauda não escrita (RAM antiga);
     - as tabelas de dados;
     - os 0x70 bytes de voz do Sagat que vêm do EX2.
   - **Entradas declaradas:**
     - os inícios de rotina;
     - os alvos de `j`/`jal` e de ponteiros gravados;
     - os **pontos de retorno de desvios**. Quando o plugin troca uma instrução de estoque em `A` por `j` para código novo, e o código novo volta para `A+8`, o `A+8` fica órfão e precisa ser entrada própria. Exemplo: o gancho de voz do Sagat `0x8004477C` salta para `0x8004E300` e volta por `j 0x80044784`.
   - **Uso:**
     - `python tools/xc_variant_images.py generate --disc <cue> --out-dir <dir>`;
     - `check`, que gera duas vezes e compara.
2. **Pipeline AOT:** o `psxrecomp/tools/aot_overlay_pipeline.py` tem o método genérico `generated_image_files`.
   - O corpo da imagem vem de `--generated-dir`, com `sha256` obrigatório.
   - Com `trusted_entry_roots: true`, as entradas declaradas viram raízes de chamada (`call_root`) no `compile_overlays.py`, sem exigir `jr $ra`. Isso é necessário porque os desvios da Evil Sakura reaproveitam o frame de quem saltou e saem só por `j`.
   - A opção só é aceita nesse método. As imagens de estoque não mudam.
3. **Perfil e build:**
   - `aot/gen_profile.py` declara as quatro specs, e `aot/overlays.json` passa de 59 para 63 registros.
   - `tools/build_online.ps1` roda o gerador antes do AOT, só na origem `aot`. Se o gerador falhar, a build para.
   - O `CMakeLists.txt` lê a contagem esperada de `expected_records` do perfil.
   - Nenhuma imagem gerada vai para o Git: elas ficam em `<build>/aot-generated/`.

As funções que o mod não altera continuam casando com a variante de estoque. As alteradas ganham uma segunda variante no mesmo endereço, e o código novo ganha endereços próprios. Se uma guarda do plugin falhar e nada for gravado, vale a variante de estoque.

## Resultado (2026-12-18, build incremental `build-auto-20261215-152207`)

- **Imagens compiladas e auditadas:**

  | Imagem | Entradas exigidas | Variantes |
  |---|--:|--:|
  | Evil Sakura (cada lado) | 33 | 1.395 |
  | Sagat (cada lado) | 60 | 1.567 |

  Auditoria de codegen: `STATUS: CLEAN`.
- **Versus no monitor 1:**
  - Sagat × Evil Sakura e Evil Sakura × Sagat, com normais, especiais, teleporte, Hadouken no ar e super: **0 PCs interpretados** nas janelas dos overlays de lutador, nos dois lados.
  - Controle Ryu × Sakura: 0.
- **Oráculo:**
  - A RAM da janela, logo depois da carga, é igual byte a byte à imagem gerada fora das faixas excluídas, nos quatro casos.
  - `mod_counters` sem `*_guard` nem `*_mismatch`.
- **Evidências (fora do Git):** `.tmp/claude/nativo/ev4-a`, `ev4-b` e `ev4-c` (arquivos `medicao.json` e capturas).

## Hayate (2026-12-25, build `build-auto-hayate`)

- O perfil passou de 63 para 65 registros, com `HAYATE_1.bin` e `HAYATE_2.bin` (115 entradas cada).
- Versus no monitor 1, Hayate no lado 1 contra o Ryu: **0 PCs interpretados** nas janelas dos overlays de lutador. O roteiro teve
  Hisen-Zan → Tsumujikagero, Kamaitachi → Resshin, Raizan-Sho → Resshin, Oborozuki, Shiraha-Tenjin, Guard Break, arremesso e
  Orochi-Fujin completo.
- **Lado 2 (medido em 2026-12-25, `build-auto-blanka`):** Hayate no lado 2 contra o Ryu, 74 passos, **0 PCs interpretados** na janela
  do overlay. Entraram os normais, os especiais nas três forças, os quatro supers, o Orochi-Fujin completo, o Guard Break, os arremessos
  e o Kagura-Houzan (arremesso aéreo).

## Blanka (2026-12-25, build `build-auto-blanka`)

- O perfil passou de 65 para 67 registros, com `BLANKA_1.bin` e `BLANKA_2.bin` (115 entradas cada).
- Primeira medida: 1 PC interpretado por lado (`0x8004A338` e `0x80093D38`), a cauda comum das rotinas que traduzem o id da
  animação. Elas chegavam lá por `beq zero,zero`, que passa por cima de outras rotinas e não declara entrada. Com `j`, o
  gerador declara a cauda e ela roda nativa.
- **Lado 2 (medido em 2026-12-25, depois da correção):** Blanka no lado 2 contra o Ryu, 70 passos, **0 PCs interpretados** na janela do
  overlay. Entraram os normais, os especiais nas três forças, os quatro supers, os dois arremessos, o Guard Break e os links.
- **Regra para receitas novas:** desvio para uma cauda comum fora da própria rotina se faz com `j`, nunca com `beq`.

## Pullum com o patch (2026-12-28, build `build-auto-blanka`)

- O perfil passou de 67 para 69 registros, com `PULLUM_1.bin` e `PULLUM_2.bin` (2 entradas cada: as rotinas novas, na cauda zerada do arquivo).
- Versus no monitor 1, Pullum contra Pullum, com o Drill Purrus nas três forças, defendido e acertando, os links e o atalho do Res Arcana nos dois lados: **0 PCs interpretados** nas janelas dos overlays de lutador.

## Chun-Li com o patch (2026-12-28, build `build-auto-blanka`)

- O perfil passou de 69 para 71 registros, com `CHUNLI_1.bin` e `CHUNLI_2.bin`. As animações do EX2 ficam em `excluded_ranges`: só existem em tempo de execução.
- Versus no monitor 1, Chun-Li contra Ryu e contra Chun-Li, com o Hazan nos dois lados, os links e a folha de golpes: **0 PCs interpretados** nas janelas dos overlays de lutador.

## Lutadores com golpes do EX2 pelo motor comum (2026-12-29, build `build-auto-blanka`)

- As imagens saem de `EX2_PATCHES` em `tools/xc_variant_images.py`: `PULLUM` (com o Drill Purrus e o Kind Wind), `GUILE`, `RYU` e `CJACK`, duas de cada. O perfil tem 79 registros (com o Kairi do EX2). Os dados do EX2 ficam em `excluded_ranges`.
- Versus no monitor 1, Pullum e Ryu, Ryu e Guile, Guile e Pullum, C. Jack e Ryu, com o golpe novo sozinho, em ligação e na folha de golpes: **0 PCs interpretados** nas janelas dos overlays de lutador.
- Na primeira medida do Guile havia 1 PC interpretado (`0x8004A6B4`): o alvo de um `j` traduzido virava raiz no meio da rotina de desenho. O motor agora troca esse `j` por desvio.

## Conferência sem abrir o jogo (2026-12-29)

`python tools/native_gaps.py --build-dir <build>` confere, em 11 segundos, todo salto direto do código compilado dos overlays de lutador (52 do
disco e 20 dos mods). Falha se o alvo não for uma entrada nativa. Não vê saltos por tabela; para esses vale a medida no jogo.

- Na primeira rodada, os 52 overlays originais não tinham falha. As imagens dos mods tinham duas, agora em `EXTRA_ENTRIES`:
  - **Sagat, `0x80045158`:** a recusa do Hadouken do Ryu, para onde o portão da magia dele salta;
  - **C. Jack com o patch, `0x8004B0AC`:** o fim comum dos passos do Grand Slam Crasher.
- As rotinas antigas do Hayate e do Kairi que os golpes novos substituem ficam em `DEAD`: chamam código que não existe mais, e nenhum golpe chega
  a elas.

## Distribuição

O executável da release já inclui as variantes compiladas, como os demais overlays. O jogador continua informando:

- o disco do Plus Alpha;
- opcionalmente, o próprio disco do EX2 Plus, no recurso `ex2-disc`: no pacote Extra Characters, para o Sagat, o Hayate, o Blanka e o Kairi do EX2; no Character Patches, para a Chun-Li, a Pullum (Kind Wind), o Guile, o Ryu e o C. Jack.

Nenhum dado do EX2 é distribuído.

## Ao mudar uma receita ou importar outro lutador

- **Receita mudou:** depois de regenerar um `*_recipe.h`, rode `python aot/gen_profile.py`, porque o perfil fixa o `sha256` de cada imagem. Sem isso, a build recusa a imagem.
- **Lutador novo:** o gerador precisa conhecer a variante nova. Acrescente-a em `VARIANTS`/`STOCK_FILE` e na montagem da janela, siga o padrão das duas existentes e depois rode `gen_profile.py`.
- **Conferência:** depois da build, rode `python tools/native_gaps.py --build-dir <build>`. Em seguida, meça com `dirty_ram_stats` (`per_pc`) numa luta. A meta é zero PCs de overlay interpretados.

## Akuma, Shin Akuma e Evil Ryu com o patch (2027-01-01, build `build-auto-blanka`)

- O perfil passou de 79 para 85 registros, com `AKUMA_*`, `SHIN_AKUMA_*` e `EVIL_RYU_*` (3 entradas cada: o handler e a cena do Shungoku-Satsu, onde mudam palavras, e a rotina `hit2`). `tools/native_gaps.py`: 78 imagens, todo salto direto é nativo.

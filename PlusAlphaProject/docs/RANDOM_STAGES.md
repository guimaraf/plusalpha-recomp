# Random Stages (cenário aleatório no Versus)

Mod do próprio port, no catálogo do launcher (**Mods → Random Stages**, grupo Gameplay). Vem desligado por padrão. Quando está ligado, cada partida de **Versus offline** usa um cenário sorteado em vez do cenário do personagem do lado direito. Arcade, Survival, Team Battle, Practice e as partidas online continuam com o cenário original.

Opção **Music**:

- **Stage theme** (padrão): toca o tema do personagem "dono" do cenário sorteado. Por exemplo, Akuma x Bison no cenário da Sakura toca o tema da Sakura.
- **Character theme**: mantém a música original, que é o tema do personagem do lado direito.

## Arquivos

| Arquivo | Papel |
|---|---|
| `PlusAlphaProject/extra_mods/random_stages/random_stages.c` | Plugin `explusalpha.random-stages` (callbacks de instrução) |
| `PlusAlphaProject/mods/preloaded/packages/explusalpha.versus.random-stages/1.0.0/manifest.toml` | Feature, opção e plugin |
| `PlusAlphaProject/game.toml` | `[recompiler] mod_instruction_sites = ["0x80172F94", "0x80173354"]` |
| `PlusAlphaProject/CMakeLists.txt` | `PRELOADED_MODS_DIR` e fonte do plugin |

## Como o jogo escolhe cenário e música (SLUS-00548)

Os dois valores são gravados pelo handler da cena 13, a pré-luta. O handler começa em `0x80172DD0` e é chamado pela tabela de cenas `0x801AF960`, entrada 13. O trecho roda uma vez por partida e não roda a cada round: ele incrementa o subestado `0x801D39BA` e segue em frente.

| Endereço | Instrução | Efeito |
|---|---|---|
| `0x80172F94` | `sb v0, 0x39C0(at)` (`0xA02239C0`) | Cenário em `0x801D39C0` = tabela `0x801B64D0`[id do lutador do lado direito] |
| `0x80173354` | `sb v0, -0x35C5(at)` (`0xA022CA3B`) | `0x801DCA3B` = id do mesmo lutador |

- A música segue o **personagem**, não o cenário. O byte `0x801DCA3B` só é lido em `0x801048EC`, que toca a faixa da tabela `0x801AF894`[id] pela rotina `0x8016941C`.
- O carregador lê o cenário em `0x8018E384` e busca o `STG/SxxT.PAC` na tabela de arquivos `0x801EB210` (montada no boot, em `0x8018E014`). Os demais leitores de `0x801D39C0` são regras próprias de cada cenário, e por isso o valor certo precisa estar na RAM desde a gravação.
- O modo de jogo é o byte `0x801DC9D0` (1 = Versus), o mesmo critério do placar do Versus.
- A tabela `0x801B64D0` tem 15 cenários distintos: `01` a `0C`, `0F`, `10` e `11`. O sorteio usa só esses. Os cenários `00`, `0D`, `0E`, `12` e `13` não aparecem nessa tabela e são de modos especiais.

## O que o plugin faz

- Antes do `sb` de `0x80172F94`, e só se `0x801DC9D0 == 1`, o plugin troca `v0` por um cenário sorteado entre os 15. O sorteio usa um gerador do host, semeado na ativação.
- Antes do `sb` de `0x80173354`, com a opção **Stage theme**, troca `v0` pelo menor id de lutador cujo cenário na tabela `0x801B64D0` é o sorteado.
- O plugin não grava RAM do jogo, não chama código do jogo e não altera nenhuma instrução. O recompilador emite `psx_mod_instruction(...)` no código nativo dos dois pontos, então o trecho continua nativo e nada passa para o interpretador. Nenhum overlay é alterado.
- Contadores (`{"cmd":"mod_counters"}` na porta de debug): `random_stages.stage_applied`, `stage_skip_mode`, `music_stage` e `music_character`.

| Cenário | Dono (tema) | Também usam o cenário |
|---|---|---|
| `01` | Ryu | Akuma |
| `02` | Doctrine Dark | id `17` |
| `03` | Ken | — |
| `04` | Blair | Cracker Jack |
| `05` | Kairi | Hokuto |
| `06` | Pullum | — |
| `07` | Skullomania | id `16` |
| `08` | Zangief | — |
| `09` | Chun-Li | — |
| `0A` | Allen | Guile |
| `0B` | id `0A` (faixa do M. Bison) | M. Bison, id `11` |
| `0C` | Garuda X | Garuda, Evil Ryu |
| `0F` | id `13` | — |
| `10` | Darun | Dhalsim |
| `11` | Sakura | — |

## Limites

- **Online:** o framework limpa o plano de mods no netplay, então as partidas online mantêm o cenário original. Para levar o recurso ao online seriam necessários `content_negotiation` e um sorteio derivado do estado do jogo, igual nos dois jogadores.
- **Cenários especiais:** os de fora da tabela não entram no sorteio; não foram testados numa luta comum.

## Validação (2026-12-15)

- **Build:** `build-auto-20261215-152207`. Os dois `psx_mod_instruction` foram emitidos uma vez cada, e a auditoria de codegen saiu `STATUS CLEAN`.
- **Rotas no monitor 1:**
  - Versus com Character theme e Versus com Stage theme: quatro lutas em cada, todas com cenário sorteado e a música conforme a opção.
  - Arcade e Survival: o mod ficou inativo, só com `stage_skip_mode`.
  - Em todas: `miss_total` 0, e nenhum PC do executável interpretado fora das quarentenas já existentes.
- **Verificador independente:** aprovado.
- **Teste manual do usuário:** cerca de quatro lutas de Versus, todas com cenário diferente do P2 e o tema do cenário tocando.
- **Evidências** (fora do repositório): `relatorios/random_stages/`.

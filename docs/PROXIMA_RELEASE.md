# Próxima release: 24/12/2026

Registrado em 2026-12-20, atualizado em 2026-12-24, dia do lançamento. A versão 0.4.0 foi testada pelo usuário, que aprovou a publicação. O pacote, os textos e o passo a passo estão em `PlusAlphaProject/dist/LANCAMENTO-24-12/` (só local; comece pelo `LEIA-ME.md`).

## Plano

- **Data:** 24/12/2026, como presente de Natal para a comunidade.
- **Versão:** 0.4.0. A última publicada é a v0.2.53 (18/11/2026).
- **Vídeo:** pronto (22/12).
- **Model View 1 (ModelView Ex Plus):** sai junto, por pedido do usuário em 24/12, como download separado na mesma release (`ModelView-Ex-Plus-20261224.zip`). Ele mostra o Sagat e a Evil Sakura, por isso esperou esta data.
- **Depois de 24/12:** o usuário volta para outros projetos. Personagem novo leva muitas horas, então nenhum entra antes da release.

### Sigilo (decidido em 2026-12-20)

O repositório continua público como está. Os commits do Sagat e da Evil Sakura ficam no GitHub: quem olhar o histórico vê o que está sendo feito, mas não sabe se está pronto. Não haverá repositório privado nem reescrita do histórico.

O que **não** se faz antes de 24/12: tag, release no GitHub, notas de versão publicadas, anúncio, link no README ou pacote do Model View 1.

## Novidades desde a v0.2.53

Todos os mods abaixo são do próprio port, ficam na aba **Mods** do launcher e vêm **desligados por padrão**. As notas da release precisam dizer como ligá-los.

| # | Novidade | Para o jogador | Onde está | Situação |
|---|---|---|---|---|
| 1 | **Captura estável** | OBS (Display Capture) grava o jogo em tela cheia sem borda; antes a prévia ficava preta. A tela cheia também passou a usar a taxa do jogo (59,94 Hz) e a manter o ritmo ao lado de um monitor de 60 Hz | commits `93ddc4b`, `f09429c`, `a36b29b` (submódulo `psxrecomp`) | Validado com medição e confirmado pelo usuário em 14/12 |
| 2 | **Random Stages** | Cenário sorteado em cada luta, com opção de música (tema do cenário ou do personagem) | [RANDOM_STAGES.md](../PlusAlphaProject/docs/RANDOM_STAGES.md), `b0c1ce9` | Validado no **Versus offline**. Ver o alerta abaixo sobre o Survival |
| 3 | **Evil Sakura** | Personagem novo, variante da Sakura no Versus offline: segurar Select sobre a Sakura. Golpes próprios, Shakunetsu e defesa do Akuma, Hadouken aéreo, bola roxa e rosto retocado | [EVIL_SAKURA.md](../PlusAlphaProject/docs/EVIL_SAKURA.md), mod Extra Characters | Balanceamento fechado em 18/12 |
| 4 | **Sagat** | Importado do Street Fighter EX2 Plus, no lugar do Ryu no Versus offline: segurar Select sobre o Ryu. Golpes especiais, supers (incluindo Tiger Storm), voz e animações do EX2 | [IMPORTAR_LUTADOR_EX2.md](../PlusAlphaProject/docs/IMPORTAR_LUTADOR_EX2.md), mod Extra Characters | Concluído em 17/12; Tiger Storm corrigido em 18/12. **Exige o disco do EX2 Plus (USA) do próprio jogador**, indicado no launcher; sem ele, o Sagat não aparece |
| 5 | **Roupas dos novos personagens** | As três roupas da Evil Sakura com cores próprias e as três do Sagat com texturas repintadas | `722dbc3`, `ef7bac9` | Prontas |
| 6 | **Extra Skins** | C. Jack Skin 3: Seu Madruga (troca só a terceira roupa; vale nos modos offline) | [COSTUME_TEXTURES.md](../PlusAlphaProject/docs/COSTUME_TEXTURES.md), `67f0624`, `f48ed3d` | Testada pelo usuário numa luta completa em 20/12 |
| 7 | **PGXP sem frestas** | O mod opcional PGXP Precision abria linhas finas nos modelos dos lutadores, porque corrigia só parte dos vértices. Agora o modelo inteiro é corrigido | opção `PGXP` em `PlusAlphaProject/CMakeLists.txt` | Aprovado pelo usuário em 22/12. Savestates de versões anteriores não carregam |
| 8 | Técnico: overlays gerados do disco na release | Mais código do jogo rodando nativo | `386eec4` | Opcional nas notas |

**Alerta sobre o Survival (item 2):** o usuário lembra do Random Stages também no Survival, mas o código atual só sorteia no Versus. O plugin confere o byte de modo (`0x801DC9D0 == 1`) e, na validação de 15/12, o Arcade e o Survival ficaram com o cenário original. Antes de 24/12, escolher: estender ao Survival (código, build e teste) ou anunciar só "Versus".

Online: os três mods só agem offline (o netplay limpa o plano de mods), então as partidas online seguem com o jogo original.

## Ideias para depois (registradas, sem fazer agora)

- **Sagat, dano (conferido pelo usuário em 2026-12-21):** os danos estão iguais aos do original, nenhum ajuste necessário. O Sagat continua concluído.
- **Skullomania:** a roupa 3 dele repete a roupa 1 (observação do usuário). Ideia: trocar essa roupa por uma skin de homenagem a outro personagem que combine com o jogo. O personagem ainda não foi escolhido.
- **Training Hitbox (pedido em 2026-12-21, adiado para depois de 24/12):** mostrar as colisões só no modo Treino, ligadas por uma opção do launcher (seção nova "Gameplay", checkbox "Training Hitbox"), sem menu dentro do jogo. Nos outros modos nada muda. Estimativa: dificuldade média, de 2 a 4 sessões.
  - Já se sabe: o modo vem do byte `0x801DC9D0` (5 = Practice) e a cena de `0x801D39B8` (1 = luta), em `PlusAlphaProject/docs/VERSUS_NAMEPLATES.md`. Falta separar o Training do Expert. As colisões são esferas presas aos ossos (seções 6 e 7 do PAC, quadro em `+0x1DA`, ossos em `+0x244 + 0xC0·n`), em `PlusAlphaProject/docs/IMPORTAR_LUTADOR_EX2.md`. O desenho sobre a imagem usaria `psx_host_overlay_set_draw_cb` (`psxrecomp/runtime/src/host_overlay.c`), como as placas de nome, provavelmente só com OpenGL.
  - Parte arriscada: projetar as esferas na tela (matriz do osso, câmera, perspectiva). Uma ideia é calcular no desenho de cada parte do corpo (gancho em `0x8010C1E0`), quando o GTE já tem a transformação certa. Para pegar exatamente o que o jogo testa, um gancho na rotina de colisão (candidatas `0x8019EFD0` e `0x8015DDC4`).
  - Primeiro passo: uma investigação curta só dessa projeção, sem alterar arquivos. Os projéteis ficam para uma segunda etapa. A visualização só lê a RAM e desenha no host, sem risco para o netplay, os replays ou o determinismo.

## Skins: como funciona e o que não fazer

- **Só entram skins preparadas pelo dono do projeto.** Não haverá importação de skins pelo jogador, nem um sistema para trocar skin com facilidade.
- Fluxo: o usuário prepara a textura (PNG indexado, 16 cores, 4 bits, 256×256), confere no Model View como fica no personagem e se está pronta para o jogo, e entrega o PNG. O agente adapta e coloca no jogo seguindo [COSTUME_TEXTURES.md](../PlusAlphaProject/docs/COSTUME_TEXTURES.md): entrada na receita, `import`, `check`, `header`, feature no manifesto do pacote `explusalpha.extra-skins` (grupo "Extra Skins"), par em `k_swaps` e recompilação.
- Se mudar só o manifesto, atualize a cópia em `<build>/mods/bundled` ou faça um build; senão o launcher mostra o nome antigo.

## Conferências antes de publicar

- [x] Lista fechada em 22/12: o conteúdo da versão testada. O Random Stages é anunciado só para o Versus offline.
- [x] Build de release pelo fluxo de [RELEASE.md](../PlusAlphaProject/RELEASE.md).
- [x] Conferir no ZIP os três pacotes em `mods/bundled/`: `explusalpha.extra-skins`, `explusalpha.versus.extra-characters` e `explusalpha.versus.random-stages`. O `tools/package_release.py` copia a pasta inteira da build e falha se o catálogo diferir do declarado, então o Extra Skins vai junto se a build o tiver; falta só conferir no pacote.
- [x] Testar a abertura da build de release (22/12, pelo exe e pela pasta limpa no RecompLauncher).
- [ ] Sagat com e sem o disco do EX2 indicado no launcher.
- [ ] Uma partida online para confirmar que nada mudou (não testada na 0.4.0).
- [ ] Instalação automática pelo RecompLauncher: só dá para testar depois de publicar.
- [x] Notas da release e README em inglês, com o passo a passo para ligar os mods.
- [ ] Tag e release no GitHub só com a aprovação explícita do usuário.
- [ ] Depois de aprovada a build nova, remover a anterior e avisar (espaço em disco).

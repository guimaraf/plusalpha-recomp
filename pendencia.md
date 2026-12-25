# Pendências

Atualizado em 2026-12-20. Aqui fica só o que está aberto. O que já foi feito está em [`docs/pendenciasResolvidas.md`](docs/pendenciasResolvidas.md), e o plano completo em [`docs/PLANO_100.md`](docs/PLANO_100.md).

**Onde estamos:** Fase 3 em andamento, pausada em 2026-12-14 a pedido do usuário. Robôs estão provando a execução nativa dos overlays (ver §3); os testes manuais (Bloco B) vêm depois, só com o que eles não alcançarem.

| Métrica | Valor |
|---|---|
| EXE | 174.051 de 174.210 palavras de código (99,9087%); faltam 159 |
| Overlays, métrica oficial | 80,4301% (conta também os dados dos arquivos) |
| Overlays, só código (informativa) | 328.027 de 328.027 (100%) |
| Overlays, pontos de entrada vistos rodando nativos (heurística, 2026-12-14) | 9.458 de 10.644 (88,9%); 0 interpretados |

Build de referência: `PlusAlphaProject\build-auto-f30b`.

## 0. Release de 24/12/2026 (registrado em 2026-12-20)

Plano, novidades, decisões e conferências em [`docs/PROXIMA_RELEASE.md`](docs/PROXIMA_RELEASE.md). O usuário define antes de 24/12 o que entra; até lá nada é publicado.

- [ ] Lista final do que entra (decisão do usuário).
- [ ] Random Stages no Survival: hoje o código só sorteia no Versus. Estender ou anunciar só "Versus".
- [ ] Conferir no ZIP da release os pacotes Extra Skins, Extra Characters e Random Stages.

## Blanka (teste manual de 2026-12-25; corrigir em outro momento)

Detalhes em [`PlusAlphaProject/docs/BLANKA.md`](PlusAlphaProject/docs/BLANKA.md), "Pendências".

- [ ] Arremesso com chute no chão, que troca os lados; hoje só há o de soco.
- [ ] O adversário atravessa o chão e volta depois que o Blanka o solta do arremesso.
- [ ] Supers de uma barra não saem na mão do usuário; só o nível 3 sai.

## 1. Testes manuais (usuário joga, agente analisa)

O agente abre o jogo já com o coletor ligado e acompanha a sessão. Uso do coletor em `docs/PLANO_100.md`, Bloco B.

- [ ] **Preparação (agente):** escrever o roteiro da M1 e da M2. A primeira sessão também valida o coletor com a janela visível, que ainda não foi testado assim.
- [ ] **M1, golpes que o robô não fechou (pedido do usuário, 2026-12-13):** o usuário não refaz todas as rotas. O agente esgota o que o robô consegue e deixa aqui, por personagem, só os golpes ou situações que faltaram.
  - Os casos difíceis ficam com o usuário; o agente não insiste neles.
  - A lista entra depois da segunda passada do robô. Até lá, a cobertura por personagem muda a cada grupo.
  - Na pausa de 2026-12-14 faltavam 744 pontos nos personagens: 339 sem caminho no jogo (provados ou prováveis) e 405 ainda para o robô tentar. Nada disso é para o usuário testar ainda.
- [ ] **Fase bônus (pedido do usuário, 2026-12-13: fica com ele):** `BONUS.OVL` está em 0 de 272 pontos de entrada.
  - Como abrir: carregar o card com tudo liberado; ou, no Mode Select, com o cursor em Practice: Select, cima, cima, direita, cima, direita, cima, Select (um som confirma). Sequência conferida na tabela do EXE (`0x801B68C4`) e no texto da Tip 15.
  - O que fazer: jogar até o fim, perder uma vez, ver o replay e o menu de replay, usar Restart e chegar à tela de pontos e iniciais.
- [x] **M2, Expert até o fim:** feita pelo robô em 2026-12-14; não é mais preciso jogar.
  - As telas de conclusão dependem do total de testes aprovados entre todos os personagens: uma mensagem no 220º e "ALL CLEAR!" com a ilustração do elenco no 304º.
  - Com autorização do usuário, 219 e 303 testes foram marcados só na RAM de uma sessão separada, com cópia do card, e a lição 1 da Hokuto foi cumprida de verdade nos dois casos.
  - `card1.mcd` e `card1AllUnlock.mcd` já têm 304 de 304 testes, então neles essas telas não aparecem mais.
- [ ] **M3, telas que faltam:**
  - ranking e entrada de nome no Survival (é preciso vencer lutas);
  - pausa durante o replay.
- [ ] **M4, memory card e Arcade até o final:** endings e créditos. O robô zerou o Arcade com o Ryu em 2026-12-13 e observou `END.OVL` e `MC_I.OVL` em execução nativa; faltam os outros endings. Para ver o final normal, é preciso zerar sem perfects, senão entra a luta secreta contra o Akuma.
- [ ] **M5, Skullomania:** comparar com o MiSTer o cancelamento de especial de level 2, que no recomp fica cerca de 1 s desenhando a cada 2 ou 3 vblanks.
- [ ] **M6, sensação de jogo:** depois do Bloco C.
- [ ] **CPU e temperatura** com a máquina ociosa: teste ainda sem resultado.

## 2. Decisões do usuário

- [ ] **159 palavras do EXE:** a M2 já rodou e resolveu a maior parte da dúvida. Falta o seu aval para as duas primeiras linhas.

  | Faixa | Palavras | Situação | Proposta |
  |---|---:|---|---|
  | `0x8015547C` | 75 | **Vista executando em 2026-12-14** (13 blocos, 0 misses). É a provocação do boneco do Expert: ao errar o último golpe de um combo, há 1 chance em 32 de o Evil Ryu cruzar os braços e virar o rosto | Entrar como seed |
  | Cluster `0x801AB180` | 47 | Sem nenhuma referência encontrada | Excluir da métrica, com a prova registrada |
  | Padding e dados | 37 | 14 de padding e 23 de dados; não são código executável nesses endereços | Excluir da métrica |

- [ ] **Métrica oficial dos overlays:** trocar para a que conta só código (F3.7).
- [ ] **Promoção** de `generated-online` e do baseline no fim da Fase 3 (F3.7).
- [ ] **Quarentenas SIO (`0x801AB1F4`) e SMC (`0x801AB2C0`):** modelo fiel ou exclusão documentada (Fase 5).

## 3. Trabalho do agente

Antes dos testes manuais (execução nativa dos overlays, em andamento):

- [ ] **Segunda passada dos golpes** (`overlay_sweep.py --second-pass`): faltam `00`, `07`, `0A`, `0C`, `0D`, `0E`, `12`, `14` e `19`.
- [ ] **Rodada dirigida com condições lidas no código** (preparada, ainda não rodou):
  - poses de derrota e de vitória por tempo, e poses sorteadas;
  - Pullum: baixo+MP no ar, e frente+MP em adversário agachado;
  - D. Dark: depois do fio (236+P), trás+soco;
  - Sakura: LK LK trás LP HP;
  - Akuma: giro ou magia no ar cancelados com baixo+MK;
  - Zangief: arremesso de chute pelas costas, com o adversário tonto ou provocando. Se falhar, vai para a lista do usuário.
- [ ] **Survival e Time Attack longos** (`arcade_bot.py`).
- [ ] **Build de release com overlays do disco:** gerada e empacotada localmente, sem publicar; falta testar a abertura.

Depois dos testes manuais:

- [ ] **F3-L:** lotes com os PCs novos que a M1 a M4 revelarem.
- [ ] **F3.6:** rodada final de rotas.
- [ ] **F3.7:** documentação, verificação e preparo da promoção.
- [ ] **Fase 4, modos sem execução completa:**
  - Arcade com os endings dos 23 lutadores e os créditos (16 endings nunca vistos);
  - Survival com vitórias;
  - Team Battle em rota automática (manualmente já foi jogado até o fim).
- [ ] **Fase 5:** ligar a métrica ao build de release; atualizar a documentação e as notas de release.

## 4. Observações e itens técnicos (não bloqueiam)

- [ ] **Cenário do Dhalsim:** a tela travou marrom por cerca de 0,5 s ao entrar no cenário, no Arcade. Aconteceu uma única vez (2026-11-26, build de telemetria).
  - O host ficou cerca de 350 ms esperando o sistema; não houve miss nem PC novo. Hipótese: carga da própria telemetria.
  - Se reaparecer: avisar antes de entrar no cenário, gravar a `gpu_timeline` e comparar com o renderer por software e com a build release.
  - Evidência: `relatorios\fase2\pente-fino\sessao-6\hitches\hitch_36344.json` e `atencao\dhalsim_38959.json`.
- [ ] **`test_seed_preview_overlay.py`:** 2 testes desatualizados. Esperam que as entradas de `MOV` e `QUES` criadas na F3.0b ainda não existam.
- [ ] **Testes do `psxrecomp`:** 7 falhas no `ctest`.
  - Guardas de texto desatualizadas: `native_wide_line_batching`, `gl_internal_scale_guards`, `mod_load_acceleration` e `mod_owned_display_controls`.
  - Falha de link: `ws_cull_edge_interp_test` e `draw_distance_interp_test`.
  - `cli_retail_bios_profile` precisa da BIOS SCPH5552.
  - Fora do `ctest`, também falham `test_gpu_gp0_history_guard` e `test_memory_debug_trace_guard`.
- [ ] **Toolchain portátil:** validar a instalação do zero, com a pasta `tools\` vazia e download.
- [ ] **`jr` indiretos:** restam 41 em formas que o resolvedor não reconhece, entre eles `0x801A29D4`. Funcionam pelo dispatch e não afetam a métrica. Uma varredura contou 195, e a diferença não foi explicada.
- [ ] **Saída das rotas:** o `quit` responde "emu busy or frozen", embora o processo saia com código 0. Causa não investigada.
- [ ] **Agregado do `boot_to_fight`:** às vezes sai com `exe_pcs_interpretados` vazio, enquanto a telemetria final lista os 6 PCs da quarentena. Provável momento da amostragem.
- [ ] **`0x801937DC` (PadStop):** o destino depende da imagem de BIOS (SCPH1001 ou OpenBIOS). O fallback cobre os dois casos, mas isso não foi testado em execução.
- [ ] **Índices de modo sem rota automática:** 2, 4, 5, 12 e 22 a 24.
- [ ] **Opcional, 144 raízes órfãs do EXE (P01 a P08):** só têm cobertura estática. Uma rota com fntrace armado daria evidência de execução.
- [ ] **Opcional, 27 variantes de MC/END:** a explicação é inferida. Uma leitura da RAM em `0x800D6400..0x800D7EDC`, com o menu de modos aberto, fecharia a questão.

## 5. Comparações com o hardware

- [ ] **Input lag, MiSTer x recomp:** aguarda uma câmera de 240 fps ou mais.
  - Filmar a tela e o controle juntos e contar os quadros entre o botão descer e o soco aparecer.
  - Cenário: Ryu P1, soco fraco em pé, cerca de 20 repetições em cada plataforma, com o mesmo monitor e o mesmo controle.
  - Vídeo só da tela não basta, porque não mostra o instante do botão. A parte interna do recomp já é medida por `PlusAlphaProject/tools/capture_input_response.py`.
- [ ] **Contagem exata de frames perdidos:** gravar o recomp a 60 fps no combate Akuma x Kairi e analisar com o mesmo método dos vídeos do MiSTer.
- [ ] **Memory card:**
  - gravar no MiSTer a mesma tela de load e save, para saber se a espera de 2 frames é do jogo original;
  - conferir o tempo de ACK e de byte do cartão contra DuckStation ou Mednafen;
  - medir o engasgo do save na build release;
  - avaliar compilar as rotinas de cartão da BIOS e explicar o bit 17 do `SR` nesse trecho.

## 6. Melhorias futuras (Fase 6, só depois da Fase 5)

Todas opcionais; o modo fiel continua disponível. Detalhes em `docs/PLANO_100.md`, Fase 6.

- [ ] Memory card instantâneo, com as mesmas telas do console.
- [ ] Caixas de colisão visíveis.
- [ ] Reapresentar o frame repetido a cada vblank, para a linha de frame time ficar reta (hoje a pausa aparece como 30 fps e os vídeos como 15 fps no OpenGL).
- [ ] Overclock de CPU, desligado por padrão, para tirar as lentidões do jogo original.

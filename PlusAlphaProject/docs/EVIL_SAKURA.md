# Evil Sakura (variante da Sakura no Versus)

Parte do mod **Extra Characters** do próprio port (catálogo do launcher, **Mods → Extra Characters**, grupo Gameplay; antes o mod se chamava "Evil Sakura"). Vem desligado por padrão. O mesmo mod traz o Sagat (Select sobre o Ryu; ver [Importar lutadores do EX2](IMPORTAR_LUTADOR_EX2.md)). Quando está ligado, o **Versus offline** ganha uma variante da Sakura, escolhida como o jogo já faz com as variantes ocultas de Akuma, M. Bison e Garuda:

1. Leve o cursor até a Sakura e **segure Select**. O cursor e a moldura do retrato ficam amarelos, e o painel mostra o rosto e o nome dela ([ROSTO_E_NOME_NA_SELECAO.md](ROSTO_E_NOME_NA_SELECAO.md)).
2. Confirme com qualquer botão. O botão escolhe a roupa, como na Sakura normal.

A Evil Sakura tem:

- **cores mais escuras** nas três roupas, com a pele no tom do Evil Ryu, blusa cinza escuro e faixa preta;
- **olhos vermelhos**, preenchidos como os do Evil Ryu;
- o **teleporte** do Akuma e do Evil Ryu, com os mesmos comandos e a mesma animação: 623 ou 421 + três socos, 623 ou 421 + três chutes;
- **Hadouken roxo escuro**, como o do Akuma;
- **Hadouken no ar** (236 + soco durante o pulo), com o movimento do Zanku Hadouken do Akuma: a pequena parada no ar, o recuo para trás e para cima depois de soltar a magia e a mesma queda. A animação é a `0x308` da própria Sakura (43 quadros; a pose fica no último quadro até o pouso). A magia se forma e sai da palma da mão da frente (desde 2026-12-27; antes se formava no peito). Ela grita "Hadouken". A magia é a dela, pequena e roxa, desce na diagonal como a do Akuma e percorre a mesma distância do Hadouken dela no chão; some se tocar o chão antes. No ar não há carga;
- **Shakunetsu Hadouken do Akuma como golpe especial** (63214 + soco, no chão): não gasta barra, tem 3 acertos, é anulado por qualquer magia e usa a bola roxa do Hadouken dela. Enquanto concentra, ela rosna, como o Akuma (desde 2026-12-27; antes dizia "Hadouken"). Não é super (no overlay do Akuma ele é especial; só a Command List o rotula como super);
- **normais trocados**: chute fraco em pé com a `0x201` do banco comum (2026-12-18), chute médio em pé com a `0x202` do banco comum, chute forte em pé com a `0x304` da Blair (`PL/P05.PAC`) e soco fraco no ar com a `0x20B` do banco comum;
- **soco fraco em pé ligando em chute fraco em pé** (2026-12-27), que por sua vez liga em Shouoken ou no Shinku-Hadouken. O Shunpukyaku e o Hadouken saem, mas dá para defender. A Sakura normal não tem esse combo;
- **Shouoken médio ou forte ligando em Haru-Ichiban com `214 + chute`** (2026-12-27), do primeiro acerto até antes do último e só com ela no chão; o comando completo continua valendo. Como foi feito e medido: [LINKS.md](LINKS.md);
- **Midare-Sakura com `236 236 + chute`** (2027-01-01); o `236 23 + chute` da Sakura normal continua valendo;
- **Shungoku-Satsu de nível 3** (2027-01-01; `LP LP 6 LK HP`): gasta as três barras, tira 60% da vida, e ela desliza até o adversário em vez de correr. Não existe mais a versão de uma barra;
- o **fim do Shungoku-Satsu** com a animação do Evil Ryu: no flash ela fica de braços cruzados, de costas para a câmera, e depois faz a pose final do Evil Ryu;
- **vitória do round** com a pose da Kairi (reverência e braço erguido);
- **vitória da luta** com a pose do Evil Ryu (braços cruzados, de costas).

O restante é a Sakura: vozes, os demais golpes, cenário e música continuam os dela. Sakura normal contra Evil Sakura funciona, e as duas podem ser Evil Sakura. Arcade, Survival, Team Battle, Practice e as partidas online continuam com a Sakura original.

## Arquivos

| Arquivo | Papel |
|---|---|
| `PlusAlphaProject/extra_mods/extra_characters/extra_characters.c` | Plugin `explusalpha.extra-characters` (antes `evil_sakura.c` e `explusalpha.evil-sakura`): núcleo com a seleção comum dos extras e o despacho dos passos de carga (interface em `extra_characters.h`) |
| `PlusAlphaProject/extra_mods/extra_characters/evil_sakura/evil_sakura.c` | Cores, teletransporte, Hadouken aéreo, Shakunetsu e normais trocados da Evil Sakura |
| `PlusAlphaProject/extra_mods/extra_characters/evil_sakura/evil_sakura_recipe.h` | Receita gerada: posições, tamanhos, CRCs, palavras novas e cores |
| `PlusAlphaProject/tools/evil_sakura_recipe.py` | Gera e confere a receita (`check`, `header`, `preview`, `live`) |
| `PlusAlphaProject/mods/preloaded/packages/explusalpha.versus.extra-characters/1.0.0/manifest.toml` | Feature `extra-characters` e plugin (antes pacote `explusalpha.versus.evil-sakura`, feature `evil-sakura`; quem tinha o mod ligado precisa ligar de novo) |
| `PlusAlphaProject/game.toml` | Endereços em `[recompiler] mod_instruction_sites` (seis da Evil Sakura; o Sagat acrescenta `0x80163DDC`, `0x8010C1E0` e `0x80167E58`) |
| `PlusAlphaProject/CMakeLists.txt` | Fonte do plugin |

## Desenho

### Mesmo id, sinal por lado

A variante **mantém o id `0x19`**. O id `0x1A` já tem uso no jogo (célula Random da grade e o banco `SND/DEMO.PAC`), e um id novo exigiria crescer tabelas de 26 entradas no executável e em todos os overlays. O plugin guarda, por lado, se a variante foi escolhida. Cada lado carrega a sua cópia do PAC e do overlay, então a mudança vale só para o lado que escolheu.

### Sem bytes do jogo no repositório

O código e as animações do teleporte são copiados **do disco do próprio jogador**, em tempo de execução, dos arquivos do Ryu (`OVL/PL0C_1.OVL` e `PL/P0C.PAC`) e do PAC da Sakura (`PL/P19.PAC`) e do PAC da Kairi (`PL/P00.PAC`, só para as poses de vitória) e do PAC da Blair (`PL/P05.PAC`, chute forte em pé). O Hadouken no ar e o Shakunetsu vêm dos arquivos do Akuma (`OVL/PL10_1.OVL` e `PL/P10.PAC`); o Hadouken no ar usa só o código dele e a animação `0x308` é da própria Sakura. A receita guarda só posições, tamanhos, o CRC de cada trecho e as palavras que a ferramenta calcula (saltos e endereços). As cores novas são calculadas pela ferramenta a partir das paletas da Sakura.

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
- **Espaço:** ver "Espaço" na seção do Hadouken no ar. A pose de guarda da Kairi (`0x2F`/`0x30`, cerca de 2,4 KB) ficou de fora por falta de espaço.

### Hadouken no ar

Transplante do Zanku Hadouken do Akuma (overlay `PL10`, id `6` do estado `0x13`), com a magia da própria Sakura.

- **Comando:** 236 + soco no ar. O teste é encadeado depois dos quatro blocos do teleporte (o desvio do fim deles vai para `air_block`, que devolve o controle a `0x80044BE0`). Ele usa o registro de comando livre `0x1364`, a tabela 236+P da própria Sakura (`0x80043064`, idêntica à do Zanku em `0x800431A0`), exige `0x1513 == 3` (no ar), a permissão `0x8015D718` com classe 6 e que não haja outra magia dela ativa (o mesmo teste que o Akuma e a Sakura fazem). No sucesso entra no estado `0x13` com o id `0xE` e termina no código do Hadouken da Sakura (`0x80044D6C`), que grava a força e o ganho de barra.
- **Handler (id `0xE`):** cópia do handler do Akuma (`0x80046E44..0x800470F8` e `0x800471D0..0x800471FC`), com os desvios relocados. Ajustes: animação única `0x308` (a própria Sakura; era a `0x337`, cópia do Zanku, até 2026-12-16); a magia criada é a da Sakura (tipo `0xE`, sem carga); voz `0x18` (a "Hadouken" dela; a do Akuma é `0x14`); as velocidades do recuo vêm de uma cópia da tabela do Akuma (`0x80043130`); o cancelamento em golpe no ar do Akuma (`0x800470F8..0x800471D0`, que leva ao Tenmakujinkyaku) não é copiado. Três chamadas passam por rotinas curtas: no início zera `0x13A0`, `0x13A4` e `0x13A8` (sinal de soltar, carga e voltas); ao criar a magia zera o byte 3 dela; no quadro 10 liga `0x13A0`, o sinal que solta a magia da Sakura.
- **Física (igual à do Akuma, medida nos dois):** ao entrar, vy = 4 px/quadro para cima com gravidade `-0x2000` e sem velocidade horizontal; o quadro 7 fica parado 4 ticks; no quadro 10 a magia sai e ela recua (10, 11 ou 12 px/quadro para trás, conforme o botão) e sobe (26 px/quadro, gravidade `-0x12000`); aterrissa no estado `0xC`.
- **Magia:** a da Sakura, sem carga (velocidade 304, duração 44, a menor). Dois ganchos no código dela: ao soltar (`0x80049BB8`, `jal 0x80159E90` → `proj_release`), se o dono está no id `0xE`, a direção passa a ser a do Zanku para aquela força e a rapidez fica a do Hadouken dela, então o percurso é o mesmo da magia do chão; o ponto de saída passa a ser o do Akuma (`0xE00` à frente em vez de `0x1700`, a mão da pose do ar). Em voo (`0x80049E5C`, `jal 0x80159FD8` → `proj_move`), a magia do ar some ao chegar a `y = -0x20`, como no fim da duração. A magia do chão ganha `vy = 0` explícito ao sair. Na criação (`0x80049934`, `jal 0x80194990` → `proj_tilt`, logo depois de a Sakura zerar `0x48`), a magia do ar recebe a inclinação que o Akuma dá à dele (`0x48`, tabela `0x80044A58`: `0x2B0`, `0x278` e `0x240`, cerca de 60, 55 e 51 graus para fraco, médio e forte), então o sprite fica na diagonal em que desce; a do chão continua com 0.

| Força | Velocidade (`0x40`) | vy (16.16) | por quadro |
|---|---|---|---|
| Fraco | 113 | `-0x11A41C` | 7,1 para a frente, 17,6 para baixo |
| Médio | 148 | `-0x109BE7` | 9,3 e 16,6 |
| Forte | 182 | `-0xF3333` | 11,4 e 15,2 |

  São a direção do Zanku (8/20, 10/18, 12/16 px por quadro) com a rapidez de 19 px/quadro do Hadouken da Sakura; a ferramenta calcula a partir do executável (tabela `0x801B2990`) e do overlay do Akuma (`0x80044A4C`) e o `check` confere.
- **Bola na palma (2026-12-27, aprovado no teste manual):** enquanto a lutadora segura a magia, o jogo a põe no meio das duas palmas (cada uma é a matriz do osso, em `+0x784` e `+0xA84` da lutadora, com `0x40` à frente). Na pose do Akuma as mãos ficam juntas; na `0x308` uma vai à frente e a outra para trás, e o meio caía no peito.
  - **Correção:** a chamada em `0x80049BEC` (`jal air_hand`, em `0x800446E4`) troca a primeira mão pela da frente (`+0xA84`), só com o golpe `0xE`. Hadouken do chão e Shakunetsu seguem com as duas.
  - **Medido:** a bola coincide com a palma em todos os quadros da concentração, nas três forças e nos dois lados. Antes ficava a 139 unidades dela. O ponto de soltura já ficava logo à frente da palma (16 unidades) e não mudou, então velocidade, alcance e trajetória são os mesmos.
  - **Ao trocar a animação de um golpe com magia:** confira as duas mãos na pose nova antes do teste manual.
- **Animação:** desde 2026-12-17 é a `0x308` da própria Sakura (43 quadros; a pose para no último quadro até o pouso, que é decidido por `0x8015D368` e não pelo fim da animação). Não há mais cópia do Zanku no banco: a `0x337` agora é a animação do Shakunetsu (ver a seção própria). A entrada da `0x308` na tabela de caixas é zerada, porque ela agora só serve a esse golpe (o soco fraco no ar passou a ser a `0x20B`). Até 2026-12-16 a animação era a do Zanku (`P10.PAC`, índice `0x16`, 80 quadros, terminador "para"); a validação daquela época está nas seções de validação abaixo.
- **Espaço:** o código novo fica na área livre logo depois do teleporte. As animações liberadas pela Evil Sakura (`0x315`, `0x324`, `0x325`, `0x32E`, que ela não toca mais) cedem as poses e os registros (cerca de 9 KB em seis trechos, `es_pac_free` no cabeçalho), e o índice delas passa a apontar para `0x333`, `0x334` e `0x336`. A `0x316` fica: o executável a usa em reações de dano (estado `0x1C`) com o banco do atacante. A ferramenta distribui os registros e as poses (em pedaços de quadros consecutivos) entre o resto da área livre e esses trechos, e confere que nenhum byte de outra animação é tocado. Posição e sobra atuais, depois do Shakunetsu e dos normais: ver "Espaço" na seção do Shakunetsu.
- **CPU:** o número do golpe para a IA é `0xE`, que a IA da Sakura nunca escolhe. O Shakunetsu usa o `0xF`, que ela também nunca escolhe.
- **Atraso de carga do R3000A:** o processador não espera um `lw`/`lh`/`lbu` terminar; o registro carregado só pode ser lido duas instruções depois. O `check` confere isso em todo o código novo e no handler copiado. A rotina curta da vitória da rodada anterior lia o valor logo depois do `lhu` e ganhou um `nop` (o interpretador do runtime entrega o valor na hora, por isso o defeito não aparecia no jogo).

### Normais trocados (2026-12-17)

Só na Evil Sakura. A tabela de ids dos normais fica em `0x80043128` (18 halfwords: em pé, agachado e no ar). As duas palavras trocadas, cada uma com guarda na palavra original, são:

| Endereço | Antes | Depois | Efeito |
|---|---|---|---|
| `0x8004312C` | `0x03020301` | `0x02010301` | chute fraco em pé: `0x302` → `0x201` (banco comum; 2026-12-18) |
| `0x80043130` | `0x03040303` | `0x03040202` | chute médio em pé: `0x303` → `0x202` (banco comum) |
| `0x80043140` | `0x03090308` | `0x0309020B` | soco fraco no ar: `0x308` → `0x20B` (banco comum) |

- **Chute forte em pé:** continua o id `0x304`, mas a animação passa a ser a da Blair (`PL/P05.PAC`, banco 3, índice 4; 40 quadros, termina "para").
  - **Armadilha:** no banco da Sakura, o índice da `0x304` e o da `0x322` (chute final do Haru-Ichiban) apontam para o mesmo registro (`0x5AC`). Por isso a cópia da Blair (registro e poses) vai para espaço livre e só `bank[4]` é reapontado; `bank[0x22]` continua `0x5AC`. O `check` confere os dois índices.
  - A `0x303` foi liberada: o índice 3 aponta para a `0x333`, e o espaço dela volta ao pool. Em 2027-01-01 a `0x302` (o chute fraco antigo) foi liberada do mesmo jeito.
- **Caixas:** o esqueleto da Sakura e o da Blair são idênticos (19 ossos), então as esferas se copiam 1:1.
  - Esferas `0x10..0x13` da Blair (32 B) para o chute médio `0x202`, porque as da Sakura estavam no osso 17, a perna errada.
  - Entrada de seção 7 da `0x304` (22 B) e esferas `0x14..0x16` (24 B) da Blair.
  - A entrada `0x20B` da Sakura já era igual à da `0x308` antiga.
  - A entrada da `0x308` é zerada (ver "Hadouken no ar").
  - Os registros de dano 4 e 5 continuam os da Sakura.
- **Chute fraco em pé `0x201` (2026-12-18):** antes a `0x302`, a mesma animação do chute médio antigo, só mais rápida. Nem a Sakura nem as outras lutadoras (Blair, Chun-Li, Pullum, Hokuto) têm entrada de caixas para a `0x201`; os lutadores que têm (Ryu, Ken, Akuma, Kairi e outros) acertam com o osso `0x0E`, do quadro 3, por 6 a 8 quadros. A palavra da `0x201` na tabela de entradas (0 na Sakura) passa a apontar para a entrada da `0x302`, o chute fraco dela: registro de dano 3 e esferas `0x0C..0x0F` no osso `0x0E`, até a ponta do pé. Só a duração da janela muda, de 3 para 7 quadros (`NORMAL_LK_WINDOW`, byte +14 da entrada), a janela da `0x201` do Ryu. A `0x302` não é mais tocada pela Evil Sakura.
- **Links novos (2026-12-27, aprovados no teste manual):** soco fraco em pé em chute fraco em pé, e `214 + chute` como Haru-Ichiban durante o Shouoken médio ou forte que acertou. Os handlers dos três golpes fracos (`0x80044618..0x8004475C`) dividem uma rotina, e o espaço que sobrou guarda o atalho. Medidas, endereços e motivos em [LINKS.md](LINKS.md).
- **Atenção ao jogar:** o chute médio novo é mais curto que o antigo. O handler em pé termina no fim da animação, então a recuperação encurta junto.

### Shakunetsu Hadouken (2026-12-17)

Transplante do Shakunetsu do Akuma (overlay `PL10`) como **golpe especial**, id `0xF` do estado `0x13`. O Messatsu Gohado e um segundo especial de Hadouken foram descartados pelo usuário: seriam redundantes com o Hadouken e o Shinku dela.

- **Comando:** 63214 + soco, no chão, sem gastar barra. Registro de comando livre `0x1368` e tabela 63214+P (tipo 0, `2000 6000 4000 C000 8000`, máscara `0980`). O `shk_block` é encadeado depois do bloco do Hadouken no ar. Teste igual ao do Akuma: não no ar, permissão classe 6 e magia livre. Ganho de barra +5, como o Akuma.
- **Handler:** cópia do handler do Akuma (`0x80046B8C..0x80046E44`, 174 palavras), relocada. Animação `0x337` nos três sítios (`0x80046C64`, `0x80046CAC`, no delay slot de um `jal`, e `0x80046DF4`, que viram `ori a1,zero,0x337`). A magia é a tipo `0xE` da Sakura, com a voz `0x06` (o rosnado, ver abaixo; até 2026-12-27 era a `0x18`, "Hadouken").
- **Animação `0x337`:** no Akuma, as três forças `0x313..0x315` apontam para o mesmo registro (`P10.PAC`, índice `0x13`, 80 quadros). Copiado uma vez, terminador "para".
- **Caixas da `0x337`:** a entrada do Akuma, reescrita para o registro 62, a esfera de ataque 7 e o corpo extra 12, nos lugares livres. Ocupa o espaço da entrada da `0x303`; a palavra `box[0x303]` foi zerada. Os registros de dano 51..53 do Akuma foram copiados para 62..64.
- **Magia:** é marcada com `+0xA = 3` no `proj_release` (0 em todo outro lançamento). Para a magia marcada, o lançamento grava a velocidade do tipo 8 do executável (`0x100`, `0x120` e `0x140`), vida `0x60`, raio `0x20`, sprite `0x4C`, `+0xE = 0` e `+0x72 = 62`.
- **Estágio de acerto:** `shk_disp2` substitui o `jal 0x80049E7C` em `0x80049710`. A magia marcada vai para o `shk_stage2`, cópia reduzida do estágio 2 do Akuma: pausa de 3 tiques, velocidade `>>3`/`<<3`, `+0x72++`. No último acerto ela chama a explosão da Sakura (`0x80049EE8`). As outras magias seguem o caminho original. O choque com outra magia é do executável, igual para todas.
- **CPU:** o número do golpe para a IA é `0xF`, que a IA da Sakura nunca escolhe.
- **Rosnado (2026-12-27, aprovado no teste manual):** a voz começa no início do golpe e a bola sai cerca de 22 quadros depois, então ela dizia "Hadouken" ainda concentrando. O Akuma rosna nesse trecho (voz `0x19` dele).
  - **Lugar do som:** o banco dela (`SND/P19S.PAC`) tem um tom sem amostra, o 6 do programa 0, e a fala `0x06` da lista dela já aponta para ele. Nada no jogo pede essa fala para a Sakura. O gancho `0x801683D8` (logo depois da leitura do banco, o mesmo do Sagat) acrescenta uma amostra de 3.312 bytes no fim do banco e aponta o tom 6 para ela. Quem toca é a função de voz do jogo, com o volume e o canal de sempre.
  - **De onde vem:** nenhum áudio fica no repositório. O plugin monta o som do disco do jogador, a partir do "kuuuu" do "Shinkuu" dela (amostra 11): 196 trechos de dois períodos da voz, reposicionados para um tom mais grave (de 306 a 462 Hz) com o mesmo timbre, mais tremor, sopro, passa-baixa que abre até o disparo e envelope com o pico em 0,37 s. O dono escolheu esta versão entre quatro.
  - **Arquivos:** `evil_sakura_growl.h` (gerador), `evil_sakura_growl_recipe.h` (gerado por `tools/evil_sakura_growl.py header`, a partir de `tools/evil_sakura_growl.json`) e `tools/tests/test_evil_sakura_growl.py`.
  - **Guarda:** o banco lido tem de bater com o CRC do disco. Se não bater, nada é escrito e o golpe sai sem voz. Contadores: `evil_sakura.growl_applied`, `growl_guard` e `growl_failed`. A Sakura normal não muda.
- **Nocaute:** a rotina do golpe final lê além da tabela por golpe com os ids `0xE` e `0xF`, como o teleporte já fazia; os bytes lidos são os mesmos do nocaute com o Hadouken no ar. Sem trava.
- **Endereços finais (lado 1; o lado 2 soma `0x49A00`):**

| Item | Endereço |
|---|---|
| links: golpes fracos e atalho do Haru-Ichiban; `air_hand` em `0x800446E4` | `0x80044618..0x8004475C` |
| tabela de handlers (16 entradas) | `0x8004B000` |
| `shk_block` | `0x8004CA7C` |
| `proj_release` | `0x8004CC00` |
| `shk_disp2` | `0x8004CD0C` |
| `shk_stage2` | `0x8004CD24` |
| handler do Hadouken no ar | `0x8004CF88` |
| handler do Shakunetsu | `0x8004D268` |
| registro da `0x337` | `0x8004E148` |
| registro da `0x304` (Blair) | `0x8004E3E0` |

- **Espaço (2027-01-01):** o código vai até `+0x2598` dos `+0x3800` da janela (`check`). Sobram 3.124 bytes em 10 trechos, para dados. Para código só há 32 bytes contíguos na janela, mas 4,7 KB dela estão com poses que podem mudar de lugar. Há ainda uma área não usada, do começo da seção 9 do PAC até o fim da janela do lado (`0x38E38..0x3E200`, 21.448 bytes): a textura da terceira roupa, sem uso depois que vai para a memória de vídeo. Conferido no jogo, nos dois lados: bytes trocados nela ficam intactos durante a luta, no nocaute e no segundo round, e a terceira roupa não muda. Falta só gravar depois do envio da textura, como em [PATCHES.md](PATCHES.md) (Ryu e C. Jack). O fim do arquivo do overlay (`0x8004AC74..0x8004B000`, 908 bytes de preenchimento de setor zerado e sem referências) passou a receber dados (poses), nunca código: `ES_OVL_TAIL` no plugin.
- **Shungoku-Satsu de nível 3 (2027-01-01, `SECRET_*` na ferramenta):** tudo dentro do handler original (id 7, `0x800466E8`), sem usar o espaço livre.
  - **Barra:** a decisão exige 150 (`0x80044B94`). O clarão debita 50, como em todo super; `pay3` debita mais 100 no mesmo quadro, com as condições do Akuma.
  - **Animação:** `0x330` na partida (6 quadros, eram 11), `0x331` no avanço e `0x332` no fim (15, eram 28), a mesma sequência do nível 3 do Akuma. O avanço conserva o id `0x32C`, que tem a caixa de agarrão; só o índice dele no banco aponta para o registro da `0x331`. A `0x331` continua sem caixas, senão o teleporte agarraria.
  - **Velocidade:** 40 por quadro, constante, durante 27 quadros (1.080 no total), e freia só na parada, 4 por quadro. É o dobro do Akuma e do Evil Ryu (20, por 41 quadros) e 25% mais que a corrida antiga (32, por 26). O usuário recusou 64 por quadro: de perto não dava tempo de reagir.
  - **Por que 27 quadros:** quem acabou de levar um golpe só pode ser agarrado quando se solta dele, e o soco e o chute do próprio comando costumam acertar de perto. Uma versão com 14 quadros errava e perdia as três barras; o pior caso medido agarra no 20º quadro. A caixa de agarrão da `0x32C` vai até o 28º.
  - **Dano:** 120 de 200. O registro 50 passou ao nível `0x1E`, que vale 60 fixos, e `hit2` o aplica duas vezes. Não sofre redução de combo; a opção de dano do jogo continua valendo.
  - **Lugar das rotinas:** `0x800469B0..0x80046A0C`, a poeira e a fala do fim da corrida, que a `0x332` mais curta não alcança.
  - **Medido contra o Ken** (distância na hora do comando, que já anda para a frente):

    | Distância | Antes: agarra no quadro | Agora | Adversário segurando para cima desde o clarão |
    |---:|---:|---:|---|
    | 500 | 70 | 64 | é agarrado |
    | 700 | 71 | cerca de 70 | escapa |
    | 900 | não medido | 75 | escapa |

    O clarão termina perto do quadro 58. Defender, em pé ou abaixado, não evita. Varredura com 2, 3 e 4 quadros por botão, de 120 a 700 de distância: agarrou em 15 de 15 no lado 1. No lado 2, só a versão anterior (64 por quadro, 31 quadros) foi medida: 11 de 11. Não é combo garantido: quem levou o chute e segura para cima pode pular ao se soltar.
- **Midare-Sakura (2027-01-01):** o comando do disco (`0x800430B0`) termina em baixo-frente, e o botão só vale até 10 quadros depois do último passo. Quem terminava em frente em velocidade normal (5 quadros por direção) recebia um chute. O teste original chama `midare_cmd` no lugar da `F_CMD` (`0x80044AB8`): ela lê o comando do disco e uma tabela `236236 + chute` no contador livre `+0x1478`, e vale qualquer um. Um comando completado na pausa do acerto fica pendente (`0xFF`) no contador do disco, e não no novo: o jogo zera `+0x1340..+0x136F` na virada de round, mas não o `+0x1478`. Nível, custo e efeito não mudam.

### Garantias do plugin

- Só age com o modo Versus (`0x801DC9D0 == 1`), o id `0x19` e a variante confirmada naquele lado.
- Antes de escrever, confere o CRC de cada trecho de origem e as palavras originais dos pontos de encaixe. Se algo não bate, não escreve nada e a Sakura fica normal.
- O jogo tem um segundo carregador de lutadores (`0x8018E778`), sem gancho de cores. O único chamador (`0x8016CBA8`) fixa o lado 1 no Ryu (id `0x0C`), então ele não serve ao Versus com a Sakura escolhida pelo jogador.
- As cópias só podem ter como destino a área livre depois do overlay, o fim do arquivo do overlay (`ES_OVL_TAIL`, só dados), os trechos de `es_pac_free` do PAC do lado ou os trechos de `es_pac_patch` (cópias dentro do PAC, `ES_OP_PATCH`).
- Ops de remendo: `ES_OP_CRC` guarda os bytes que serão trocados (devem ser os do disco ou já os nossos), `ES_OP_PATCH` copia dentro de `es_pac_patch` e `ES_OP_W8` grava um byte. Todas as guardas rodam antes da primeira escrita.
- Contadores (`{"cmd":"mod_counters"}` na porta de debug): `evil_sakura.selected`, `colors_applied`, `colors_guard`, `teleport_applied`, `teleport_guard` e `teleport_no_source` (os três últimos cobrem também o Hadouken no ar, aplicado no mesmo passo).

### Nome na luta (2026-12-17, aprovado no teste manual)

Na HUD da luta o nome do lutador é um sprite de 48x8 pixels do atlas de efeitos (seção 9 de `TEX/EFFT.PAC`, VRAM (832,392)); o u/v de cada id sai da tabela `0x801AFAF8` e é copiado para a HUD por quatro `sb` no início da luta (`0x80112374`/`0x80112398` no lado 1, `0x80112C44`/`0x80112C68` no lado 2). Para o lado da Evil Sakura ("E.Saku"; o mesmo mecanismo mostra "Sagat" no lado do Sagat e "E.Ryu" no Evil Ryu, ver `IMPORTAR_LUTADOR_EX2.md`) o plugin troca esse u/v pela célula livre do lado, (48,192) no lado 1 e (144,200) no lado 2 (nenhum id de lutador as lê e nenhum overlay lê a tabela), e no `sb` do u envia a arte nova a essa célula da VRAM (`psx_mod_psyq_load_image`, a partir de um buffer emprestado e devolvido). O envio acontece em toda inicialização da HUD, então não depende do byte `0x801E9603`, que faz o jogo pular o reenvio das seções 0 e 9 do atlas. O nome no painel da seleção é outro mecanismo: [ROSTO_E_NOME_NA_SELECAO.md](ROSTO_E_NOME_NA_SELECAO.md).

- Arte: `tools/fighter_names/nome_*_48x8.png` (índices 4bpp da paleta 1 do atlas, índice 15 transparente); `tools/fighter_names_recipe.py header` gera `extra_mods/extra_characters/fighter_names/fighter_names_recipe.h` (usado por `fighter_names.c`) e `check` confere formato e paleta.
- Contadores: `names.sagat`, `names.esaku`, `names.eryu` e `names.upload_failed`.

### Folha de golpes (2026-12-25)

A Command List da pausa mostra o título e os golpes dela, com teleporte, Hadouken no ar e Shakunetsu. Ver [FOLHA_DE_GOLPES.md](FOLHA_DE_GOLPES.md).

## Trabalho futuro

- **Descartado (2026-12-17):** o Messatsu Gohado e o "Hadouken do Akuma" de meia-lua completa, pedidos antes. Outro especial de Hadouken seria redundante com o que ela já tem; o Shakunetsu entrou como especial (ver a seção própria).
- **Vida do Akuma (2026-12-18):** a vida inicial (`+0x1514`, gravada em `0x80159584` a partir de `0x801DC9D3 + lado`) é a mesma para todos. O que distingue o Akuma é a tabela de redução do dano sofrido em combo, apontada pela palavra `+0x34` da entrada do overlay (`0x80043000`) e lida em `0x8015C548..0x8015C570`: `dano -= dano * tab[+0x150F] >> 5`, com o lutador que sofre o dano. A da Sakura (`0x800443F4`, lado 2 `0x8008DDF4`) é igual à do Ryu (`00 01 02 03 04 05 05 05 …`); a do Akuma (`0x80044A10`, igual à do Evil Ryu) reduz menos (`00 00 00 00 00 01 02 02 …`), então ele sofre mais dano. A Evil Sakura recebe os 32 bytes da do Akuma, em 8 palavras com guarda no valor da Sakura (`S_DEFENSE`/`A_DEFENSE`). O `check` confere a tabela, o ponteiro `+0x34` e os bytes seguintes intactos.
- **Próximo passo do balanceamento, ainda não iniciado:** dano +5% (gancho: dano final no PC `0x8015C5EC`).
- **Versão compilada (feito, 2026-12-18):** o overlay alterado roda nativo; ver "Interpretador" em Limites e [NATIVO_VARIANTES.md](NATIVO_VARIANTES.md).

## Limites

- **Interpretador (resolvido em 2026-12-18):** antes, o overlay da Sakura alterado deixava de casar com a versão compilada e rodava no interpretador (medida de 2026-12-15, Evil Sakura no lado 1: 43 PCs do overlay, 3.576.683 instruções, cerca de 52% das instruções interpretadas da sessão). Agora a build gera e compila a versão alterada como variante AOT, nos dois lados, e uma luta com a Evil Sakura não interpreta nenhum PC de overlay. Detalhes em [NATIVO_VARIANTES.md](NATIVO_VARIANTES.md).
- **Online:** o framework limpa o plano de mods no netplay, então a variante não existe nas partidas online.
- **Nome, retrato e voz:** o nome na luta é "E.Saku" (ver "Nome na luta"); o painel da seleção mostra "E.SAKURA" e um rosto próprio; a voz e o rosto na grade são os da Sakura.

## Ferramenta

```
cd PlusAlphaProject
python tools/evil_sakura_recipe.py check                    # confere a receita contra o disco
python tools/evil_sakura_recipe.py header                   # regenera extra_mods/extra_characters/evil_sakura/evil_sakura_recipe.h
python tools/evil_sakura_recipe.py preview saida.PAC        # PAC da Sakura com as cores novas
python tools/evil_sakura_recipe.py live --port P --side N   # aplica o teleporte num jogo aberto
```

`check` confere, nos dois lados: as palavras relocadas, os alvos de todos os desvios do código novo, as 48 animações antigas intactas, as três novas iguais às do Ryu, a tabela de handlers, o despacho e as regras das cores. `live` aplica a parte do teleporte pela porta de debug, numa luta já carregada com a Sakura; serve para testar uma mudança na receita sem compilar.

Para mudar os tons das roupas vendo o resultado no modelo 3D, use o [Model View](MODEL_VIEW.md): o botão "Usar estas cores no mod" grava `tools/evil_sakura_palette_edits.json`, e depois basta rodar `header` e recompilar. Essas cores substituem as calculadas pela receita e podem ser mais claras que as originais. Também dá para editar as constantes de cor no começo da ferramenta. Para mudar o tom do roxo da magia, basta editar as constantes `FX_STOPS` (e os valores esperados `FX_EXPECTED`, que o `check` confere) e rodar `header`. Com a mistura aditiva do jogo, a magia sempre aparece mais clara na tela do que na paleta.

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

## Validação (2026-12-15, Hadouken no ar)

- **Referência:** o Zanku do Akuma medido quadro a quadro (registro por quadro da porta de debug, `set_snapshot`/`read_frame_ram`) contra a Evil Sakura: mesmos estados, quadros, parada no quadro 7, recuo e queda (aterrissagem no mesmo quadro).
- **Build:** `build-auto-20261215-152207` (incremental, 26,8 s). Contadores sem `*_guard`.
- **Rotas no monitor 1:**
  - lado 1: fraco, médio e forte saem, com ângulos diferentes, e acertam o oponente parado (a magia entra no estado de acerto e o oponente no estado `0x1C`); pulo para a frente, vertical, para trás e logo depois de sair do chão; a magia some ao tocar o chão;
  - lado 2 (Evil Sakura nos dois lados): fraco e médio saem e acertam. O forte pela porta 2 não sai nem no Hadouken do chão: é limite do comando `press` da ferramenta com esse botão;
  - com uma magia dela ativa, o golpe não sai;
  - a voz é a mesma amostra do Hadouken do chão (key-on `0x512A0` no SPU);
  - Hadouken do chão sem mudança: horizontal, 19 px/quadro, duração 44, e a carga continua (duração 12);
  - teleporte, especial secreto (`0x333` → `0x334`), vitória do round (`0x335` → `0x336`) e da luta (`0x333`) continuam, agora com os dados em outro lugar;
  - Sakura normal no lado 2: o mesmo comando no ar faz o golpe normal no ar;
  - PCs interpretados: só overlay (o da Evil Sakura e o código novo), BIOS baixa e as quarentenas que já existiam; nenhum do executável.
- **Teste manual do dono:** "ficou muito, mas muito bom". Pediu um ajuste: o sprite da magia no ar estava na horizontal e devia ficar na diagonal, girado como o do Akuma. Feito com a inclinação do Akuma (`0x48`); medido: 688, 632 e 576 no ar (fraco, médio e forte, nos dois lados) e 0 no chão; nas capturas, a magia fica inclinada na direção em que desce.
- **Testes das ferramentas:** 205 de 207, com as mesmas duas falhas antigas de seeds.
- **Evidências** (fora do repositório): `relatorios/evil_sakura/v3/`.

## Validação (2026-12-17, normais trocados e Shakunetsu)

- **Build:** `build-auto-20261215-152207` (incremental, 36,8 s). Auditoria de codegen `STATUS : CLEAN` (`.tmp/claude/evil_sakura/rotas/build_log.txt`, `audit_log.txt`).
- **`check`:** receita conferida, OK (444 bytes livres em 9 trechos; código até `+0x2518` de `+0x3800`; fim do arquivo do overlay: 908 bytes).
- **Testes das ferramentas:** 503 testes, 2 falhas (as mesmas duas de seeds que já existiam antes). Os 13 testes novos estão em `tools/tests/test_evil_sakura_recipe.py` e passam.
- **Rotas no monitor 1, Evil Sakura (P1) contra Sakura normal (P2)** (`rota_A2`, `rota_BC`, `rota_K`):
  - animações vistas no P1: `0x202` (chute médio), `0x304` (chute forte da Blair), `0x20B` (soco fraco no ar), `0x308` no Hadouken no ar (fraco, médio e forte) e `0x337` no Shakunetsu (fraco, médio e forte, especial `15`);
  - nos três Shakunetsu a magia chega ao registro 64 e ao estágio 6 (o registro começa em 62 e sobe um a cada acerto que não é o último, então chegar a 64 e explodir no estágio 6 exige 3 acertos; no fraco, a amostra também pegou o 63 com 2 acertos restantes); a barra do P1 sobe (106 ao fim da rota do nocaute);
  - continuam: Hadouken do chão, Shouoken, teleporte (623 e 421), Haru-Ichiban (`0x322`) e Shinku;
  - Sakura normal no P2: `0x303` no chute médio em pé e `0x308` no soco no ar;
  - nocaute com o Shakunetsu sem trava (rota `K_shk`; a de comparação, `K_hadou`, é o nocaute com o Hadouken no ar);
  - nenhum PC do executável interpretado, contadores sem `*_guard`, saves intactos.
- **Revisão independente:** sem achados bloqueantes. **Verificador independente:** aprovado.
- **Teste manual do dono (2026-12-17):** todos os golpes "perfeitos". Normais trocados, colisões e links bons; o Shakunetsu e a magia "muito estilosos, do jeito que eu queria". **A Evil Sakura está concluída.**
- **Evidências** (fora do repositório): `relatorios/evil_sakura/v4/`.

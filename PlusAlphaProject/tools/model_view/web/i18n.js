// Idiomas da interface (pt = portugues do Brasil, en = ingles): textos, erros do servidor e nomes das acoes.
// Como acrescentar um texto: uma chave nos DOIS dicionarios (DICT.pt e DICT.en); no HTML, data-i18n="chave"
// (ou data-i18n-title / -aria-label / -placeholder); no JS, t("chave", {variaveis}). Os nomes das acoes gravadas ficam
// em portugues nos JSON (record_moves.py) e sao traduzidos so na exibicao, por tAction (chave estavel + molde do nome).
// Este arquivo nao depende do navegador para os dicionarios e os nomes (o teste o carrega no node).

export const LANGS = ["pt", "en"];
let lang = "pt";
const listeners = [];

export const DICT = {
  pt: {
    // ---- tela principal (index.html)
    "nav.aria": "Lutadores", "costume.aria": "Roupa", "costume.1": "Roupa 1", "costume.2": "Roupa 2", "costume.3": "Roupa 3",
    "bar.compare": "Comparar com a original", "bar.light": "Luz", "mode.aria": "Modo de desenho",
    "mode.solid": "Sólido", "mode.wire": "Arame", "mode.both": "Sólido e arame",
    "bar.center": "Centralizar", "bar.center.title": "Voltar a câmera para a frente",
    "shot": "Salvar imagem", "shot.title": "Salva o quadro atual como PNG",
    "nobg": "Sem fundo", "nobg.title": "Fundo transparente e sem a grade do piso",
    "shotsize.aria": "Tamanho da imagem", "shotsize.title": "Tamanho em relação à janela",
    "hint": "Arraste para girar, use a roda para aproximar e o botão direito para mover. Clique no modelo para achar a cor. Solte um PNG de textura aqui para vê-lo no modelo.",
    "compare.original": "Original", "compare.edited": "Editada",
    "timeline.aria": "Animação", "action.aria": "Ação", "anim.aria": "Animação",
    "prev.title": "Quadro anterior (←)", "prev.aria": "Quadro anterior", "next.title": "Próximo quadro (→)", "next.aria": "Próximo quadro",
    "play.title": "Tocar ou pausar (espaço)", "play.pause": "Pausar", "play.play": "Tocar",
    "scrub.aria": "Quadro", "speed.aria": "Velocidade", "loop": "Repetir",
    "travel": "Deslocar", "travel.title": "Move o corpo pelo cenário: pulos, corridas e golpes que avançam",
    "follow": "Seguir", "follow.title": "A câmera acompanha o lutador quando ele se desloca",
    "aside.aria": "Editor de paletas", "target.aria": "O que editar", "target.costume": "Roupa", "target.fx": "Magias e efeitos",
    "palettes": "Paletas", "undo": "Desfazer", "undo.title": "Desfazer (Ctrl+Z)", "redo": "Refazer", "redo.title": "Refazer (Ctrl+Y)",
    "palettes.note": "Ctrl ou Shift para marcar várias cores. Clique no nome para marcar a paleta toda.",
    "color.aria": "Cor", "revert": "Restaurar", "hue": "Matiz", "sat": "Saturação", "bright": "Brilho",
    "same": "Mudar junto as cores iguais desta roupa", "blink": "Piscar a seleção no modelo",
    "texture": "Textura", "texture.save": "Salvar PNG", "texture.save.title": "Salva a textura como aparece no modelo (paleta de cada polígono)",
    "texture.import": "Importar textura", "texture.import.title": "Só para visualizar: não muda o jogo nem o PAC. Também dá para soltar um PNG sobre o modelo.",
    "texture.clear": "Remover importada", "texture.clear.title": "Volta à textura original desta roupa",
    "presets": "Predefinições", "preset.name": "Nome", "preset.name.aria": "Nome da predefinição", "preset.save": "Salvar",
    "apply.evil": "Usar estas cores no mod", "export": "Exportar PAC", "revert.all": "Restaurar todas as cores",
    // ---- dinamicos da tela principal
    "discs": "Discos...", "discs.title": "Importar de novo ou acrescentar o disco do EX2",
    "gone": "O {name} foi encerrado. Abra o programa de novo.",
    "palette.n": "Paleta {p}", "palette.color": "Paleta {p}, cor {c}", "palette.unused": " (não aparece no modelo)",
    "transparent": "Transparente", "no.texture": "Este lutador não usa textura: as cores vêm do código do jogo.",
    "n.colors": "{n} cores",
    "anim.fighter": "Do lutador", "anim.common": "Comuns a todos", "anim.poses": "{n} poses", "anim.loops": ", repete",
    "anim.jump": ", segue em {id}", "anim.same": "igual a {id}",
    "action.pick": "Escolha uma ação", "action.none": "Ações ainda não gravadas para este lutador",
    "preset.load": "Carregar", "preset.delete": "Excluir", "preset.delete.aria": "Excluir {name}", "preset.confirm": "Confirmar",
    "preset.loaded": "Predefinição \"{name}\" carregada.", "preset.saved": "Predefinição \"{name}\" salva.",
    "shot.limited": "Tamanho limitado a {w}×{h} pelo computador.", "shot.file": "{name} roupa {c} quadro {f}.png", "texture.file": "{name} textura.png",
    "pac.saved": "PAC salvo em {path}", "colors.reset": "Cores originais restauradas. Use Desfazer para voltar.",
    "evil.count": "{n} cores gravadas para o mod. Elas entram no jogo na próxima compilação.",
    "evil.reset": "O mod voltou às cores da receita. Vale na próxima compilação.",
    "evil.fx": " As cores da magia não entram por aqui; salve-as em uma predefinição.",
    "img.unreadable": "Não consegui ler esta imagem. Use um PNG.",
    "img.size": "A imagem tem {w}×{h}, mas a textura desta roupa tem {tw}×{th}. Edite a textura exportada sem mudar o tamanho.",
    "img.costume.only": "A importação vale só para as roupas. Volte para a aba Roupa.",
    "tex.whole": "A imagem não veio do Model View; ela é usada inteira.",
    "tex.imported": "Textura importada (base: {base}): {n} texels diferentes. Só aparece no modelo, nada vai para o jogo.",
    "tex.removed": "Textura importada removida.",
    "tex.base.composite": "composta", "tex.base.composite.edited": "composta editada", "tex.base.pal": "paleta {p}", "tex.base.pal.edited": "paleta {p} editada",
    "tex.info.whole": "Imagem usada inteira. ", "tex.info.colors": "Cores da importação por paleta: {list}. No jogo cada paleta tem 16 cores.",
    "tex.info.over16": " (acima de 16)", "tex.info.none": "A importação não troca nenhuma cor.",
    "webgl": "Este computador não oferece WebGL 2, necessário para o modelo 3D.",
    // ---- partes do corpo, panos e animacoes fixas
    "bone.waist": "cintura", "bone.torso": "tronco", "bone.head": "cabeça", "bone.arm": "braço", "bone.forearm": "antebraço", "bone.hand": "mão",
    "bone.hip": "quadril", "bone.thigh": "coxa", "bone.leg": "perna", "bone.foot": "pé", "bone.hair": "cabelo e acessórios",
    "cloth.skirt": "saia", "cloth.pants": "calça",
    "anim.stance": "postura de luta", "anim.crouch": "agachado",
    // ---- tela de discos (setup.html)
    "set.intro": "Para começar, informe os discos do jogo. Eles são lidos só uma vez, neste computador, para montar a biblioteca de lutadores; nada é instalado nem enviado para fora.",
    "set.intro.again": "Importar de novo, ou acrescentar o disco do EX2 para ter Sagat, Hayate, Blanka e Kairi X2. A biblioteca atual continua valendo até a nova importação terminar.",
    "set.stale": "Esta versão do programa usa um formato novo: importe os discos de novo.",
    "set.alpha": "Disco do Street Fighter EX Plus Alpha (obrigatório)", "set.alpha.aria": "Disco do Street Fighter EX Plus Alpha",
    "set.ex2": "Disco do Street Fighter EX2 Plus (opcional, para Sagat, Hayate, Blanka e Kairi X2)", "set.ex2.aria": "Disco do Street Fighter EX2 Plus",
    "set.path": "Caminho do .cue ou .bin", "set.browse": "Procurar...", "set.waiting": "Aguardando...",
    "set.import": "Importar", "set.back": "Voltar", "set.start": "Start", "set.retry": "Tentar de novo", "set.discs.again": "Voltar aos discos",
    "set.checking": "Conferindo...", "set.recognized": "Disco reconhecido.", "set.no.ex2": "Sem este disco, Sagat, Hayate, Blanka e Kairi X2 não aparecem.",
    "set.preparing": "Preparando...", "set.importing": "Importando {name}... {n}/{total}",
    "set.done": "Pronto: {n} lutadores importados.",
    "set.done.no.ex2": "Sem o disco do EX2, Sagat, Hayate, Blanka e Kairi X2 não aparecem. Use \"Discos...\" na tela principal para acrescentá-lo depois.",
    "set.failed": "A importação falhou em parte dos lutadores.", "set.closed": "O programa foi encerrado. Abra-o de novo.",
    "set.import.error": "Importação",
    // ---- erros do servidor (codigo estavel + variaveis; o texto em portugues vem junto como reserva)
    "err.origin_refused": "Origem recusada.", "err.not_found": "Não encontrado: {what}", "err.bad_request": "Pedido inválido.",
    "err.section_not_editable": "A seção {sec} não é editável.", "err.color_range": "Cor fora do intervalo.",
    "err.unknown_fighter": "Lutador desconhecido.",
    "err.preset_name": "Use até 48 letras, números, espaços, pontos, hífens ou parênteses no nome.",
    "err.evil_palettes": "A receita só cobre as paletas 0 a {max}.", "err.no_mod_in_pack": "Não há mod no pacote: use a predefinição ou o PAC exportado.",
    "err.evil_only": "Só a Evil Sakura usa a receita.",
    "err.disc_path_empty": "Informe o caminho do disco.", "err.disc_not_found": "Arquivo não encontrado.",
    "err.disc_cue_no_bin": "Não consegui achar o arquivo .bin dentro deste .cue.",
    "err.disc_cue_missing": "O .cue aponta para {name}, que não está na mesma pasta.",
    "err.disc_wrong": "Este não é o disco do {title} (USA).",
    "err.disc_wrong_sector": "Este não é o disco do {title} (USA). A imagem precisa ser .bin (ou .cue) com 2352 bytes por setor.",
    "err.disc_wrong_version": "Este não é o disco do {title} (USA). O executável é de outra versão do jogo.",
    "err.disc_unknown": "Disco desconhecido.", "err.import_running": "Já existe uma importação em andamento.",
    "err.browse_windows_only": "O seletor de arquivos só existe no Windows: cole o caminho do disco.",
    "err.browse_failed": "Não consegui abrir o seletor de arquivos: cole o caminho do disco.",
    "err.lang_invalid": "Idioma desconhecido.",
    // ---- nomes das acoes
    "group.Movimentos": "Movimentos", "group.Golpes normais": "Golpes normais", "group.Golpes únicos": "Golpes únicos",
    "group.Especiais": "Especiais", "group.Supers": "Supers", "group.Arremessos": "Arremessos",
    "group.Defesa e dano": "Defesa e dano", "group.Fim de round": "Fim de round",
    "part": "parte",
    "lang.aria": "Idioma",
  },
  en: {
    "nav.aria": "Fighters", "costume.aria": "Costume", "costume.1": "Costume 1", "costume.2": "Costume 2", "costume.3": "Costume 3",
    "bar.compare": "Compare with the original", "bar.light": "Light", "mode.aria": "Draw mode",
    "mode.solid": "Solid", "mode.wire": "Wireframe", "mode.both": "Solid and wireframe",
    "bar.center": "Center", "bar.center.title": "Reset the camera to the front",
    "shot": "Save image", "shot.title": "Saves the current frame as PNG",
    "nobg": "No background", "nobg.title": "Transparent background, without the floor grid",
    "shotsize.aria": "Image size", "shotsize.title": "Size relative to the window",
    "hint": "Drag to rotate, use the wheel to zoom and the right button to pan. Click the model to find a color. Drop a texture PNG here to see it on the model.",
    "compare.original": "Original", "compare.edited": "Edited",
    "timeline.aria": "Animation", "action.aria": "Action", "anim.aria": "Animation",
    "prev.title": "Previous frame (←)", "prev.aria": "Previous frame", "next.title": "Next frame (→)", "next.aria": "Next frame",
    "play.title": "Play or pause (space)", "play.pause": "Pause", "play.play": "Play",
    "scrub.aria": "Frame", "speed.aria": "Speed", "loop": "Loop",
    "travel": "Travel", "travel.title": "Moves the body through the stage: jumps, dashes and moves that advance",
    "follow": "Follow", "follow.title": "The camera follows the fighter when he travels",
    "aside.aria": "Palette editor", "target.aria": "What to edit", "target.costume": "Costume", "target.fx": "Spells and effects",
    "palettes": "Palettes", "undo": "Undo", "undo.title": "Undo (Ctrl+Z)", "redo": "Redo", "redo.title": "Redo (Ctrl+Y)",
    "palettes.note": "Ctrl or Shift to select several colors. Click a name to select the whole palette.",
    "color.aria": "Color", "revert": "Restore", "hue": "Hue", "sat": "Saturation", "bright": "Brightness",
    "same": "Change equal colors of this costume together", "blink": "Blink the selection on the model",
    "texture": "Texture", "texture.save": "Save PNG", "texture.save.title": "Saves the texture as it appears on the model (each polygon's palette)",
    "texture.import": "Import texture", "texture.import.title": "View only: it changes neither the game nor the PAC. You can also drop a PNG on the model.",
    "texture.clear": "Remove imported", "texture.clear.title": "Back to the original texture of this costume",
    "presets": "Presets", "preset.name": "Name", "preset.name.aria": "Preset name", "preset.save": "Save",
    "apply.evil": "Use these colors in the mod", "export": "Export PAC", "revert.all": "Restore all colors",
    "discs": "Discs...", "discs.title": "Import again or add the EX2 disc",
    "gone": "{name} was closed. Open the program again.",
    "palette.n": "Palette {p}", "palette.color": "Palette {p}, color {c}", "palette.unused": " (not shown on the model)",
    "transparent": "Transparent", "no.texture": "This fighter uses no texture: the colors come from the game code.",
    "n.colors": "{n} colors",
    "anim.fighter": "Fighter's own", "anim.common": "Common to all", "anim.poses": "{n} poses", "anim.loops": ", loops",
    "anim.jump": ", continues at {id}", "anim.same": "same as {id}",
    "action.pick": "Choose an action", "action.none": "Actions not recorded yet for this fighter",
    "preset.load": "Load", "preset.delete": "Delete", "preset.delete.aria": "Delete {name}", "preset.confirm": "Confirm",
    "preset.loaded": "Preset \"{name}\" loaded.", "preset.saved": "Preset \"{name}\" saved.",
    "shot.limited": "Size limited to {w}×{h} by this computer.", "shot.file": "{name} costume {c} frame {f}.png", "texture.file": "{name} texture.png",
    "pac.saved": "PAC saved to {path}", "colors.reset": "Original colors restored. Use Undo to go back.",
    "evil.count": "{n} colors written for the mod. They enter the game on the next build.",
    "evil.reset": "The mod went back to the recipe colors. It applies on the next build.",
    "evil.fx": " Spell colors do not go through here; save them in a preset.",
    "img.unreadable": "I could not read this image. Use a PNG.",
    "img.size": "The image is {w}×{h}, but this costume's texture is {tw}×{th}. Edit the exported texture without changing its size.",
    "img.costume.only": "Importing works only for costumes. Go back to the Costume tab.",
    "tex.whole": "The image did not come from Model View; it is used as a whole.",
    "tex.imported": "Texture imported (base: {base}): {n} different texels. It only shows on the model, nothing goes to the game.",
    "tex.removed": "Imported texture removed.",
    "tex.base.composite": "composite", "tex.base.composite.edited": "edited composite", "tex.base.pal": "palette {p}", "tex.base.pal.edited": "edited palette {p}",
    "tex.info.whole": "Image used as a whole. ", "tex.info.colors": "Imported colors per palette: {list}. In the game each palette has 16 colors.",
    "tex.info.over16": " (over 16)", "tex.info.none": "The import does not change any color.",
    "webgl": "This computer does not offer WebGL 2, which the 3D model needs.",
    "bone.waist": "waist", "bone.torso": "torso", "bone.head": "head", "bone.arm": "arm", "bone.forearm": "forearm", "bone.hand": "hand",
    "bone.hip": "hip", "bone.thigh": "thigh", "bone.leg": "leg", "bone.foot": "foot", "bone.hair": "hair and accessories",
    "cloth.skirt": "skirt", "cloth.pants": "pants",
    "anim.stance": "fighting stance", "anim.crouch": "crouching",
    "set.intro": "To begin, provide the game discs. They are read only once, on this computer, to build the fighter library; nothing is installed or sent out.",
    "set.intro.again": "Import again, or add the EX2 disc to get Sagat, Hayate, Blanka and Kairi X2. The current library stays valid until the new import finishes.",
    "set.stale": "This version of the program uses a new format: import the discs again.",
    "set.alpha": "Street Fighter EX Plus Alpha disc (required)", "set.alpha.aria": "Street Fighter EX Plus Alpha disc",
    "set.ex2": "Street Fighter EX2 Plus disc (optional, for Sagat, Hayate, Blanka and Kairi X2)", "set.ex2.aria": "Street Fighter EX2 Plus disc",
    "set.path": "Path of the .cue or .bin", "set.browse": "Browse...", "set.waiting": "Waiting...",
    "set.import": "Import", "set.back": "Back", "set.start": "Start", "set.retry": "Try again", "set.discs.again": "Back to the discs",
    "set.checking": "Checking...", "set.recognized": "Disc recognized.", "set.no.ex2": "Without this disc, Sagat, Hayate, Blanka and Kairi X2 do not appear.",
    "set.preparing": "Preparing...", "set.importing": "Importing {name}... {n}/{total}",
    "set.done": "Done: {n} fighters imported.",
    "set.done.no.ex2": "Without the EX2 disc, Sagat, Hayate, Blanka and Kairi X2 do not appear. Use \"Discs...\" on the main screen to add it later.",
    "set.failed": "The import failed for some fighters.", "set.closed": "The program was closed. Open it again.",
    "set.import.error": "Import",
    "err.origin_refused": "Origin refused.", "err.not_found": "Not found: {what}", "err.bad_request": "Invalid request.",
    "err.section_not_editable": "Section {sec} is not editable.", "err.color_range": "Color out of range.",
    "err.unknown_fighter": "Unknown fighter.",
    "err.preset_name": "Use up to 48 letters, numbers, spaces, dots, hyphens or parentheses in the name.",
    "err.evil_palettes": "The recipe only covers palettes 0 to {max}.", "err.no_mod_in_pack": "There is no mod in the package: use the preset or the exported PAC.",
    "err.evil_only": "Only Evil Sakura uses the recipe.",
    "err.disc_path_empty": "Enter the disc path.", "err.disc_not_found": "File not found.",
    "err.disc_cue_no_bin": "I could not find the .bin file inside this .cue.",
    "err.disc_cue_missing": "The .cue points to {name}, which is not in the same folder.",
    "err.disc_wrong": "This is not the {title} (USA) disc.",
    "err.disc_wrong_sector": "This is not the {title} (USA) disc. The image must be a .bin (or .cue) with 2352 bytes per sector.",
    "err.disc_wrong_version": "This is not the {title} (USA) disc. The executable is from another version of the game.",
    "err.disc_unknown": "Unknown disc.", "err.import_running": "An import is already running.",
    "err.browse_windows_only": "The file picker only exists on Windows: paste the disc path.",
    "err.browse_failed": "I could not open the file picker: paste the disc path.",
    "err.lang_invalid": "Unknown language.",
    "group.Movimentos": "Movement", "group.Golpes normais": "Normal moves", "group.Golpes únicos": "Unique moves",
    "group.Especiais": "Specials", "group.Supers": "Supers", "group.Arremessos": "Throws",
    "group.Defesa e dano": "Guard and damage", "group.Fim de round": "End of round",
    "part": "part",
    "lang.aria": "Language",
  },
};

export const getLang = () => lang;

export function t(key, vars) {
  const text = DICT[lang][key] ?? DICT.pt[key] ?? key;
  return vars ? text.replace(/\{(\w+)\}/g, (m, k) => vars[k] ?? m) : text;
}

// Erro devolvido pelo servidor ({error, code, vars}): traduz pelo codigo; sem codigo conhecido, o texto em portugues.
export function errText(data) {
  const key = "err." + (data && data.code);
  return data && data.code && DICT.pt[key] ? t(key, data.vars) : (data && data.error) || "?";
}

// ------------------------------------------------------------ nomes das acoes
const STRENGTH = { fraco: "light", "médio": "medium", forte: "heavy" };
const LIMB = { Soco: "punch", Chute: "kick" };
const STAND = { "em pé": "Standing", agachado: "Crouching", "no pulo vertical": "Jumping", "no pulo para a frente": "Jumping" };
const ZONE = { longe: "far", perto: "close" };
const BTN = { L: "light", M: "medium", H: "heavy" };

// Chave estavel da acao gravada (record_moves.py) -> nome em ingles. As de golpe normal e arremesso saem do molde da chave.
const KEY_EN = {
  parado: "Idle", andar_frente: "Walk forward", andar_tras: "Walk backward", agachar: "Crouch and stand",
  pulo8: "Vertical jump", pulo9: "Forward jump", pulo7: "Backward jump", dash_frente: "Forward dash (6 6)", dash_tras: "Back step (4 4)",
  defesa_pe_p2: "Standing guard", defesa_agachado_p2: "Crouching guard", dano_agachado_p2: "Crouching damage",
  derrubado: "Knocked down and get up", derrubado_p2: "Knocked down and get up",
  fim_round0: "Round win", fim_round1: "Knockout", fim_luta0: "Match win", fim_luta1: "Knockout (last round)",
};
// Nomes em portugues que nao vem de chave fixa (as demais acoes tem nome oficial em ingles e ficam como estao)
const NAME_EN = Object.fromEntries(Object.entries({
  "Parado": "Idle", "Andar para a frente": "Walk forward", "Andar para trás": "Walk backward", "Agachar e levantar": "Crouch and stand",
  "Pulo vertical": "Vertical jump", "Pulo para a frente": "Forward jump", "Pulo para trás": "Backward jump",
  "Corrida para a frente (6 6)": "Forward dash (6 6)", "Recuo (4 4)": "Back step (4 4)",
  "Defesa em pé": "Standing guard", "Defesa agachado": "Crouching guard", "Dano agachado": "Crouching damage",
  "Derrubado e levantar": "Knocked down and get up", "Vitória do round": "Round win", "Vitória da luta": "Match win",
  "Nocaute": "Knockout", "Nocaute (último round)": "Knockout (last round)",
}));
const KEY_NORMAL = /^(longe|perto|agachado|ar8|ar9)_([LMH])([PK])$/;
const KEY_THROW = /^arremesso([64])_([MH][PK])$/;

function cmdEn(cmd) {                              // "2626 + soco (fraco)", "segure 4, 646 + chute (forte)", "LP LP 6 LK HP"
  return cmd.replace(/\((fraco|médio|forte)\)/g, (m, s) => `(${STRENGTH[s]})`)
    .replace(/\bsegure\b/g, "hold").replace(/\be solte\b/g, "and release").replace(/\bno ar\b/g, "in the air")
    .replace(/\bsocos\b/g, "punches").replace(/\bchutes\b/g, "kicks").replace(/\bsoco\b/g, "punch").replace(/\bchute\b/g, "kick");
}

function nameEn(nome) {                            // molde do nome em portugues -> ingles (sem casar: o original)
  let m;
  if (NAME_EN[nome]) return NAME_EN[nome];
  if ((m = nome.match(/^(.*) · parte (\d+)$/))) return `${nameEn(m[1])} · part ${m[2]}`;
  if ((m = nome.match(/^Recebendo: (.*)$/))) return `Hit by: ${nameEn(m[1])}`;
  if ((m = nome.match(/^(Soco|Chute) (fraco|médio|forte) (em pé|agachado|no pulo vertical|no pulo para a frente)(?: \((longe|perto)\))?$/))) {
    const where = m[3] === "no pulo vertical" ? " (vertical)" : m[3] === "no pulo para a frente" ? " (forward)" : m[4] ? ` (${ZONE[m[4]]})` : "";
    return `${STAND[m[3]]} ${STRENGTH[m[2]]} ${LIMB[m[1]]}${where}`;
  }
  if ((m = nome.match(/^Arremesso para (a frente|trás) \((\w+)\)$/))) return `${m[1] === "trás" ? "Back" : "Forward"} throw (${m[2]})`;
  if ((m = nome.match(/^Golpe (.*)$/))) return `Move ${cmdEn(m[1])}`;
  if ((m = nome.match(/^(.*) \((fraco|médio|forte)\)$/))) return `${nameEn(m[1])} (${STRENGTH[m[2]]})`;
  if ((m = nome.match(/^(.*) \((socos|chutes)\)$/))) return `${nameEn(m[1])} (${m[2] === "socos" ? "punches" : "kicks"})`;
  if ((m = nome.match(/^(.*) \((com continuação|pegando um golpe|acertando)\)$/)))
    return `${nameEn(m[1])} (${{ "com continuação": "with follow-ups", "pegando um golpe": "catching an attack", "acertando": "connecting" }[m[2]]})`;
  return nome;
}

function keyEn(chave) {                            // nome pela chave estavel; vazio se a chave nao tem molde
  let m, base = chave, hit = false;
  if (chave.endsWith("_p2")) { base = chave.slice(0, -3); hit = true; }
  let name = KEY_EN[chave] || KEY_EN[base];
  if (!name && (m = base.match(KEY_NORMAL))) {
    const [, where, b, limb] = m, side = where === "longe" ? " (far)" : where === "perto" ? " (close)" : "";
    const stand = where === "agachado" ? "Crouching" : where === "ar8" || where === "ar9" ? "Jumping" : "Standing";
    name = `${stand} ${BTN[b]} ${limb === "P" ? "punch" : "kick"}${side}${where === "ar8" ? " (vertical)" : where === "ar9" ? " (forward)" : ""}`;
  }
  if (!name && (m = base.match(KEY_THROW))) name = `${m[1] === "6" ? "Forward" : "Back"} throw (${m[2]})`;
  if (!name) return "";
  return hit && !KEY_EN[chave] ? `Hit by: ${name}` : name;
}

// Nome exibido de uma acao gravada ({chave, grupo, nome}); em pt, o original. Sem molde que case, o original.
export function tAction(clip) {
  if (lang === "pt") return clip.nome;
  return (clip.chave && keyEn(clip.chave)) || nameEn(clip.nome);
}
export const tGroup = g => DICT[lang]["group." + g] ?? g;
// Nome de uma acao com o sufixo de parte, conforme animNames (app.js)
export const tPartName = (clip, k) => tAction(clip) + (k ? ` · ${t("part")} ${k + 1}` : "");

// ------------------------------------------------------------ idioma ativo (so no navegador)
export function onLang(fn) { listeners.push(fn); }

export function apply(root) {
  if (typeof document === "undefined") return;
  root ||= document;
  document.documentElement.lang = lang === "pt" ? "pt-BR" : "en";
  for (const el of root.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
  for (const attr of ["title", "aria-label", "placeholder"])
    for (const el of root.querySelectorAll(`[data-i18n-${attr}]`)) el.setAttribute(attr, t(el.getAttribute(`data-i18n-${attr}`)));
  for (const b of document.querySelectorAll(".langsw button")) b.setAttribute("aria-pressed", b.dataset.lang === lang);
}

function use(l) {
  lang = LANGS.includes(l) ? l : "pt";
  apply();
}

export function setLangForTest(l) { lang = l; }

// Idioma salvo no servidor; sem ele, o do navegador (pt* -> pt, o resto en)
export async function initLang() {
  let saved = null;
  try { saved = (await (await fetch("/api/lang")).json()).lang; } catch { /* sem servidor: usa o do navegador */ }
  use(LANGS.includes(saved) ? saved : String(navigator.language || "").toLowerCase().startsWith("pt") ? "pt" : "en");
}

export async function saveLang() {
  try {
    await fetch("/api/lang", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ lang }) });
  } catch { /* o programa foi encerrado */ }
}

export async function chooseLang(l) {
  use(l);
  for (const fn of listeners) fn(l);
  await saveLang();
}

// Seletor PT-BR | EN dentro de `el`
export function mountLangSwitch(el) {
  el.classList.add("seg", "langsw");
  el.setAttribute("role", "group");
  el.setAttribute("data-i18n-aria-label", "lang.aria");
  el.replaceChildren(...[["pt", "PT-BR"], ["en", "EN"]].map(([l, label]) => {
    const b = document.createElement("button");
    b.textContent = label; b.dataset.lang = l; b.type = "button";
    b.onclick = () => chooseLang(l);
    return b;
  }));
  apply(el.parentElement || document);
}

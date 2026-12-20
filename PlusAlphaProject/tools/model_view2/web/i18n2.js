// Textos do Model View 2 (EX2 Plus): tudo o que e comum vem do i18n.js (o servidor entrega o
// arquivo em /i18n.js); aqui ficam so as chaves novas e as que mudam. Toda chave nova entra nos DOIS idiomas.
import { DICT } from "./i18n.js";
export * from "./i18n.js";

export const EXTRA = {
  pt: {
    "props": "Peças de golpe", "props.title": "Espada, máscara e efeitos que o jogo só mostra em golpes; aqui ficam numa posição aproximada",
    "bone.joints": "articulações",
    "discs": "Disco...", "discs.title": "Importar o disco de novo",
    "texture.import.title": "Só para visualizar: não muda o jogo. Também dá para soltar um PNG sobre o modelo.",
    "set.intro": "Para começar, informe o disco do jogo. Ele é lido só uma vez, neste computador, para montar a biblioteca de lutadores; nada é instalado nem enviado para fora.",
    "set.intro.again": "Importar de novo. A biblioteca atual continua valendo até a nova importação terminar.",
    "set.stale": "Esta versão do programa usa um formato novo: importe o disco de novo.",
    "set.ex2": "Disco do Street Fighter EX2 Plus", "set.discs.again": "Voltar ao disco",
  },
  en: {
    "props": "Move props", "props.title": "Sword, mask and effects that the game only shows during moves; here their position is approximate",
    "bone.joints": "joints",
    "discs": "Disc...", "discs.title": "Import the disc again",
    "texture.import.title": "View only: it does not change the game. You can also drop a PNG on the model.",
    "set.intro": "To begin, provide the game disc. It is read only once, on this computer, to build the fighter library; nothing is installed or sent out.",
    "set.intro.again": "Import again. The current library stays valid until the new import finishes.",
    "set.stale": "This version of the program uses a new format: import the disc again.",
    "set.ex2": "Street Fighter EX2 Plus disc", "set.discs.again": "Back to the disc",
  },
};
for (const l in EXTRA) Object.assign(DICT[l], EXTRA[l]);

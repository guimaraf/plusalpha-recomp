// Ajudante do teste de idiomas (test_model_view.py): carrega web/i18n.js e traduz nomes de acoes e confere as chaves.
// Uso: node i18n_names.mjs <web/i18n.js> <clips.json|-> ; le {"clips":[{chave,grupo,nome}...]} em stdin e escreve JSON.
import { pathToFileURL } from "node:url";
import { readFileSync } from "node:fs";

const I = await import(pathToFileURL(process.argv[2]).href);
const clips = JSON.parse(readFileSync(0, "utf8"));
I.setLangForTest("en");
const names = clips.map(c => ({ chave: c.chave, grupo: c.grupo, pt: c.nome, en: I.tAction(c), en_group: I.tGroup(c.grupo) }));
const withPart = clips.slice(0, 3).map(c => I.tPartName(c, 2));
I.setLangForTest("pt");
const same = clips.every(c => I.tAction(c) === c.nome);
console.log(JSON.stringify({ names, withPart, ptIdentity: same,
  keys: { pt: Object.keys(I.DICT.pt), en: Object.keys(I.DICT.en) } }));

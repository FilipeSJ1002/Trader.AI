// Define ou troca a senha do painel:  node senha.mjs
// A senha não aparece na tela, não é gravada em lugar nenhum e não sai deste
// computador: só o resumo dela (scrypt) vai para a Vercel.
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { emitKeypressEvents } from "node:readline";
import { criarHash } from "./lib/sessao.ts";

const MINIMO = 12;
const LOCAL = "../trader-v10/estado/painel.json";          // o endereço fica fora do repositório
process.chdir(import.meta.dirname);

function perguntar(texto) {
  return new Promise((ok) => {
    let v = "";
    const { stdin, stdout } = process;
    stdout.write(texto);
    emitKeypressEvents(stdin);
    stdin.setRawMode(true);
    stdin.resume();
    const tecla = (s, k) => {
      if (k.ctrl && k.name === "c") { stdin.setRawMode(false); stdout.write("\ncancelado\n"); process.exit(1); }
      if (k.name === "return" || k.name === "enter") {
        stdin.off("keypress", tecla); stdin.setRawMode(false); stdin.pause(); stdout.write("\n"); return ok(v);
      }
      if (k.name === "backspace") { if (v) { v = [...v].slice(0, -1).join(""); stdout.write("\b \b"); } return; }
      if (s && !k.ctrl && !k.meta && s >= " ") { v += s; stdout.write("*".repeat([...s].length)); }
    };
    stdin.on("keypress", tecla);
  });
}

const vercel = (args, input) =>
  spawnSync(`vercel ${args}`, { shell: true, input, encoding: "utf8", stdio: ["pipe", "pipe", "pipe"] });
function parar(texto, r) {
  console.error(texto);
  if (r?.stderr) console.error(r.stderr.trim().split("\n").slice(-5).join("\n"));
  process.exit(1);
}

if (!process.stdin.isTTY) parar("Rode este comando direto no terminal.");
if (!existsSync(".vercel/project.json")) parar("Esta pasta não está ligada ao projeto. Rode antes: vercel link");
if (!existsSync(LOCAL)) parar(`Falta o arquivo com o endereço do site: ${LOCAL}`);
const { url } = JSON.parse(readFileSync(LOCAL, "utf8"));

const a = await perguntar(`Nova senha (pelo menos ${MINIMO} caracteres): `);
if ([...a].length < MINIMO) parar(`Muito curta: use pelo menos ${MINIMO} caracteres. Nada foi mudado.`);
if (a !== await perguntar("Repita a senha: ")) parar("As duas não são iguais. Nada foi mudado.");

const env = vercel("env add SENHA_HASH production --force --sensitive", await criarHash(a));
if (env.status !== 0) parar("A Vercel recusou a senha nova. Nada foi mudado.", env);
console.log("Senha guardada. Publicando o site com ela (cerca de 1 minuto)...");
// Refaz a versão que já está no ar, agora com a senha nova. Código novo entra pelo GitHub.
const refazer = `redeploy ${new URL(url).hostname}`;
const site = vercel(refazer);
if (site.status !== 0) parar(`A senha foi guardada, mas a publicação falhou. Rode de novo: vercel ${refazer}`, site);
console.log(`Pronto. Entre em ${url}`);

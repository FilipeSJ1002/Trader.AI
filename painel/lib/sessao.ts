// Senha e sessão. Sem senha definida no ambiente, ninguém entra.
import { createHash, createHmac, randomBytes, scrypt, timingSafeEqual } from "node:crypto";

export const COOKIE = "painel_sessao";
export const DURACAO_S = 60 * 60 * 24 * 30;
const CUSTO = { N: 2 ** 15, r: 8, p: 1, maxmem: 64 * 1024 * 1024 };

const derivar = (senha: string, sal: Buffer) =>
  new Promise<Buffer>((ok, falha) =>
    scrypt(senha.normalize("NFKC"), sal, 32, CUSTO, (e, k) => (e ? falha(e) : ok(k))));

function iguais(a: Buffer, b: Buffer): boolean {
  return a.length === b.length && timingSafeEqual(a, b);
}

export async function criarHash(senha: string): Promise<string> {
  const sal = randomBytes(16);
  return `${sal.toString("hex")}:${(await derivar(senha, sal)).toString("hex")}`;
}

/** A chave que assina a sessão inclui o hash da senha: trocar a senha derruba todo mundo. */
function chaveDaSessao(): Buffer | null {
  const { SENHA_HASH, SESSAO_SEGREDO } = process.env;
  if (!/^[0-9a-f]{32}:[0-9a-f]{64}$/.test(SENHA_HASH ?? "") || (SESSAO_SEGREDO ?? "").length < 32) return null;
  return createHmac("sha256", SESSAO_SEGREDO!).update(SENHA_HASH!).digest();
}

export const configurado = () => chaveDaSessao() !== null;

export async function senhaCorreta(senha: string): Promise<boolean> {
  if (!configurado() || senha.length > 200) return false;
  const [sal, esperado] = process.env.SENHA_HASH!.split(":").map((x) => Buffer.from(x, "hex"));
  return iguais(await derivar(senha, sal), esperado);
}

const assinar = (texto: string, chave: Buffer) => createHmac("sha256", chave).update(texto).digest();

export function criarSessao(agora = Date.now()): string {
  const chave = chaveDaSessao();
  if (!chave) throw new Error("senha não definida");
  const validade = String(Math.floor(agora / 1000) + DURACAO_S);
  return `${validade}.${assinar(validade, chave).toString("hex")}`;
}

export function sessaoValida(valor: string | undefined, agora = Date.now()): boolean {
  const chave = chaveDaSessao();
  const m = /^(\d{10})\.([0-9a-f]{64})$/.exec(valor ?? "");
  if (!chave || !m) return false;
  return iguais(Buffer.from(m[2], "hex"), assinar(m[1], chave)) && Number(m[1]) * 1000 > agora;
}

/** O computador prova quem é com uma chave longa; aqui só fica o resumo dela. */
export function envioAutorizado(cabecalho: string | null): boolean {
  const esperado = process.env.ENVIO_HASH ?? "";
  const m = /^Bearer (.{32,200})$/.exec(cabecalho ?? "");
  if (!/^[0-9a-f]{64}$/.test(esperado) || !m) return false;
  return iguais(createHash("sha256").update(m[1]).digest(), Buffer.from(esperado, "hex"));
}

// Único caminho até os dados. A sessão é conferida aqui dentro, não só na entrada do site:
// nenhuma página consegue ler sem passar por ela.
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";
import { COOKIE, sessaoValida } from "./sessao";
import type { Historico, Vivo } from "./tipos";

export const TIPOS = ["vivo", "historico"] as const;
export type Tipo = (typeof TIPOS)[number];

export async function exigirSessao(): Promise<void> {
  if (!sessaoValida((await cookies()).get(COOKIE)?.value)) redirect("/entrar");
}

async function ler(tipo: Tipo): Promise<unknown> {
  const pasta = process.env.DADOS_LOCAL;            // só para desenvolver no computador
  if (pasta) {
    const { readFile } = await import("node:fs/promises");
    return readFile(`${pasta}/${tipo}.json`, "utf8").then(JSON.parse, () => null);
  }
  const { get } = await import("@vercel/blob");
  const r = await get(`${tipo}.json`, { access: "private" });
  return r?.stream ? new Response(r.stream).json() : null;
}

export async function gravar(tipo: Tipo, texto: string): Promise<void> {
  const pasta = process.env.DADOS_LOCAL;
  if (pasta) {
    const { mkdir, writeFile } = await import("node:fs/promises");
    await mkdir(pasta, { recursive: true });
    return writeFile(`${pasta}/${tipo}.json`, texto);
  }
  const { put } = await import("@vercel/blob");
  await put(`${tipo}.json`, texto, {
    access: "private", allowOverwrite: true, contentType: "application/json", cacheControlMaxAge: 60,
  });
}

/** Um envio torto não pode apagar o último resumo bom. */
export function valido(tipo: Tipo, d: unknown): boolean {
  if (typeof d !== "object" || d === null) return false;
  const x = d as Record<string, unknown>;
  const listas = tipo === "vivo" ? ["patrimonio", "execucoes"] : ["versoes", "planos", "regras", "roteiro"];
  const objetos = tipo === "vivo" ? ["freio", "alvo", "motores", "comparacao", "registro"]
    : ["curvas", "modelos", "testnet_v9"];
  return typeof x.gerado_em === "string" && listas.every((k) => Array.isArray(x[k]))
    && objetos.every((k) => typeof x[k] === "object" && x[k] !== null);
}

export const lerVivo = cache(async () => { await exigirSessao(); return (await ler("vivo")) as Vivo | null; });
export const lerHistorico = cache(async () => {
  await exigirSessao();
  return (await ler("historico")) as Historico | null;
});

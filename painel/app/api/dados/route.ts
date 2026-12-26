// O computador entrega aqui o resumo pronto. Não existe leitura por esta rota.
import type { NextRequest } from "next/server";
import { gravar, TIPOS, type Tipo, valido } from "@/lib/dados";
import { envioAutorizado } from "@/lib/sessao";

const MAXIMO = 2 * 1024 * 1024;
const resposta = (status: number, texto: string) => Response.json({ resultado: texto }, { status });

export async function POST(req: NextRequest) {
  if (!envioAutorizado(req.headers.get("authorization"))) return resposta(401, "não autorizado");
  const tipo = req.nextUrl.searchParams.get("tipo") as Tipo;
  if (!TIPOS.includes(tipo)) return resposta(400, "tipo desconhecido");
  if (Number(req.headers.get("content-length") ?? 0) > MAXIMO) return resposta(413, "grande demais");
  const texto = await req.text();
  if (texto.length > MAXIMO) return resposta(413, "grande demais");
  let dados: unknown;
  try { dados = JSON.parse(texto); } catch { return resposta(400, "JSON inválido"); }
  if (!valido(tipo, dados)) return resposta(400, "faltam campos");
  await gravar(tipo, JSON.stringify(dados));
  return resposta(200, "gravado");
}

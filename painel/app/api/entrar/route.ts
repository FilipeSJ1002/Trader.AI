import { NextResponse, type NextRequest } from "next/server";
import { anotarErro, bloqueado, limparErros } from "@/lib/limite";
import { COOKIE, criarSessao, DURACAO_S, senhaCorreta } from "@/lib/sessao";

const voltar = (erro: string) =>
  new NextResponse(null, { status: 303, headers: { Location: `/entrar?erro=${erro}` } });

export async function POST(req: NextRequest) {
  const origem = req.headers.get("origin");       // vem como "null" quando o navegador esconde a página
  if (origem && URL.parse(origem)?.host !== req.headers.get("host")) return new NextResponse(null, { status: 403 });
  const ip = req.headers.get("x-forwarded-for")?.split(",")[0].trim() || "local";
  if (bloqueado(ip)) return voltar("espera");
  if (Number(req.headers.get("content-length") ?? 0) > 4096) return voltar("senha");
  const senha = (await req.formData().catch(() => null))?.get("senha");
  if (typeof senha !== "string" || !(await senhaCorreta(senha))) {
    anotarErro(ip);
    return voltar("senha");
  }
  limparErros(ip);
  const r = new NextResponse(null, { status: 303, headers: { Location: "/" } });
  r.cookies.set(COOKIE, criarSessao(), {
    httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge: DURACAO_S,
  });
  return r;
}

import type { Metadata } from "next";
import { Logo } from "@/componentes/Logo";
import { configurado } from "@/lib/sessao";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Entrar · Trader.AI" };
const ERROS: Record<string, string> = {
  senha: "Senha incorreta.", espera: "Muitas tentativas. Tente de novo em 15 minutos.",
};

export default async function Entrar({ searchParams }: { searchParams: Promise<{ erro?: string }> }) {
  const erro = ERROS[(await searchParams).erro ?? ""];
  return (
    <div className="entrada">
      {configurado() ? (
        <form method="post" action="/api/entrar">
          <h1 className="marca"><Logo altura={168} />Trader.AI</h1>
          <label htmlFor="senha">Senha</label>
          <input id="senha" name="senha" type="password" autoComplete="current-password" required autoFocus maxLength={200} />
          {erro && <p role="alert">{erro}</p>}
          <button type="submit">Entrar</button>
        </form>
      ) : (
        <div className="trancado"><h1 className="marca"><Logo altura={168} />Trader.AI</h1><p className="vazio">O painel está trancado: a senha ainda não foi definida.</p></div>)}
    </div>
  );
}

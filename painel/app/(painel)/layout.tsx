import type { ReactNode } from "react";
import { Logo } from "@/componentes/Logo";
import { Navegacao } from "@/componentes/Navegacao";
import { exigirSessao } from "@/lib/dados";

export const dynamic = "force-dynamic";

export default async function Painel({ children }: { children: ReactNode }) {
  await exigirSessao();
  return (
    <>
      <header className="topo"><div>
        <span className="marca"><Logo tamanho={26} />Trader.AI</span>
        <Navegacao />
        <form method="post" action="/api/sair"><button type="submit">Sair</button></form>
      </div></header>
      <main>{children}</main>
    </>
  );
}

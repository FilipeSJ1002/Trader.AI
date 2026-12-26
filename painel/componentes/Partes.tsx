import type { ReactNode } from "react";

export function Quadro({ rotulo, numero, children, medidor }: { rotulo: string; numero: string; children?: ReactNode; medidor?: { parte: number; cor?: string } }) {
  return (
    <dl className="cartao quadro">
      <dt>{rotulo}</dt><dd className="numero">{numero}</dd>
      {medidor && <dd className="medidor" aria-hidden><i style={{ width: `${Math.min(1, Math.max(0, medidor.parte)) * 100}%`, background: medidor.cor }} /></dd>}
      <dd>{children}</dd>
    </dl>
  );
}

export const Abertura = ({ titulo, children }: { titulo: string; children?: ReactNode }) => (
  <header className="abertura"><h1>{titulo}</h1>{children && <p>{children}</p>}</header>
);

export const SemDados = () => <p className="aviso">O computador ainda não enviou esta parte dos dados.</p>;

export const Vazio = ({ titulo, children }: { titulo: string; children: ReactNode }) => (
  <section className="cartao"><h3>{titulo}</h3><p className="vazio">{children}</p></section>
);

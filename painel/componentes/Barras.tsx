"use client";
// Barras e medidas com margem de erro na mesma régua horizontal. O valor fica sempre escrito ao lado.
import { useState } from "react";
import { type Formato, FORMATOS } from "@/lib/formato";

export type Linha = { nome: string; valor: number; cor?: string; erro?: number; marca?: number; nota?: string };
type Props = {
  titulo: string; descricao?: string; linhas: Linha[]; formato: Formato; ponto?: boolean;
  min?: number; max?: number; marcaNome?: string; valorNome?: string;
  referencias?: { valor: number; nome: string }[];
};

export function Barras({ titulo, descricao, linhas, formato, ponto, min, max, marcaNome, valorNome = "Valor", referencias = [] }: Props) {
  const [ativa, setAtiva] = useState<number | null>(null);
  const f = FORMATOS[formato];
  const pontas = linhas.flatMap((l) => [l.valor - (l.erro ?? 0), l.valor + (l.erro ?? 0), l.marca ?? l.valor])
    .concat(referencias.map((r) => r.valor), ponto ? [] : [0]);
  const a = min ?? Math.min(...pontas), b = max ?? Math.max(...pontas);
  const folga = min === undefined ? (b - a) * 0.03 : 0;
  const x = (v: number) => ((v - a + (a < 0 || ponto ? folga : 0)) / (b - a + folga * (a < 0 || ponto ? 2 : 1) || 1)) * 100;

  return (
    <figure className="cartao">
      <figcaption><h3>{titulo}</h3>{descricao && <p>{descricao}</p>}</figcaption>
      {marcaNome && (
        <ul className="legenda"><li><i className={ponto ? "bola" : "quadrado"} style={{ background: linhas[0]?.cor ?? "var(--s1)" }} />{valorNome}</li><li><i className="tique" />{marcaNome}</li></ul>)}
      <div className="barras" role="list">
        {referencias.length > 0 && (
          <div className="linha-barra regua" aria-hidden><span /><div className="trilho">
            {referencias.map((r) => <em key={r.nome} style={{ left: `${x(r.valor)}%` }}>{r.nome}</em>)}
          </div><span /></div>)}
        {linhas.map((l, k) => {
          const v0 = x(0), v1 = x(l.valor), neg = l.valor < 0;
          return (
            <div key={l.nome} className="linha-barra" role="listitem" tabIndex={0} data-ativa={ativa === k || undefined}
              onPointerEnter={() => setAtiva(k)} onPointerLeave={() => setAtiva(null)} onFocus={() => setAtiva(k)} onBlur={() => setAtiva(null)}>
              <span className="nome-barra">{l.nome}</span>
              <div className="trilho">
                {!ponto && <s style={{ left: `${v0}%` }} />}
                {referencias.map((r) => <s key={r.nome} className="ref" style={{ left: `${x(r.valor)}%` }} />)}
                {ponto ? (
                  <>
                    {l.erro !== undefined && <u style={{ left: `${x(l.valor - l.erro)}%`, width: `${x(l.valor + l.erro) - x(l.valor - l.erro)}%`, background: l.cor }} />}
                    <b style={{ left: `${v1}%`, background: l.cor }} />
                  </>
                ) : (
                  <i className={neg ? "neg" : ""} style={{ left: `${Math.min(v0, v1)}%`, width: `${Math.abs(v1 - v0)}%`, background: l.cor }} />)}
                {l.marca !== undefined && <q style={{ left: `${x(l.marca)}%` }} />}
                {ativa === k && (l.nota || l.erro !== undefined || l.marca !== undefined) && (
                  <div className="dica" style={{ left: `${Math.min(60, Math.max(0, v1 - 20))}%`, top: 22 }}>
                    <div><strong>{f(l.valor)}</strong>{l.erro !== undefined && ` ± ${f(l.erro)}`} {marcaNome ? valorNome : l.nome}</div>
                    {l.marca !== undefined && <div><strong>{f(l.marca)}</strong> {marcaNome}</div>}
                    {l.nota && <div>{l.nota}</div>}
                  </div>)}
              </div>
              <span className="valor-barra">{f(l.valor)}</span>
            </div>);
        })}
      </div>
      {linhas.some((l) => l.erro !== undefined || l.marca !== undefined || l.nota) && (
        <details><summary>Ver em tabela</summary><div className="rolagem"><table>
          <thead><tr><th /><th>{valorNome}</th>{linhas.some((l) => l.erro !== undefined) && <th>Margem</th>}{marcaNome && <th>{marcaNome}</th>}{linhas.some((l) => l.nota) && <th className="texto">Observação</th>}</tr></thead>
          <tbody>{linhas.map((l) => (
            <tr key={l.nome}><td>{l.nome}</td><td>{f(l.valor)}</td>{linhas.some((z) => z.erro !== undefined) && <td>{l.erro === undefined ? "–" : `± ${f(l.erro)}`}</td>}
              {marcaNome && <td>{l.marca === undefined ? "–" : f(l.marca)}</td>}{linhas.some((z) => z.nota) && <td className="texto">{l.nota}</td>}</tr>))}</tbody>
        </table></div></details>)}
    </figure>
  );
}

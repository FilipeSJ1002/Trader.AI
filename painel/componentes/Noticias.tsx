"use client";
import { useState } from "react";
import { dataHora } from "@/lib/formato";
import type { Efeito, Noticia } from "@/lib/tipos";

const EFEITO: Record<Efeito, [marca: string, nome: string]> = {
  positivo: ["▲", "Positiva"], negativo: ["▼", "Negativa"], neutro: ["●", "Neutra"],
};
const RELEVANCIA = { alta: "Relevância alta", media: "Relevância média", baixa: "Relevância baixa" };
const ATIVO: Record<string, string> = { MERCADO: "Mercado todo", OUTRA: "Outra moeda" };
const PASSO = 20;

export const Item = ({ n }: { n: Noticia }) => (
  <li className="noticia" data-efeito={n.efeito ?? "fila"}>
    <p className="selo"><b><i aria-hidden>{n.efeito ? EFEITO[n.efeito][0] : "…"}</i> {n.efeito ? EFEITO[n.efeito][1] : "Na fila"}</b>
      {n.relevancia && <small>{RELEVANCIA[n.relevancia]}</small>}</p>
    <div>
      <h3><a href={n.link} target="_blank" rel="noreferrer" title={n.original !== n.titulo ? n.original : undefined}>{n.titulo}</a></h3>
      {n.observacao && <p>{n.observacao}</p>}
      <p className="meta">{[n.fonte, dataHora(n.publicada), n.ativos.map((a) => ATIVO[a] ?? a).join(", ")].filter(Boolean).join(" · ")}
        {n.tambem.length > 0 && <> · também em {n.tambem.map((t, i) => <span key={t.link}>{i > 0 && ", "}<a href={t.link} target="_blank" rel="noreferrer">{t.fonte}</a></span>)}</>}</p>
    </div>
  </li>
);

export function ListaNoticias({ itens }: { itens: Noticia[] }) {
  const [efeito, setEfeito] = useState<Efeito | null>(null);
  const [tudo, setTudo] = useState(false);
  const [quantas, setQuantas] = useState(PASSO);
  const base = itens.filter((n) => tudo || n.relevancia !== "baixa");
  const v = base.filter((n) => !efeito || n.efeito === efeito);
  const conta = (e: Efeito) => base.filter((n) => n.efeito === e).length;
  const mudar = (f: () => void) => { f(); setQuantas(PASSO); };
  return (
    <section className="cartao">
      <div className="filtros" role="group" aria-label="Filtrar notícias">
        <button type="button" aria-pressed={!efeito} onClick={() => mudar(() => setEfeito(null))}>Todas ({base.length})</button>
        {(Object.keys(EFEITO) as Efeito[]).map((e) => (
          <button key={e} type="button" aria-pressed={efeito === e} onClick={() => mudar(() => setEfeito(e))}>{EFEITO[e][1]}s ({conta(e)})</button>))}
        <label><input type="checkbox" checked={tudo} onChange={(e) => mudar(() => setTudo(e.target.checked))} /> Incluir as de relevância baixa</label>
      </div>
      {v.length ? <ul className="noticias">{v.slice(0, quantas).map((n) => <Item key={n.id} n={n} />)}</ul> : <p className="vazio">Nenhuma notícia com esse filtro nos últimos 7 dias.</p>}
      {v.length > quantas && <button type="button" className="mais" onClick={() => setQuantas(quantas + PASSO)}>Mostrar mais {Math.min(PASSO, v.length - quantas)}</button>}
    </section>
  );
}

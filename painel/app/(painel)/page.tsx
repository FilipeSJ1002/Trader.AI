import { Barras } from "@/componentes/Barras";
import { Linhas } from "@/componentes/Linhas";
import { Item } from "@/componentes/Noticias";
import { Abertura, Quadro, SemDados, Vazio } from "@/componentes/Partes";
import { lerNoticias, lerVivo } from "@/lib/dados";
import { dataHora, dia, humorEmPalavras, numero, pct, pctSinal, usd } from "@/lib/formato";
import { NOMES } from "@/lib/nomes";
import Link from "next/link";

const META_DIAS = 30;

function resumo(pesos: Record<string, number>): string {
  const v = Object.entries(pesos);
  const lado = (nome: string, l: [string, number][]) =>
    l.length ? `${nome} ${pct(l.reduce((s, [, p]) => s + Math.abs(p), 0), 0)}: ${l.sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).map(([m]) => m).join(", ")}` : null;
  return [lado("Comprado", v.filter(([, p]) => p > 0)), lado("Vendido", v.filter(([, p]) => p < 0))].filter(Boolean).join(". ") || "Fora do mercado";
}

export default async function AoVivo() {
  const [d, n] = await Promise.all([lerVivo(), lerNoticias()]);
  if (!d) return <SemDados />;
  const p = d.patrimonio, atual = p.at(-1)?.[1] ?? null, inicial = p[0]?.[1] ?? null;
  const btc = d.patrimonio_btc?.length === p.length && d.patrimonio_btc[0] != null ? d.patrimonio_btc : null;
  const fimBtc = btc?.findLast((v) => v !== null) ?? null;
  const pico = d.freio.pico, queda = atual !== null && pico ? Math.max(0, 1 - atual / pico) : 0;
  const horas = (Date.now() - Date.parse(d.gerado_em)) / 3_600_000;
  const moedas = Object.keys(d.alvo.pesos).filter((m) => d.alvo.pesos[m] || d.posicao?.[m])
    .sort((a, b) => d.alvo.pesos[b] - d.alvo.pesos[a]);
  const ontem = Date.now() - 24 * 3_600_000;
  const importantes = (n?.itens ?? []).filter((x) => (x.relevancia === "alta" || x.relevancia === "media") && Date.parse(x.publicada) > ontem)
    .sort((a, b) => Number(b.relevancia === "alta") - Number(a.relevancia === "alta") || b.publicada.localeCompare(a.publicada)).slice(0, 3);
  const c = d.comparacao, ultimo = c.dias.at(-1);
  return (
    <>
      <Abertura titulo="Ao vivo">V10 operando na testnet da Binance, com dinheiro fictício. Atualizado em {dataHora(d.gerado_em)}.</Abertura>
      {d.freio.disparado_em && <p className="aviso grave"><b>Freio acionado.</b> A conta caiu {pct(d.freio.limite, 0)} desde o pico; o robô zerou as posições e parou.</p>}
      {horas > 3 && <p className="aviso"><b>Sem notícias há {Math.floor(horas)} horas.</b> O computador deve estar desligado ou sem internet. As posições continuam abertas na corretora.</p>}
      <div className="quadros">
        <Quadro rotulo="Patrimônio" numero={atual === null ? "–" : usd(atual)}>
          {atual !== null && inicial ? `${pctSinal(atual / inicial - 1, 2)} desde o início, em ${dataHora(p[0][0])}` : ""}</Quadro>
        <Quadro rotulo="Queda desde o pico" numero={pct(queda)} medidor={{ parte: queda / d.freio.limite, cor: queda > d.freio.limite * 0.7 ? "var(--critico)" : undefined }}>
          O freio zera tudo em {pct(d.freio.limite, 0)}</Quadro>
        <Quadro rotulo="Dias seguidos perto do ideal" numero={`${Math.min(c.seguidos, META_DIAS)} de ${META_DIAS}`} medidor={{ parte: c.seguidos / META_DIAS }}>
          {ultimo ? `Diferença de ${pct(Math.abs(ultimo.executado - ultimo.ideal), 2)} no último dia; limite de ${pct(c.limite, 0)}` : `Diferença menor que ${pct(c.limite, 0)}`}</Quadro>
      </div>
      {p.length > 1 && <Linhas titulo="Patrimônio da conta" descricao="Em dólares. Uma leitura por hora, no horário de Brasília." x={p.map(([t]) => t)} formato="usd" hora
        series={[{ id: "conta", nome: "Patrimônio", cor: "var(--s1)", valores: p.map(([, v]) => v) }]}
        comparar={btc && fimBtc !== null && atual !== null && inicial ? { botao: "Comparar com BTC",
          explicacao: `Quanto valeria o mesmo dinheiro se tivesse virado BTC no início: conta ${pctSinal(atual / inicial - 1, 2)}, BTC ${pctSinal(fimBtc / inicial - 1, 2)}.`,
          serie: { id: "btc", nome: "Em BTC", cor: "var(--s2)", valores: btc } } : undefined} />}
      {c.dias.length > 0 ? (
        <Linhas titulo="Executado e ideal" descricao="Ganho acumulado da conta contra o que a estratégia daria sem atraso nem arredondamento." x={c.dias.map((x) => x.dia)} formato="pctSinal"
          series={[{ id: "e", nome: "Executado", cor: "var(--s1)", valores: c.dias.map((x) => x.executado) }, { id: "i", nome: "Ideal", cor: "var(--s2)", valores: c.dias.map((x) => x.ideal) }]} />
      ) : <Vazio titulo="Executado e ideal">A comparação começa quando o primeiro dia fechar. Cada dia de operação vai das 21h às 21h de Brasília.</Vazio>}
      <div className="dupla">
        {d.posicao && moedas.length > 0 ? (
          <Barras titulo="Posição por moeda" descricao={`Parte do patrimônio em cada moeda. À direita do zero, comprado; à esquerda, vendido. Alvo de ${d.alvo.dia ? dia(d.alvo.dia) : "–"}.`}
            formato="pctSinal" valorNome="Na conta" marcaNome="Alvo" linhas={moedas.map((m) => ({ nome: m, valor: d.posicao![m] ?? 0, marca: d.alvo.pesos[m] }))} />
        ) : <Vazio titulo="Posição por moeda">{d.posicao ? "Fora do mercado hoje." : "A corretora não respondeu na última leitura."}</Vazio>}
        <section className="cartao"><h3>O que cada peça quer hoje</h3>
          <ul className="etapas" style={{ marginTop: 12 }}>{Object.entries(d.motores).map(([k, w]) => (
            <li key={k} style={{ gridTemplateColumns: "1fr" }}><span>{NOMES[k]}</span><small style={{ gridColumn: 1 }}>{resumo(w)}</small></li>))}</ul>
        </section>
      </div>
      {n && importantes.length > 0 && (
        <section className="cartao"><h3>Notícias que mais pesam em 24 horas</h3>
          <p className="nota">Humor: {humorEmPalavras(n.hoje.humor).toLowerCase()}. <Link href="/noticias" prefetch={false}>Ver todas</Link></p>
          <ul className="noticias">{importantes.map((x) => <Item key={x.id} n={x} />)}</ul>
        </section>)}
      <section className="cartao"><h3>Últimas execuções</h3>
        <div className="rolagem"><table>
          <thead><tr><th>Quando</th><th>Ordens</th><th>Falhas</th><th>Negociado</th><th>Distância do ideal</th><th>Deslizamento</th></tr></thead>
          <tbody>{d.execucoes.slice(-15).reverse().map((x) => (
            <tr key={x.em_utc}><td>{dataHora(`${x.em_utc.replace(" ", "T").slice(0, 19)}Z`)}</td><td>{x.ordens}</td><td>{x.falhas}</td><td>{usd(x.negociado)}</td>
              <td>{pct(x.desvio, 2)}</td><td>{x.deslizamento === null ? "–" : `${numero(x.deslizamento * 100, 3)}%`}</td></tr>))}</tbody>
        </table></div>
      </section>
    </>
  );
}

import { Linhas } from "@/componentes/Linhas";
import { Abertura, Quadro, SemDados, Vazio } from "@/componentes/Partes";
import { lerAcoes } from "@/lib/dados";
import { dataHora, dia, numero, pct, pctSinal, usd } from "@/lib/formato";
import { cor, NOMES } from "@/lib/nomes";

const ETF: Record<string, string> = {
  SPY: "500 maiores dos EUA", QQQ: "Nasdaq 100", IWM: "Pequenas dos EUA", EWZ: "Brasil", EWJ: "Japão", EWY: "Coreia do Sul",
  EWT: "Taiwan", XLE: "Energia", SMH: "Semicondutores", IGV: "Software", XBI: "Biotecnologia", GDX: "Mineradoras de ouro",
  GLD: "Ouro", SLV: "Prata",
};
const TIPO = { compra: "Compra", venda: "Venda", dividendo: "Dividendo", desdobramento: "Desdobramento" } as const;

const lista = (w: Record<string, number>) => Object.entries(w).sort((a, b) => b[1] - a[1]).map(([a, p]) => `${a} ${pct(p, 0)}`).join(", ") || "Só caixa";

export default async function Acoes() {
  const d = await lerAcoes();
  if (!d) return <SemDados />;
  const comecou = d.quando.length > 0, usados = [...new Set(d.contas.flatMap((c) => [...Object.keys(c.posicao), ...Object.keys(c.meta)]))].sort();
  return (
    <>
      <Abertura titulo="Ações">Simulação com ETFs americanos reais e as taxas da Binance. O dinheiro é fictício e nenhuma ordem é enviada. Atualizado em {dataHora(d.gerado_em)}.</Abertura>
      {d.problema && <p className="aviso"><b>O robô não negociou na última rodada.</b> Motivo: {d.problema}.</p>}
      <div className="quadros">{d.contas.map((c) => (
        <Quadro key={c.id} rotulo={NOMES[c.id]} numero={usd(c.valor)}>
          {comecou ? `${pctSinal(c.retorno, 2)} desde o início, em ${dataHora(d.quando[0])}` : `Começa com ${usd(d.capital)}`}</Quadro>))}
      </div>
      {d.quando.length > 1 ? (
        <Linhas titulo="Valor de cada conta" descricao="Em dólares, já descontadas as taxas. Só muda com a bolsa de Nova York aberta." x={d.quando} formato="usd" hora
          series={d.contas.map((c) => ({ id: c.id, nome: NOMES[c.id], cor: cor(c.id), valores: d.valores[c.id] }))} />
      ) : <Vazio titulo="Valor de cada conta">{comecou ? "O gráfico aparece na segunda leitura." : "As primeiras compras saem no próximo pregão de Nova York, com o computador ligado."}</Vazio>}
      <section className="cartao"><h3>Posição de cada conta</h3>
        <div className="rolagem"><table>
          <thead><tr><th>Conta</th><th style={{ textAlign: "left" }}>Na conta</th><th style={{ textAlign: "left" }}>Meta</th><th>Caixa</th><th>Ordens</th><th>Taxas</th><th>Dividendos</th></tr></thead>
          <tbody>{d.contas.map((c) => (
            <tr key={c.id}><td>{NOMES[c.id]}</td><td className="texto">{lista(c.posicao)}</td><td className="texto">{c.decisao ? lista(c.meta) : "–"}</td>
              <td>{usd(c.caixa)}</td><td>{c.ordens}</td><td>{usd(c.taxas)}</td><td>{usd(c.dividendos)}</td></tr>))}</tbody>
        </table></div>
        {usados.length > 0 && <p className="nota" style={{ marginTop: 10 }}>{usados.map((a) => `${a}: ${ETF[a] ?? a}`).join(". ")}.</p>}
      </section>
      <section className="cartao"><h3>Últimas operações</h3>
        {d.lancamentos.length > 0 ? (
          <div className="rolagem"><table>
            <thead><tr><th>Quando</th><th>Conta</th><th>Operação</th><th>Quantidade</th><th>Preço</th><th>Valor</th><th>Taxa</th></tr></thead>
            <tbody>{d.lancamentos.slice().reverse().map((x, i) => (
              <tr key={i}><td>{x.tipo === "compra" || x.tipo === "venda" ? dataHora(x.em) : dia(x.pregao)}</td><td>{NOMES[x.conta]}</td><td>{TIPO[x.tipo]} de {x.ativo}</td>
                <td>{x.qtd ? numero(Math.abs(x.qtd), 4) : "–"}</td><td>{x.tipo === "desdobramento" ? "–" : usd(x.preco)}</td>
                <td>{x.caixa ? usd(Math.abs(x.caixa)) : "–"}</td><td>{x.taxa ? usd(x.taxa) : "–"}</td></tr>))}</tbody>
          </table></div>) : <p className="vazio">Nenhuma operação ainda.</p>}
      </section>
      <section className="cartao"><h3>Como funciona</h3>
        <ul className="etapas" style={{ marginTop: 12 }}>
          <li><span>1</span><span>SPY com freio</span><small>Compra SPY e diminui a posição quando o mercado fica agitado.</small></li>
          <li><span>2</span><span>Momentum, 3 melhores</span><small>Fica com os 3 de 14 ETFs que mais subiram em 12 meses. Se nem eles renderem mais que o juro do dólar, fica em caixa.</small></li>
          <li><span>3</span><span>Segurar SPY</span><small>A referência. Nos testes de 2007 a 2026, nenhuma das duas regras ganhou dela com segurança.</small></li>
        </ul>
        <p className="nota" style={{ marginTop: 10 }}>Uma conferência por pregão. Só negocia quando a posição se afasta mais de {numero(d.faixa * 100, 0)} pontos da meta.
          Cada ordem paga {pct(d.custos.taxa, 2)}, no mínimo {usd(d.custos.taxa_minima)}. Dividendos entram com {pct(d.custos.imposto_dividendo, 0)} de imposto retido. Câmbio e imposto no Brasil não entram.</p>
      </section>
    </>
  );
}

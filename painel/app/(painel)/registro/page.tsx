import { Linhas } from "@/componentes/Linhas";
import { Abertura, Quadro, SemDados, Vazio } from "@/componentes/Partes";
import { lerHistorico, lerVivo } from "@/lib/dados";
import { numero, pct, pctSinal } from "@/lib/formato";
import { cor, NOMES } from "@/lib/nomes";
import type { Serie } from "@/lib/tipos";

const GRUPOS = [
  ["A V10 e suas peças", ["carteira", "classificador", "tendencia", "carry", "segurar11"]],
  ["Estratégias anteriores", ["v9", "btc100", "carry7", "segurar6"]]] as const;
const ICONE: Record<string, string> = { Pronto: "✓", Fazendo: "●", "A fazer": "○" };

function acumular(r: number[]) {
  let k = 1;
  return r.map((x) => (k *= 1 + x) - 1);
}

export default async function Registro() {
  const [d, h] = await Promise.all([lerVivo(), lerHistorico()]);
  if (!d) return <SemDados />;
  const { dias, series } = d.registro, n = dias.length, por = new Map(series.map((s) => [s.id, s]));
  const v10 = por.get("carteira");
  return (
    <>
      <Abertura titulo="Registro">Cada estratégia grava sua decisão antes de o dia acontecer, com dinheiro fictício e regras congeladas. É o único teste que não pode ser enfeitado depois.</Abertura>
      <div className="quadros">
        <Quadro rotulo="Primeira decisão, com 365 dias" numero={`${n} de 365`} medidor={{ parte: n / 365 }}>Em 26/12/2027</Quadro>
        <Quadro rotulo="Decisão final, com 730 dias" numero={`${n} de 730`} medidor={{ parte: n / 730 }}>Em 25/12/2028</Quadro>
        <Quadro rotulo="V10 no registro" numero={v10 ? pctSinal(v10.retorno, 2) : "–"}>{v10 ? `Pior queda de ${pct(-v10.queda)}` : "Esperando o primeiro dia fechar"}</Quadro>
      </div>
      {n === 0 && <Vazio titulo="Nenhum dia fechado ainda">As decisões de hoje já estão gravadas. O primeiro resultado aparece depois das 21h de Brasília, quando o dia fecha.</Vazio>}
      {n > 0 && GRUPOS.map(([titulo, ids]) => {
        const s = ids.map((i) => por.get(i)).filter((x): x is Serie => !!x);
        return s.length > 0 && <Linhas key={titulo} titulo={titulo} descricao="Ganho acumulado, já descontados taxas e funding." x={dias} formato="pctSinal"
          series={s.map((x) => ({ id: x.id, nome: NOMES[x.id], cor: cor(x.id), valores: [...Array(n - x.retornos.length).fill(null), ...acumular(x.retornos)] }))} />;
      })}
      {n > 0 && (
        <section className="cartao"><h3>Placar</h3><div className="rolagem"><table>
          <thead><tr><th>Estratégia</th><th>Retorno</th><th>Pior queda</th><th>Sharpe</th><th>t</th></tr></thead>
          <tbody>{series.map((s) => (
            <tr key={s.id} className={s.id === "carteira" ? "destaque" : undefined}><td>{NOMES[s.id]}</td><td>{pctSinal(s.retorno, 2)}</td><td>{pct(s.queda)}</td>
              <td>{s.sharpe === null ? "–" : numero(s.sharpe)}</td><td>{s.t === null ? "–" : numero(s.t)}</td></tr>))}</tbody>
        </table></div>{n < 30 && <p className="nota" style={{ marginTop: 10 }}>Sharpe e t aparecem a partir de 30 dias; antes disso são só ruído.</p>}</section>)}
      <div className="dupla">
        <section className="cartao"><h3>O que decide o futuro da V10</h3>
          <ul className="etapas" style={{ marginTop: 12 }}>
            <li><span>✓</span><span>Segue se tiver t de pelo menos 2,50</span><small>E Sharpe maior que o de simplesmente segurar as 11 moedas.</small></li>
            <li><span>✕</span><span>É descartada se terminar 365 dias sem lucro</span></li>
            <li><span>✕</span><span>É descartada se cair mais de 25% do pico</span></li>
          </ul>
        </section>
        {h && <section className="cartao"><h3>Etapas</h3>
          <ul className="etapas" style={{ marginTop: 12 }}>{h.roteiro.map((e) => (
            <li key={e.etapa}><span aria-label={e.situacao}>{ICONE[e.situacao] ?? "○"}</span><span>{e.etapa}</span>{e.situacao !== "Pronto" && <small>{e.situacao}. Pronta quando: {e.pronto_quando}</small>}</li>))}</ul>
        </section>}
      </div>
    </>
  );
}

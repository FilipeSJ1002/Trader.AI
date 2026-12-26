import { Barras } from "@/componentes/Barras";
import { Curvas } from "@/componentes/Curvas";
import { Dispersao } from "@/componentes/Dispersao";
import { Abertura, SemDados } from "@/componentes/Partes";
import { lerHistorico } from "@/lib/dados";
import { dia, numero, pct, pctSinal } from "@/lib/formato";

const TIPOS = { Swing: "var(--s1)", "Day trade": "var(--s2)" };
const ANOS = ["2022", "2023", "2024", "2025", "2026"];

function fundo(v: number | null): string | undefined {
  if (v === null) return undefined;
  return `rgb(var(${v >= 0 ? "--azul-fundo" : "--verm-fundo"}) / ${Math.min(0.5, 0.06 + Math.abs(v) * 0.45).toFixed(2)})`;
}

export default async function Testes() {
  const h = await lerHistorico();
  if (!h) return <SemDados />;
  const [a, b] = h.periodo;
  return (
    <>
      <Abertura titulo="Testes">Planos simulados de {dia(a)} a {dia(b)}. O ganho da V10 aqui está inflado: as peças foram escolhidas olhando estes mesmos dados.</Abertura>
      <Curvas {...h.curvas} />
      <Barras titulo="Quanto do resultado veio da escolha" descricao="Sharpe de 2025–26, depois do período usado para escolher. Quem escolhesse só com o que se sabia em 2024 teria ficado no zero a zero."
        formato="numero" valorNome="Sharpe em 2025–26" linhas={h.escolha.map((e) => ({ nome: e.nome, valor: e.depois, nota: `Sharpe até 2024: ${numero(e.ate_2024)}` }))} />
      <section className="cartao"><h3>Todos os planos</h3><div className="rolagem"><table>
        <thead><tr><th>Plano</th><th>Retorno total</th><th>Ao ano</th><th>Sharpe</th><th>Pior queda</th>{ANOS.map((x) => <th key={x} style={{ textAlign: "center" }}>{x === "2022" ? "2022*" : x}</th>)}</tr></thead>
        <tbody>{h.planos.map((p) => (
          <tr key={p.nome} className={p.nome === "Carteira de 3 peças" ? "destaque" : undefined}><td>{p.nome === "Carteira de 3 peças" ? "V10 (carteira de 3 peças)" : p.nome}</td>
            <td>{pctSinal(p.retorno, 0)}</td><td>{p.ao_ano === null ? "–" : pctSinal(p.ao_ano, 0)}</td><td>{p.sharpe === null ? "–" : numero(p.sharpe)}</td><td>{pct(p.queda)}</td>
            {ANOS.map((x) => <td key={x} className="calor" style={{ background: fundo(p.anos[x]) }}>{p.anos[x] === null ? "–" : pctSinal(p.anos[x]!, 0)}</td>)}</tr>))}</tbody>
      </table></div><p className="nota" style={{ marginTop: 10 }}>* A partir de abril. O Sharpe alto da arbitragem é enganoso: quase não oscila, mas rende menos que o CDI.</p>
        <details><summary>Como cada plano funciona</summary><div className="rolagem"><table>
          <thead><tr><th>Plano</th><th className="texto">Como tenta ganhar</th><th className="texto">Risco principal</th><th className="texto">Destino</th></tr></thead>
          <tbody>{h.planos.filter((p) => p.como).map((p) => <tr key={p.nome}><td>{p.nome}</td><td className="texto">{p.como}</td><td className="texto">{p.risco}</td><td className="texto">{p.destino}</td></tr>)}</tbody>
        </table></div></details></section>
      <Barras titulo="Tentando derrubar a V10" descricao="Sharpe da carteira quando algo dá errado ou uma parte sai." formato="numero" valorNome="Sharpe"
        linhas={h.estresse.map((e) => ({ nome: e.cenario, valor: e.sharpe, nota: `Retorno ${pctSinal(e.retorno, 0)}, pior queda ${pct(e.queda, 0)}` }))} />
      <Dispersao titulo="As 132 regras testadas" descricao="Cada ponto é uma regra. Muitas iam bem até 2024 e pararam de funcionar depois; nenhuma passou no critério definido antes do teste."
        pontos={h.regras} cores={TIPOS} />
      {h.acoes && (
        <section className="cartao"><h3>Bolsa de ações</h3>
          <p className="nota" style={{ marginTop: 6 }}>Dez regras em 14 fundos de índice (ETFs), de {dia(h.acoes.periodo[0])} a {dia(h.acoes.periodo[1])}, já descontados juros e custos. Nenhuma ganhou de simplesmente segurar o SPY (as 500 maiores empresas dos EUA) com folga maior que a sorte.</p>
          <div className="rolagem"><table>
            <thead><tr><th>Regra</th><th>Ao ano</th><th>Sharpe</th><th>Pior queda</th>{["Até 2013", "2014–19", "2020–26"].map((x) => <th key={x} style={{ textAlign: "center" }}>{x}</th>)}</tr></thead>
            <tbody>{h.acoes.planos.map((p) => (
              <tr key={p.nome} className={p.referencia ? "destaque" : undefined}><td>{p.nome}{p.referencia && " (referência)"}</td><td>{pctSinal(p.ao_ano, 1)}</td><td>{numero(p.sharpe)}</td><td>{pct(p.queda, 0)}</td>
                {p.periodos.map((v, k) => <td key={k} className="calor" style={{ background: fundo(v) }}>{pctSinal(v, 0)}</td>)}</tr>))}</tbody>
          </table></div></section>)}
      {h.acoes && (
        <Barras titulo="A V10 com um quarto em ações" descricao="Sharpe de abril de 2022 a dezembro de 2026. A diferença é pequena demais para separar de sorte, então a V10 segue igual." formato="numero" valorNome="Sharpe"
          linhas={h.acoes.com_v10.map((x) => ({ nome: x.nome, valor: x.sharpe, nota: `Retorno ${pctSinal(x.retorno, 0)}, pior queda ${pct(x.queda, 0)}` }))} />)}
    </>
  );
}

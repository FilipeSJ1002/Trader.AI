import { Barras } from "@/componentes/Barras";
import { Linhas } from "@/componentes/Linhas";
import { Abertura, SemDados } from "@/componentes/Partes";
import { lerHistorico } from "@/lib/dados";
import { cor } from "@/lib/nomes";

export default async function Versoes() {
  const h = await lerHistorico();
  if (!h) return <SemDados />;
  return (
    <>
      <Abertura titulo="Versões">O que cada versão tentou, o que deu e por que acabou.</Abertura>
      <Barras titulo="As versões no mesmo período: julho a dezembro de 2025" formato="pctSinal" valorNome="Retorno"
        descricao="Único período em que há teste guardado de quase todas. A V5, a V6 e a V7 foram testadas uma vez só, e a V8 mostrou que isso pode variar de 5 a 16 pontos por sorte."
        linhas={h.mesmo_periodo.map((m) => ({ nome: m.nome, valor: m.valor, nota: m.nota, cor: m.id === "btc" ? cor("btc") : undefined }))} />
      <section className="cartao"><ol className="versoes" reversed>{[...h.versoes].reverse().map((v) => (
        <li key={v.id} className="versao">
          <span className="id">{v.id}</span>
          <div><h3>{v.nome}</h3><p className="meta">{v.quando} · {v.situacao}</p><p>{v.ideia}</p>{v.fim && <p className="fim">{v.fim}</p>}</div>
          <p className="resultado"><strong>{v.numero}</strong>{v.rotulo}</p>
        </li>))}</ol></section>
      <Linhas titulo="A conta de testnet na época da V9" x={h.testnet_v9.dias} formato="usd"
        descricao="Em dólares, só ganhos e perdas já realizados. A V9 parou em 07/11/2026 e deixou posições abertas; o degrau do fim é o fechamento delas, quando a V10 assumiu. A corretora não guarda o que veio antes de 28/09."
        series={[{ id: "saldo", nome: "Saldo", cor: cor("v9"), valores: h.testnet_v9.saldo }]} />
    </>
  );
}

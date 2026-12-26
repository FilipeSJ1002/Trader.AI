import { Barras } from "@/componentes/Barras";
import { Abertura, SemDados } from "@/componentes/Partes";
import { lerHistorico } from "@/lib/dados";
import { numero, pct, pctSinal } from "@/lib/formato";

const EMPATE = [{ valor: 0.5, nome: "moeda: 50%" }];
const EXTREMOS = { min: 0.47, max: 0.6 };

export default async function Modelos() {
  const h = await lerHistorico();
  if (!h) return <SemDados />;
  const m = h.modelos, laranja = "var(--s2)";
  return (
    <>
      <Abertura titulo="Modelos">Quanto cada modelo acerta a direção do mercado, medido só em dias que ele nunca viu. Acertar 50% é o mesmo que jogar uma moeda.</Abertura>
      <h2>Classificador da V9, hoje uma peça da V10</h2>
      <div className="dupla">
        <Barras titulo="Acerto por prazo da previsão" descricao="O risco horizontal é a margem de erro. Só o de 3 dias passou no teste estatístico (t = 3,40)." ponto formato="pct" {...EXTREMOS} valorNome="Acerto"
          referencias={EMPATE} linhas={m.prazo.map((x) => ({ ...x, cor: laranja }))} />
        <Barras titulo="Acerto por tamanho do histórico" descricao="Prazo de 3 dias. Com menos de um ano de dados, o modelo vira moeda." ponto formato="pct" {...EXTREMOS} valorNome="Acerto"
          referencias={EMPATE} linhas={m.janela.map((x) => ({ ...x, cor: laranja }))} />
        <Barras titulo="Acerto por algoritmo" descricao="O traço é o mesmo algoritmo com os dados de funding a mais. Não ajudou o escolhido, o gradient boosting." ponto formato="pct" {...EXTREMOS}
          valorNome="Só preço e volume" marcaNome="Com funding" referencias={EMPATE} linhas={m.algoritmo.map((x) => ({ nome: x.nome, valor: x.valor, marca: x.com_funding, cor: laranja }))} />
        <Barras titulo="Acerto quando o modelo tem mais certeza" descricao="Gradient boosting. Nos dias de maior confiança ele não acerta mais; esperar certeza não ajuda." ponto formato="pct" {...EXTREMOS} valorNome="Acerto"
          referencias={EMPATE} linhas={m.confianca.map((x) => ({ ...x, cor: laranja }))} />
      </div>
      <h2>Alavancagem</h2>
      <div className="dupla">
        <Barras titulo="Retorno em 3,5 anos" descricao="Simulação com um modelo que acerta 53,7%. Apostar mais rende menos." ponto formato="pctSinal" valorNome="Retorno"
          referencias={[{ valor: 0, nome: "0%" }]} linhas={m.alavancagem.map((x) => ({ nome: x.nome, valor: x.retorno, erro: x.erro, nota: x.zeradas ? `${x.zeradas} de 6 contas zeradas` : "nenhuma conta zerada" }))} />
        <Barras titulo="Pior queda no caminho" descricao="Na mesma simulação." formato="pct" valorNome="Pior queda" linhas={m.alavancagem.map((x) => ({ nome: x.nome, valor: x.queda, cor: "var(--critico)" }))} />
      </div>
      <h2>Redes neurais da V5 e da V6</h2>
      <section className="cartao"><div className="rolagem"><table>
        <thead><tr><th>Modelo</th><th>Erro na validação</th><th>Retorno, jul a dez/2025</th><th>Operações</th></tr></thead>
        <tbody>{m.rede.map((r) => <tr key={r.nome}><td>{r.nome}</td><td>{numero(r.erro_validacao, 4)}</td><td>{pctSinal(r.retorno)}</td><td>{r.operacoes}</td></tr>)}</tbody>
      </table></div><p className="nota" style={{ marginTop: 10 }}>Mais variáveis deram mais operações e resultado pior. No mesmo período, segurar Bitcoin deu {pct(h.mesmo_periodo.find((x) => x.id === "btc")!.valor)}.</p></section>
    </>
  );
}

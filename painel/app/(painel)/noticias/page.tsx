import { Linhas } from "@/componentes/Linhas";
import { ListaNoticias } from "@/componentes/Noticias";
import { Abertura, Quadro, SemDados, Vazio } from "@/componentes/Partes";
import { lerNoticias } from "@/lib/dados";
import { dataHora, dia, humorEmPalavras, numero, pct, pctSinal } from "@/lib/formato";

const MINIMO_DE_DIAS = 30;
const quantas = (n: number, nome: string) => `${n} ${nome}${n === 1 ? "" : "s"}`;

export default async function Noticias() {
  const d = await lerNoticias();
  if (!d) return <SemDados />;
  const { hoje, ia, placar } = d, horas = (Date.now() - Date.parse(d.gerado_em)) / 3_600_000;
  const fora = d.fontes.filter((f) => f.erro).map((f) => f.nome), fila = d.itens.filter((n) => !n.efeito).length;
  return (
    <>
      <Abertura titulo="Notícias">O que saiu, o efeito provável nos preços em 24 horas e o porquê, na leitura de uma IA. É só acompanhamento: o robô não usa nada desta página. Atualizado em {dataHora(d.gerado_em)}.</Abertura>
      {horas > 8 && <p className="aviso"><b>Sem atualização há {Math.floor(horas)} horas.</b> O computador deve estar desligado ou sem internet.</p>}
      {!ia.ok && <p className="aviso"><b>{ia.login ? "A IA está desconectada" : "A IA não respondeu"}{ia.desde && ` desde ${dataHora(ia.desde)}`}.</b> As notícias continuam chegando e esperam na fila por até 48 horas{ia.login ? ". Para voltar, entre de novo na conta do Claude no computador; o comando está no COMANDOS.md." : "; o computador tenta de novo a cada hora."}</p>}
      <div className="quadros">
        <Quadro rotulo="Humor das últimas 24 horas" numero={humorEmPalavras(hoje.humor)}>{hoje.humor === null ? "Precisa de pelo menos 3 notícias relevantes já lidas" : `${numero(hoje.humor)} numa escala de −1 a 1`}</Quadro>
        <Quadro rotulo="Relevantes em 24 horas" numero={`${hoje.positivas + hoje.negativas + hoje.neutras}`}>
          <span className="sobe">▲ {quantas(hoje.positivas, "positiva")}</span> · <span className="desce">▼ {quantas(hoje.negativas, "negativa")}</span> · ● {quantas(hoje.neutras, "neutra")}</Quadro>
        <Quadro rotulo="Publicadas em 24 horas" numero={`${hoje.lidas}`}>{fora.length ? `Sem resposta agora: ${fora.join(", ")}` : `Em ${d.fontes.length} fontes acompanhadas`}{fila > 0 && `. ${fila} na fila da IA`}</Quadro>
      </div>
      {d.panorama && <section className="cartao"><h3>Observação da IA</h3><p style={{ marginTop: 6, maxWidth: "85ch" }}>{d.panorama.texto}</p><p className="nota" style={{ marginTop: 6 }}>Escrita em {dataHora(d.panorama.em)}</p></section>}
      <ListaNoticias itens={d.itens} />
      {d.dias.length === 0 ? (
        <Vazio titulo="A IA acerta?">Cada dia, o humor das notícias será comparado com o que o Bitcoin fez no dia seguinte. A conta começa quando o primeiro dia fechar, às 21h de Brasília. Só depois de {MINIMO_DE_DIAS} dias dá para começar a dizer se serve para algo.</Vazio>
      ) : (
        <>
          {d.dias.length > 2 && <Linhas titulo="Humor das notícias por dia" descricao="De −1, só notícia ruim, a 1, só notícia boa. O mesmo fato em vários sites conta uma vez." x={d.dias.map((x) => x.dia)} formato="numero" referencia={{ valor: 0, nome: "" }}
            series={[{ id: "humor", nome: "Humor", cor: "var(--s1)", valores: d.dias.map((x) => x.humor) }]} />}
          <section className="cartao"><h3>A IA acerta?</h3>
            <p className="nota">{placar.dias === 0 ? "Esperando o primeiro dia seguinte fechar." : `O humor apontou o lado certo do Bitcoin em ${placar.acertos} de ${placar.dias} dias (${pct(placar.acertos / placar.dias, 0)}). Apostar sempre no lado mais comum teria acertado ${placar.sempre_igual}.`}{placar.dias < MINIMO_DE_DIAS && ` Com menos de ${MINIMO_DE_DIAS} dias, é só sorte ou azar.`}</p>
            <div className="rolagem baixa"><table>
              <thead><tr><th>Dia</th><th>Positivas</th><th>Negativas</th><th>Neutras</th><th>Humor</th><th>Bitcoin no dia seguinte</th><th>Acertou</th></tr></thead>
              <tbody>{d.dias.slice(-30).reverse().map((x) => (
                <tr key={x.dia}><td>{dia(x.dia)}</td><td>{x.positivas}</td><td>{x.negativas}</td><td>{x.neutras}</td><td>{x.humor === null ? "–" : numero(x.humor)}</td>
                  <td>{x.btc_seguinte === null ? "–" : pctSinal(x.btc_seguinte, 2)}</td><td>{!x.humor || x.btc_seguinte === null ? "–" : x.humor > 0 === x.btc_seguinte > 0 ? "Sim" : "Não"}</td></tr>))}</tbody>
            </table></div>
          </section>
        </>
      )}
    </>
  );
}

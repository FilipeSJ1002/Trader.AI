# Protocolo da IA de notícias (30/12/2026)

> **CONGELADO em 30/12/2026, com o sim do Filipe**  
> Publicado no git antes de qualquer treino. Nada muda daqui em diante; mudança vira outro protocolo, com novo teste.
> O período de teste está trancado no código (`ia_noticias/`).

## Pergunta

As notícias de um dia ajudam a prever o Bitcoin do dia seguinte, a ponto de pagar o custo?

## Alvo

- **Resposta certa:** retorno do BTC no dia seguinte, em UTC. Entrada às 00:05, saída às 00:05 do outro dia, com os preços de 1 minuto da Binance em `data/`.
- **Três respostas:** sobe, neutro, cai. O limite é simétrico e calculado só no treino, de modo que um terço dos dias de treino fique neutro.
- É a mesma conta do placar do Claude (dia da leitura contra BTC do dia seguinte), o que permite comparar os dois.

## Notícias

- Uma notícia só conta 1 hora depois de publicada. No dia D entram as publicadas até 22:59 UTC de D.
- Só o título, que é o que existe em todas as bases.
- **Quantidade de notícias não entra** como informação: o volume das bases cresce com o tempo e viraria pista falsa.
- Limpeza: converter a principal de `Asia/Tehran` para UTC; tirar repetidas, sem título e hora ambígua; tirar todo o CryptoPanic; Blockworks só pela CryptoVision. Quando a mesma notícia tem duas horas, vale **a mais tarde**.
- Os rótulos de sentimento e as notas que vêm prontos nas bases não são usados. As leituras do Claude também não.

## Duas versões

| Versão | Bases | Para quê |
|---|---|---|
| **Livre** | só CryptoVision | a que pode ir para um produto |
| **Estudo** | principal + CryptoVision | saber quanto se perde ficando só com a livre |

## Separação por tempo

| Parte | Período | Dias | Livre | Estudo |
|---|---|---|---|---|
| Treino | 01/11/2019 a 30/06/2023 | 1.336 | 47.971 | 112.807 |
| Validação | 01/07 a 31/12/2023 | 182 | 8.093 | 31.246 |
| **Teste** | 01/01/2024 a 31/07/2025 | 576 | cerca de 34 mil | cerca de 153 mil |

Os 2 últimos dias de cada parte ficam de fora, porque o preço deles cairia na parte seguinte (dias já descontados na tabela). Dia sem notícia fica fora do treino e conta como neutro no teste. O teste abre **uma vez**, com todos os modelos juntos.

## Modelos, nesta ordem

1. **Referência fixa:** sempre a mesma resposta, a mais comum no treino; e comprar e segurar.
2. **Referência de preço:** regressão logística sobre retornos passados de 1, 3, 7 e 30 dias e a oscilação recente.
3. **Modelo leve de texto:** palavras do título (TF-IDF) com regressão logística. Cada dia pesa igual no treino. Um único ajuste, a força da regularização, com 3 valores, escolhido na validação.
4. **FinBERT pronto**, sem ajuste: média do sentimento do dia.

Os modelos 3 e 4 rodam nas duas versões: **4 tentativas** no teste.

## Conta

- "Sobe" compra, "cai" vende, "neutro" fica fora. É medida de sinal, não proposta de estratégia.
- Custo de 0,08% por operação completa, metade a cada entrada ou saída.
- **Medida principal:** ganho líquido diário **descontado o que o BTC daria com a mesma exposição média**. Isso tira o efeito de estar só acompanhando o mercado, que já enganou o projeto na V1.
- Medida de apoio: acerto balanceado da direção.

## Aprovação: precisa passar em tudo

1. t ≥ 2,50 na medida principal, com erro corrigido para dias dependentes. Com 4 tentativas a correção pediria 2,24; fica o valor mais duro, padrão do projeto.
2. Ganhar das duas referências depois do custo.
3. Resultado positivo em 2024 e em 2025, separados.
4. Com as notícias embaralhadas entre os dias, o ganho tem que sumir.

Se nenhum passar, o resultado é "sem sinal" e **não** se ajusta modelo maior. Se passar, a próxima etapa ainda é observação no painel, com o sim do Filipe.

> **O que dá para enxergar**  
> Com 576 dias, só um acerto de direção perto de **55%** alcançaria t = 2,50. O melhor do projeto foi 53,7%. Não passar não prova que notícia seja inútil; prova que o efeito, se existir, é pequeno demais para este teste.

## Detalhes fixados no congelamento

Escolhidos antes de ver qualquer resultado; estão em `ia_noticias/config.toml`.

- Mesma notícia = mesmo título ou mesmo endereço em até 48 horas. Título repetido depois disso é descartado.
- Texto: cada dia é a média das palavras dos seus títulos, com tamanho 1. Só palavras, sem números, porque o preço no título denunciaria a época. Vocabulário aprendido só no treino, com no mínimo 10 títulos por palavra e no máximo 20 mil palavras.
- Regularização: C = 1, 10 ou 100; vence a menor perda logarítmica na validação.
- Referência de preço: C = 1, sem escolha.
- A resposta é a classe mais provável das três.
- Para o teste, cada modelo treina de novo com treino + validação, com o C já escolhido. O limite do neutro continua o do treino.
- Erro de Newey-West com 5 defasagens; 2.000 embaralhadas.
- A validação serve só para escolher o C e achar defeitos. Ela é curta demais para aprovar ou reprovar.

## Complemento de 30/12/2026, antes de rodar o FinBERT

O protocolo não dizia estes detalhes. Foram fixados sem ver nenhum resultado do FinBERT; nada do que já estava escrito mudou.

- Modelo: `ProsusAI/finbert`, arquivo de pesos de 24/12/2020 (assinatura `e15a7b5738df…`), anterior à validação e ao teste.
- Nota do título: chance de positivo menos chance de negativo. Nota do dia: média simples dos títulos.
- Da nota do dia para a resposta: a mesma regressão logística da referência de preço, com C = 1, sem escolha.
- Título cortado em 64 pedaços de palavra.

## Complemento de 30/12/2026, antes de abrir o teste

O Filipe autorizou a abertura. O que o protocolo deixava em aberto, fixado sem ver o teste:

- C do modelo leve: 1 nas duas versões, o escolhido na validação.
- Referência fixa: a resposta mais comum do treino, que é "sobe". Para passar, o modelo precisa ganhar das três: resposta fixa, comprar e segurar, e só preço.
- Exigência 3: a medida principal precisa ser positiva em 2024 e em 2025, cada ano com a sua exposição média.
- Exigência 4: no máximo 1,25% das 2.000 embaralhadas podem igualar o modelo (5% dividido pelas 4 tentativas).
- Nenhum preço depois de 31/07/2025 é lido.
- O ensaio com a validação repetiu os números já publicados antes da abertura.

## Resultado (30/12/2026)

Teste aberto uma única vez, com o código do commit `291a71b`. **Nenhum dos quatro modelos passou.** De 01/01/2024 a 29/07/2025, 576 dias, ganhos em soma simples, já com custo:

| Quem | Dias sobe / neutro / cai | Ganho líquido | t | Acaso faz igual ou melhor | 2024 | 2025 | Passou? |
|---|---|---|---|---|---|---|---|
| Comprar e segurar (referência) | 576 / 0 / 0 | +117,2% | | | +89,3% | +27,8% | |
| Só preço (referência) | 103 / 443 / 30 | +69,8% | 1,75 | 2,3% | +54,0% | +15,8% | |
| Texto, versão livre | 138 / 354 / 84 | +16,6% | 0,14 | 31,1% | +23,3% | -6,7% | não |
| Texto, versão estudo | 90 / 473 / 13 | -9,6% | -0,95 | 79,8% | -3,0% | -6,6% | não |
| FinBERT, versão livre | 76 / 500 / 0 | +29,0% | 0,53 | 21,4% | +18,5% | +10,4% | não |
| FinBERT, versão estudo | 157 / 419 / 0 | +66,2% | 1,35 | 7,4% | +50,7% | +15,6% | não |

A CoinDesk Data acaba em 01/02/2025; daí em diante a versão estudo só tem a CryptoVision.

## Depois do teste

- **katelabs** (02 a 04/2026, 89 dias): só relato, curta demais para decidir.
- **Prova final:** nosso banco desde 26/12/2026, lado a lado com o Claude, mesma conta, decisão aos 365 dias.

> **Limite conhecido**  
> Os preços de 2024 e 2025 já foram usados em testes de outras estratégias. As notícias não. Isso pode favorecer a referência de preço, ou seja, deixa a prova mais difícil, não mais fácil.

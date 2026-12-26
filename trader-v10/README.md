# Trader.AI V10

Carteira de três motores independentes, um terço do capital em cada, em 11
perpétuos da Binance. Envia ordens **só na testnet**, e só com `--armar`. Não
existe opção para a conta real.

| Motor | O que faz | Memória |
|---|---|---|
| `classificador` | compra 6 moedas se o oráculo da V9 prevê alta; senão, caixa | 3 dias |
| `tendencia` | BTC contra as médias de 50, 100, 150 e 200 dias: compra ou vende 11 moedas | 1 dia |
| `carry` | compra as 3 de menor funding, vende as 3 de maior | 7 dias |

## Comandos

De dentro de `trader-v10/`, com o venv ativado:

```powershell
python -m v10 replay
python -m v10 previa --capital 1000
python -m pytest -q
```

Na conta de testnet (sem `--armar`, só mostram o que fariam):

| Comando | O que faz |
|---|---|
| `python -m v10 operar` | ciclo do dia: freio, decisão, só a diferença em ordens |
| `python -m v10 vigiar` | só o freio, para rodar de hora em hora |
| `python -m v10 zerar` | fecha tudo e fica parado |
| `python -m v10 religar --motivo "..."` | solta o freio |
| `python -m v10 ciclo` | para o agendador: opera se o dia ainda não foi feito, senão vigia |

Saída: 0 certo, 1 falhou (confira a conta), 2 não operou, 3 freio acionado.

O freio dispara com queda acima de 25% desde o pico. Ele só age quando o programa
roda: com a máquina desligada, a conta fica sem proteção.

No PC, a tarefa `TraderAI V10 testnet` do Windows chama `ciclo --armar` de hora em
hora, sem janela. Problemas viram aviso na tela e ficam em `estado/execucao.log`.

## O que esperar

No teste de 10/04/2022 a 23/12/2026: +211%, Sharpe 1,48, pior queda de −12,5%.
**Esse ganho está inflado**: as peças foram escolhidas olhando o mesmo período.
A mesma receita escolhida só com dados até 2024 deu −0,3% em 2025–26. O teste que
vale é o registro adiante, a partir de 26/12/2026.

A planilha da pesquisa mostra +207% e 1,46. A diferença está nos dois primeiros
dias, em que a V10 fica em caixa por falta de história.

## Onde fica cada coisa

| Caminho | Papel |
|---|---|
| `config/v10.toml` | todos os números da estratégia |
| `v10/motores/` | um arquivo por motor; cada um só devolve pesos |
| `v10/carteira.py` | soma os motores e apura o resultado |
| `v10/ordens.py` | do peso à ordem: valor mínimo, passo, só a diferença |
| `v10/freio.py` | para tudo se a queda passar do limite |
| `v10/executor.py` | o ciclo na conta, e os motivos para não operar |
| `v10/agendado.py` | a rodada de hora em hora e os avisos |
| `v10/corretora.py` | única porta com chave para a Binance, só testnet |
| `config/operacao.toml` | limites do freio e da execução (fora da trava) |
| `estado/` | memória da conta; não vai para o git, não apague |
| `v10/diario.py` | memória em disco: reiniciar não muda a decisão |
| `v10/mercado.py` | dados públicos; recusa decidir com buraco |
| `v10/trava.py` | recusa rodar se a estratégia mudou (`congelado.json`) |
| `v9_congelada/` | cópia do oráculo da V9; mexer na V9 não afeta a V10 |
| `referencia/` | dados e pesos da pesquisa, para replay e testes sem internet |

Mudar `config/`, `motores/`, `carteira.py` ou `v9_congelada/` cria **outra**
estratégia, com registro e data de início novos.

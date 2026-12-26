# Painel

Site com senha que mostra o andamento do projeto: conta de testnet, registro
adiante, notícias, versões, modelos e testes. Next.js, hospedado na Vercel.

- O robô envia um resumo depois de cada ciclo (`trader-v10/v10/painel.py`). As
  chaves da corretora nunca saem do computador.
- As notícias chegam por outro envio (`trader-v10/noticias/`): título, link e a
  leitura da IA, sem o texto da matéria.
- Os números ficam num armazenamento **privado** da Vercel. Não há dado nenhum
  neste repositório, nem no código que o navegador baixa.
- `lib/dados.ts` é o único caminho até os dados, e confere a sessão ali dentro.
- Cada `git push` no ramo `main` que mexe nesta pasta publica o site sozinho.
  Os outros ramos não publicam nada.
- Sem senha definida, ninguém entra. Trocar a senha derruba todas as sessões.

| Variável na Vercel | O que é |
|---|---|
| `SENHA_HASH` | resumo da senha (scrypt); criado por `node senha.mjs` |
| `SESSAO_SEGREDO` | assina o cookie de entrada |
| `ENVIO_HASH` | resumo da chave que o computador usa para enviar |

```
npm install
npm test              # senha, sessão e envio
npm run build
node senha.mjs        # define ou troca a senha
```

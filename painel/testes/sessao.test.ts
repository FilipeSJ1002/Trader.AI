import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { beforeEach, test } from "node:test";
import { anotarErro, bloqueado } from "../lib/limite.ts";
import { configurado, criarHash, criarSessao, DURACAO_S, envioAutorizado, senhaCorreta, sessaoValida } from "../lib/sessao.ts";

const hash = await criarHash("senha de teste 1");
beforeEach(() => { process.env.SENHA_HASH = hash; process.env.SESSAO_SEGREDO = "s".repeat(43); delete process.env.ENVIO_HASH; });

test("só a senha certa entra", async () => {
  assert.equal(await senhaCorreta("senha de teste 1"), true);
  for (const s of ["", "senha de teste 2", "senha de teste 1 ", "x".repeat(300)]) assert.equal(await senhaCorreta(s), false);
});

test("sem senha ou segredo definidos, ninguém entra", async () => {
  const boa = criarSessao();
  for (const [k, v] of [["SENHA_HASH", ""], ["SENHA_HASH", "lixo"], ["SESSAO_SEGREDO", ""], ["SESSAO_SEGREDO", "curto"]]) {
    process.env.SENHA_HASH = hash; process.env.SESSAO_SEGREDO = "s".repeat(43);
    process.env[k] = v;
    assert.equal(configurado(), false);
    assert.equal(await senhaCorreta("senha de teste 1"), false);
    assert.equal(sessaoValida(boa), false);
    assert.throws(() => criarSessao());
  }
});

test("sessão vence, não aceita adulteração e cai quando a senha muda", async () => {
  const s = criarSessao();
  assert.equal(sessaoValida(s), true);
  assert.equal(sessaoValida(s, Date.now() + (DURACAO_S + 5) * 1000), false);
  const [v, a] = s.split(".");
  for (const x of [undefined, "", v, `${Number(v) + 9}.${a}`, `${v}.${"0".repeat(64)}`, `${s}0`]) assert.equal(sessaoValida(x), false);
  process.env.SENHA_HASH = await criarHash("outra senha qualquer");
  assert.equal(sessaoValida(s), false);
});

test("envio exige a chave inteira", () => {
  const chave = "k".repeat(43);
  assert.equal(envioAutorizado(`Bearer ${chave}`), false);          // nada definido no site
  process.env.ENVIO_HASH = createHash("sha256").update(chave).digest("hex");
  assert.equal(envioAutorizado(`Bearer ${chave}`), true);
  for (const x of [null, "", chave, `Bearer ${chave}k`, `Bearer ${process.env.ENVIO_HASH}`]) assert.equal(envioAutorizado(x), false);
});

test("oito erros travam o endereço por 15 minutos", () => {
  for (let i = 0; i < 8; i++) { assert.equal(bloqueado("1.1.1.1", 1000), false); anotarErro("1.1.1.1", 1000); }
  assert.equal(bloqueado("1.1.1.1", 1000), true);
  assert.equal(bloqueado("2.2.2.2", 1000), false);
  assert.equal(bloqueado("1.1.1.1", 1000 + 16 * 60 * 1000), false);
});

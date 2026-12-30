# -*- coding: utf-8 -*-
"""
python -m acoes rodar     atualiza as contas fictícias e manda ao painel
python -m acoes ver       mostra as contas na tela

Uma conferência por pregão, na primeira rodada com o mercado aberto. Nas outras,
só anota quanto a conta vale. Lê a decisão do registro congelado: não decide nada.
Não existe código para enviar ordem: aqui não há chave nem corretora.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import tomllib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from acoes import conta
from acoes.cotacao import Cotacao, buscar

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
ESTADO = RAIZ / "estado"
CONTAS = ("freio", "momentum", "segurar_spy")
DETALHE = timedelta(days=45)          # antes disso, uma leitura por dia basta no painel


class Parada(RuntimeError):
    """Algo impede de negociar com segurança. A conta fica como está."""


def ler_config() -> dict:
    with open(RAIZ / "config" / "acoes.toml", "rb") as f:
        return tomllib.load(f)


def ler_estado(arq: Path) -> dict:
    if not arq.exists():
        return {"contas": {k: [] for k in CONTAS}, "conferido": {}, "leituras": [], "precos": {}, "saltos": {}}
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
        return {k: d[k] for k in ("contas", "conferido", "leituras", "precos", "saltos")}
    except (ValueError, KeyError, TypeError) as e:
        raise Parada(f"{arq.name} está ilegível e não será recriado: {e}") from e     # recomeçar apagaria o histórico


def ler_decisoes(arq: Path) -> dict[str, dict[str, dict[str, float]]]:
    """{dia: {estratégia: {ativo: peso}}}"""
    saida: dict = {}
    with open(arq, encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["estrategia"] in CONTAS:
                pesos = {a: float(v) for a, v in x.items() if a.isupper() and float(v) > 0}
                saida.setdefault(x["dia"], {})[x["estrategia"]] = pesos
    return {d: w for d, w in saida.items() if len(w) == len(CONTAS)}


def decisao_do(decisoes: dict, pregao: date, max_dias: int) -> tuple[str, dict]:
    boas = [d for d in decisoes if d <= pregao.isoformat()]
    if not boas or (pregao - date.fromisoformat(max(boas))).days > max_dias:
        raise Parada("sem decisão recente no registro das ações")
    return max(boas), decisoes[max(boas)]


def conferir_saltos(e: dict, cot: dict[str, Cotacao], limite: float) -> None:
    """Preço que pula sem desdobramento publicado: espera um pregão antes de acreditar."""
    novos = []
    for a, q in cot.items():
        antes = e["precos"].get(a)
        if antes and abs(q.preco / antes - 1) > limite and q.pregao not in q.desdobramentos:
            visto = e["saltos"].setdefault(a, q.pregao.isoformat())
            if visto == q.pregao.isoformat():
                novos.append(a)
        else:
            e["saltos"].pop(a, None)
    if novos:
        raise Parada(f"preço de {', '.join(novos)} pulou mais de {limite:.0%}; pode ser desdobramento")


def passo(e: dict, decisoes: dict, cot: dict[str, Cotacao], agora: datetime, cfg: dict) -> tuple[list[str], str | None]:
    """Muda o estado em memória. Devolve o que fez e o que impediu de negociar."""
    c, cap, spy = cfg["custos"], cfg["capital"], cot["SPY"]
    feito: list[str] = []
    problema = None
    conferir_saltos(e, cot, cfg["seguranca"]["salto"])
    preco, hoje = {a: q.preco for a, q in cot.items()}, spy.pregao.isoformat()
    for k in CONTAS:
        for x in conta.eventos(e["contas"][k], cot, spy.pregao, c):
            e["contas"][k].append({"em": iso(agora), **x})
            feito.append(f"{k}: {x['tipo']} de {x['ativo']}")
    if spy.aberta(agora, cfg["seguranca"]["cotacao_max_min"]):
        try:
            dia, metas = decisao_do(decisoes, spy.pregao, cfg["decisao_max_dias"])
        except Parada as p:
            dia, metas, problema = None, {}, str(p)
        for k in CONTAS if dia else ():
            if e["conferido"].get(k, {}).get("pregao") == hoje:
                continue
            usa = {*metas[k], *conta.posicao(e["contas"][k])}
            velhas = [a for a in usa if not cot[a].aberta(agora, cfg["seguranca"]["cotacao_max_min"])]
            if velhas:
                problema = f"sem cotação de agora para {', '.join(sorted(velhas))}"
                continue                                    # tenta de novo na próxima hora
            ordens = conta.ajustar(e["contas"][k], metas[k], preco, cap, hoje, cfg["faixa"], c)
            e["contas"][k] += [{"em": iso(agora), **o} for o in ordens]
            e["conferido"][k] = {"pregao": hoje, "decisao": dia, "meta": metas[k]}
            feito += [f"{k}: {o['tipo']} {abs(o['qtd']):.4f} {o['ativo']} a {o['preco']:.2f}, taxa {o['taxa']:.2f}" for o in ordens]
    if len(e["conferido"]) == len(CONTAS) and (not e["leituras"] or e["leituras"][-1][0] < iso(spy.em)):
        e["leituras"].append([iso(spy.em)] + [round(conta.valor(e["contas"][k], cap, preco), 4) for k in CONTAS])
    e["precos"] = {**e["precos"], **preco}
    return feito, problema


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _afinar(leituras: list[list], agora: datetime) -> list[list]:
    limite, dias = iso(agora - DETALHE), {}
    for x in leituras:
        dias[x[0] if x[0] >= limite else x[0][:10]] = x      # a última de cada dia antigo
    return list(dias.values())


def montar(e: dict, cfg: dict, agora: datetime, problema: str | None) -> dict:
    cap, preco, contas = cfg["capital"], e["precos"], []
    for k in CONTAS:
        l = e["contas"][k]
        v = conta.valor(l, cap, preco) if l else cap
        contas.append({
            "id": k, "valor": round(v, 2), "retorno": round(v / cap - 1, 6), "caixa": round(conta.caixa(l, cap), 2),
            "taxas": round(sum(x["taxa"] for x in l), 2),
            "dividendos": round(sum(x["caixa"] for x in l if x["tipo"] == "dividendo"), 2),
            "ordens": sum(x["tipo"] in ("compra", "venda") for x in l),
            "posicao": {a: round(q * preco[a] / v, 5) for a, q in conta.posicao(l).items()},
            "meta": {a: round(p, 5) for a, p in e["conferido"].get(k, {}).get("meta", {}).items()},
            "decisao": e["conferido"].get(k, {}).get("decisao")})
    leituras = _afinar(e["leituras"], agora)
    ultimas = sorted(({"conta": k, **x} for k in CONTAS for x in e["contas"][k]), key=lambda x: x["em"])[-40:]
    return {"gerado_em": iso(agora), "capital": cap, "faixa": cfg["faixa"], "custos": cfg["custos"],
            "problema": problema, "contas": contas, "quando": [x[0] for x in leituras],
            "valores": {k: [round(x[i + 1], 2) for x in leituras] for i, k in enumerate(CONTAS)},
            "lancamentos": [{**x, "qtd": round(x["qtd"], 6), "caixa": round(x["caixa"], 2), "preco": round(x["preco"], 4)}
                            for x in ultimas]}


def rodar(pasta: Path = ESTADO, agora: datetime | None = None, buscar=buscar, enviar=None) -> int:
    from v10.freio import gravar_json
    agora, cfg, arq = agora or datetime.now(timezone.utc), ler_config(), pasta / "acoes.json"
    feito, problemas, enviado, e = [], [], False, None
    try:
        lido = ler_estado(arq)
        decisoes = ler_decisoes(Path(json.loads((pasta / "acoes_config.json").read_text(encoding="utf-8"))["decisoes"]))
        ativos = {"SPY"} | {a for k in CONTAS for a in conta.posicao(lido["contas"][k])}
        if decisoes:
            ativos |= {a for w in decisoes[max(decisoes)].values() for a in w}
        cot, e = buscar(sorted(ativos)), lido
        antes = json.dumps(e, sort_keys=True)
        try:
            feito, p = passo(e, decisoes, cot, agora, cfg)
            problemas += [p] if p else []
        except Parada as p:
            problemas.append(str(p))
        if json.dumps(e, sort_keys=True) != antes:
            gravar_json(arq, e)                              # um arquivo só: ou grava tudo, ou nada
    except (Parada, OSError, ValueError, KeyError) as x:
        problemas.append(str(x) if isinstance(x, Parada) else f"{type(x).__name__}: {x}"[:200])
    if e is not None:
        try:
            from noticias.__main__ import publicar
            enviado = publicar(montar(e, cfg, agora, problemas[0] if problemas else None), pasta, agora, enviar, "acoes")
        except Exception as x:
            problemas.append(f"painel: {type(x).__name__}: {x}"[:200])
    linha = f"[{agora:%Y-%m-%d %H:%M}] " + " | ".join(
        (feito or ["nada a fazer"]) + (["enviado"] if enviado else []) + problemas)
    with open(pasta / "acoes.log", "a", encoding="utf-8") as f:
        f.write(linha + "\n")
    print(linha)
    return 1 if problemas else 0


def ver() -> None:
    d = montar(ler_estado(ESTADO / "acoes.json"), ler_config(), datetime.now(timezone.utc), None)
    for c in d["contas"]:
        tem = ", ".join(f"{a} {p:.0%}" for a, p in c["posicao"].items()) or "só caixa"
        print(f"{c['id']:<12} US$ {c['valor']:>9,.2f} ({c['retorno']:+.2%}) | {tem} | {c['ordens']} ordens, US$ {c['taxas']:.2f} em taxas")


def main() -> int:
    p = argparse.ArgumentParser(prog="acoes", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=("rodar", "ver"))
    if p.parse_args().cmd == "ver":
        ver()
        return 0
    return rodar()


if __name__ == "__main__":
    raise SystemExit(main())

# -*- coding: utf-8 -*-
"""
python -m noticias rodar     coleta, pede a leitura da IA e manda ao painel
python -m noticias ver       mostra as últimas na tela
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from noticias import juiz
from noticias.banco import Banco, iso
from noticias.fontes import coletar
from noticias.resumo import SINAL, montar

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
ESTADO = RAIZ / "estado"
REENVIO = timedelta(hours=6)      # a Vercel limita gravações: sem novidade, só mostra que está viva


def ler_config() -> dict:
    with open(RAIZ / "config" / "noticias.toml", "rb") as f:
        return tomllib.load(f)


def _ler_json(arq: Path) -> dict:
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def julgar(b: Banco, cfg: dict, agora: datetime, perguntar=juiz.perguntar) -> str | None:
    """Passa a fila para a IA. Devolve o nome do modelo, ou None se não havia o que julgar."""
    ia, usado = cfg["ia"], None
    for _ in range(ia["chamadas_por_rodada"]):
        vaga = ia["por_dia"] - b.julgadas_desde(agora - timedelta(hours=24))
        lote = b.pendentes(agora, ia["validade_h"])[-max(0, min(vaga, ia["por_chamada"])):] if vaga > 0 else []
        if not lote:
            break
        lidas = [o for o in b.recentes(agora - timedelta(hours=36))
                 if o["relevancia"] in ("alta", "media") and o["mesma_que"] is None][:60]
        resposta, usado = perguntar({
            "agora": iso(agora),
            "ja_lidas": [{"id": o["id"], "titulo": o["titulo_pt"], "efeito": o["efeito"],
                          "publicada": o["publicada_em"]} for o in lidas],
            "noticias": [{"id": n["id"], "fonte": n["fonte"], "publicada": n["publicada_em"],
                          "titulo": n["titulo"], "resumo": n["resumo"]} for n in lote]}, ia["modelo"])
        opinioes, panorama = juiz.conferir(resposta, {n["id"] for n in lote}, {o["id"] for o in lidas})
        if not opinioes:
            raise juiz.IAIndisponivel("a resposta da IA veio incompleta")
        b.opinar(opinioes, panorama, usado, juiz.REGRA, agora)
    return usado


def atualizar_btc(b: Banco, agora: datetime, baixar=None) -> None:
    """Retorno diário do Bitcoin, só quando um dia novo fechou e há humor para comparar."""
    ontem = (agora.date() - timedelta(days=1)).isoformat()
    primeira = b.c.execute("SELECT MIN(julgada_em) FROM opiniao").fetchone()[0]
    tem = b.btc()
    if not primeira or primeira[:10] >= ontem or ontem in tem:
        return
    if baixar is None:
        from v10.mercado import baixar
    import pandas as pd
    n = (agora.date() - datetime.fromisoformat(max(tem, default=primeira[:10])[:10]).date()).days + 2
    r = baixar(["BTCUSDT"], pd.Timestamp(agora.replace(tzinfo=None)), dias=n + 2, exigir_dias=n
               ).fechamento["BTCUSDT"].pct_change().dropna()
    b.guardar_btc({f"{d:%Y-%m-%d}": float(v) for d, v in r.items() if f"{d:%Y-%m-%d}" > primeira[:10]})


def publicar(dados: dict, pasta: Path, agora: datetime, enviar=None, tipo: str = "noticias") -> bool:
    """Só envia se algo mudou, ou de 6 em 6 horas."""
    destino, arq = _ler_json(pasta / "painel.json"), pasta / f"{tipo}_envio.json"
    if not destino:
        return False
    marca = hashlib.sha256(json.dumps({k: v for k, v in dados.items() if k != "gerado_em"},
                                      sort_keys=True).encode()).hexdigest()
    ultimo = _ler_json(arq)
    if ultimo.get("marca") == marca and iso(agora - REENVIO) < ultimo.get("em", ""):
        return False
    if enviar is None:
        from v10.painel import enviar
    enviar(destino["url"], destino["chave"], tipo, dados)
    from v10.freio import gravar_json
    gravar_json(arq, {"em": iso(agora), "marca": marca})
    return True


def rodar(pasta: Path = ESTADO, agora: datetime | None = None, coletar=coletar,
          perguntar=juiz.perguntar, baixar=None, enviar=None, aviso=None) -> int:
    agora, cfg = agora or datetime.now(timezone.utc), ler_config()
    problemas: list[str] = []
    b = Banco(pasta / "noticias.db")
    try:
        achadas, fontes = coletar(cfg["fonte"], agora)
        novas = b.guardar(achadas, agora)
        if len(fontes) == len(cfg["fonte"]):
            problemas.append("nenhuma fonte respondeu")
        antes = _ler_json(pasta / "noticias_ia.json")
        ia = {"ok": True, "login": False, "modelo": antes.get("modelo"), "desde": None}
        try:
            ia["modelo"] = julgar(b, cfg, agora, perguntar) or ia["modelo"]
        except juiz.IAIndisponivel as e:
            problemas.append(f"IA: {e}")
            ia.update(ok=False, login=isinstance(e, juiz.SemLogin), desde=antes.get("desde") or iso(agora))
        try:
            atualizar_btc(b, agora, baixar)
        except Exception as e:                       # o preço só alimenta o placar
            problemas.append(f"preço do BTC: {type(e).__name__}: {e}"[:200])
        from v10.freio import gravar_json
        hoje, avisado = agora.date().isoformat(), antes.get("avisado")
        if ia["login"] and avisado != hoje:
            if aviso is None:
                from v10.agendado import avisar as aviso
            aviso("Notícias: a IA precisa de login", "Entre de novo na conta do Claude. O comando está em COMANDOS.md.")
            avisado = hoje
        gravar_json(pasta / "noticias_ia.json", {**ia, "avisado": avisado})
        try:
            enviado = publicar(montar(b, cfg, agora, ia, fontes), pasta, agora, enviar)
        except Exception as e:
            enviado = False
            problemas.append(f"painel: {type(e).__name__}: {e}"[:200])
        fila = len(b.pendentes(agora, cfg["ia"]["validade_h"]))
    finally:
        b.fechar()
    if fontes and len(fontes) < len(cfg["fonte"]):
        problemas.append("sem resposta de " + ", ".join(sorted(fontes)))
    linha = (f"[{agora:%Y-%m-%d %H:%M}] {novas} novas, {fila} na fila, "
             f"{'enviado' if enviado else 'sem envio'}" + "".join(f" | {p}" for p in problemas))
    with open(pasta / "noticias.log", "a", encoding="utf-8") as f:
        f.write(linha + "\n")
    print(linha)
    return 1 if problemas and not enviado else 0


def ver(quantas: int = 15) -> None:
    b, agora = Banco(ESTADO / "noticias.db"), datetime.now(timezone.utc)
    marca = {1: "+", -1: "-", 0: "="}
    try:
        for o in [o for o in b.recentes(agora - timedelta(days=3)) if o["relevancia"] != "nenhuma"][:quantas]:
            print(f"{marca[SINAL[o['efeito']]] if o['efeito'] else '?'} [{o['relevancia'] or 'na fila'}] "
                  f"{o['titulo_pt'] or o['titulo']} ({o['fonte']})")
            if o["observacao"]:
                print(f"    {o['observacao']}")
    finally:
        b.fechar()


def main() -> int:
    p = argparse.ArgumentParser(prog="noticias", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=("rodar", "ver"))
    if p.parse_args().cmd == "ver":
        ver()
        return 0
    return rodar()


if __name__ == "__main__":
    raise SystemExit(main())

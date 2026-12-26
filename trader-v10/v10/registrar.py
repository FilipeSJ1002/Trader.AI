# -*- coding: utf-8 -*-
"""
v10/registrar.py — registro adiante da V10, com dinheiro fictício
==================================================================

Grava a carteira de cada dia ANTES de o resultado existir. Dias em que o
computador ficou desligado são preenchidos depois, com o atraso anotado.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path

import pandas as pd

from v10 import trava
from v10.carteira import apurar, medidas, montar_motores, pesos_do_dia
from v10.config import ler_config
from v10.diario import Diario
from v10.mercado import Mercado, agora_utc, baixar

INICIO = pd.Timestamp("2026-12-26")
NOMES = {"carteira": "**V10 (as 3 peças)**", "classificador": "Peça 1: classificador",
         "tendencia": "Peça 2: tendência do BTC", "carry": "Peça 3: carry de funding",
         "segurar6": "Segurar as 6 moedas", "segurar11": "Segurar as 11 moedas"}
MINIMO_PARA_SHARPE = 30


def resumo(w: pd.Series) -> str:
    w = w[w.abs() > 1e-9]
    if w.empty:
        return "caixa"
    partes = []
    for titulo, x in (("comprado", w[w > 0]), ("vendido", -w[w < 0])):
        if len(x):
            itens = ", ".join(f"{a[:-4]} {v:.0%}" for a, v in
                              x.sort_values(ascending=False).items())
            partes.append(f"{titulo} {x.sum():.0%} ({itens})")
    return "; ".join(partes)


def registrar(saida: Path, m: Mercado | None = None, agora: pd.Timestamp | None = None,
              inicio: pd.Timestamp = INICIO, previsor=None) -> int:
    trava.conferir()
    agora = agora if agora is not None else agora_utc()
    hoje = agora.floor("D")
    if hoje < inicio:
        print(f"V10: o registro começa em {inicio:%d/%m/%Y} 00:00 UTC. Nada gravado.")
        return 0
    cfg = ler_config()
    ativos = cfg["universo"]["todos"]
    arquivo = saida / "decisoes.csv"
    feitos = set(pd.read_csv(arquivo, parse_dates=["dia"]).dia) if arquivo.exists() else set()
    dias = [d for d in pd.date_range(inicio, hoje) if d not in feitos]

    m = m or baixar(ativos, agora, dias=max(500, (hoje - inicio).days + 300))
    diario = Diario(saida / "diario.json")
    motores = montar_motores(cfg, previsor) if dias else []
    seis = cfg["universo"]["classificador"]
    for d in dias:
        w = pesos_do_dia(cfg, m, d, motores, diario)
        w["segurar6"] = pd.Series({a: (a in seis) / len(seis) for a in ativos})
        w["segurar11"] = pd.Series(1 / len(ativos), ativos)
        _acrescentar(arquivo, d, agora, w, ativos)
    print(f"V10: {len(dias)} dia(s) gravado(s).")
    _painel(saida / "PAINEL V10.md", arquivo, m, cfg, agora)
    return len(dias)


def _acrescentar(arquivo: Path, dia, agora, w: dict, ativos: list[str]) -> None:
    """O dia inteiro numa escrita só, para não existir dia pela metade."""
    b = io.StringIO()
    c = csv.writer(b, lineterminator="\n")
    if not arquivo.exists():
        c.writerow(["dia", "estrategia", "gravado_em_utc", "atraso_h", *ativos])
    atraso = round((agora - dia) / pd.Timedelta(hours=1), 1)
    for nome in NOMES:
        c.writerow([f"{dia:%Y-%m-%d}", nome, f"{agora:%Y-%m-%d %H:%M:%S}", atraso,
                    *(repr(round(float(w[nome][a]), 10)) for a in ativos)])
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with open(arquivo, "a", encoding="utf-8", newline="") as f:
        f.write(b.getvalue())


def _painel(caminho: Path, arquivo: Path, m: Mercado, cfg: dict, agora) -> None:
    d = pd.read_csv(arquivo, parse_dates=["dia"])
    ativos = cfg["universo"]["todos"]
    fechados = d[d.dia <= m.ultimo_dia]
    n = fechados.dia.nunique()
    t = ["# Painel da V10", "",
         f"Atualizado em {agora:%d/%m/%Y %H:%M} UTC por `python -m v10 registrar`. Não editar.",
         "", "Critérios: [[Registro adiante da V10 (25-12-2026)]]. Dinheiro fictício.", ""]
    if n:
        t += [f"**{n} dia(s) fechado(s)** desde {fechados.dia.min():%d/%m/%Y}. "
              "Decisão só aos 365 e 730 dias.", "",
              "| | Retorno | Sharpe | t | Pior queda |", "|---|---|---|---|---|"]
        for k, nome in NOMES.items():
            w = fechados[fechados.estrategia == k].set_index("dia")[ativos]
            x = medidas(apurar(w, m, cfg["custo"]["por_perna"]))
            s, tt = ((f"{x['sharpe']:+.2f}", f"{x['t']:+.2f}")
                     if n >= MINIMO_PARA_SHARPE else ("–", "–"))
            t.append(f"| {nome} | {x['retorno']:+.1%} | {s} | {tt} | {x['queda']:.1%} |")
        t += ["", f"Sharpe e t só aparecem a partir de {MINIMO_PARA_SHARPE} dias."]
    else:
        t.append("Nenhum dia fechado ainda.")
    u = d[d.dia == d.dia.max()].set_index("estrategia")
    t += ["", f"## Posição de {d.dia.max():%d/%m/%Y}", ""]
    t += [f"- {NOMES[k]}: {resumo(u.loc[k, ativos].astype(float))}"
          for k in ("carteira", "classificador", "tendencia", "carry")]
    t += ["", f"Dias gravados com mais de 24h de atraso: "
              f"{d[d.atraso_h > 24].dia.nunique()} de {d.dia.nunique()}."]
    caminho.write_text("\n".join(t) + "\n", encoding="utf-8")

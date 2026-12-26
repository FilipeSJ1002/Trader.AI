# -*- coding: utf-8 -*-
"""
v10/mercado.py — os dados que os motores enxergam
==================================================

Só dados PÚBLICOS da Binance: preço à vista em barras de 4h e funding dos
perpétuos. Não usa chave de API e não envia ordem.

Convenção de datas, válida no projeto inteiro
---------------------------------------------
`fechamento.loc[d]` é o preço no FIM do dia d (UTC). Uma decisão "para o dia D"
usa, no máximo, dados do dia D-1. Quem garante isso é `ate_vespera`, e não a
atenção de quem escreve o motor.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

UM_DIA = pd.Timedelta(days=1)
VELAS = "https://api.binance.com/api/v3/klines"
FUNDING = "https://fapi.binance.com/fapi/v1/fundingRate"
REGRAS = "https://fapi.binance.com/fapi/v1/exchangeInfo"


class DadosIncompletos(RuntimeError):
    """Faltou dado. Decidir assim seria decidir sobre outro mercado."""


@dataclass(frozen=True)
class Mercado:
    fechamento: pd.DataFrame                 # dia x moeda
    funding: pd.DataFrame                    # dia x moeda, soma do dia
    barras: dict[str, pd.DataFrame] = field(default_factory=dict)   # 4h

    @property
    def ultimo_dia(self) -> pd.Timestamp:
        return self.fechamento.index[-1]

    def ate_vespera(self, dia: pd.Timestamp) -> "Mercado":
        """Só o que existia às 00:00 de `dia`."""
        return Mercado(
            self.fechamento[self.fechamento.index < dia],
            self.funding[self.funding.index < dia],
            {a: b[b.ts < dia] for a, b in self.barras.items()},
        )


def agora_utc() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC").tz_localize(None)


def _api(url: str, **p):
    for tentativa in range(4):
        try:
            alvo = url + ("?" + urllib.parse.urlencode(p) if p else "")
            with urllib.request.urlopen(alvo, timeout=20) as r:
                return json.load(r)
        except Exception:
            if tentativa == 3:
                raise
            time.sleep(3 * (tentativa + 1))


def _paginas(url: str, instante, de: pd.Timestamp, **p) -> list:
    inicio, saida = int(de.tz_localize("UTC").timestamp() * 1000), []
    while True:
        x = _api(url, startTime=inicio, limit=1000, **p)
        saida += x
        if len(x) < 1000:
            return saida
        inicio = instante(x[-1]) + 1
        time.sleep(0.1)


def baixar(ativos: list[str], agora: pd.Timestamp | None = None,
           dias: int = 500, exigir_dias: int = 260) -> Mercado:
    """
    Baixa `dias` dias de história. Aborta se faltar QUALQUER barra ou funding
    nos últimos `exigir_dias` (a média mais longa usa 200).
    """
    agora = agora if agora is not None else agora_utc()
    hoje = agora.floor("D")
    de = hoje - dias * UM_DIA

    def um(a: str):
        v = _paginas(VELAS, lambda r: r[0], de, symbol=a, interval="4h")
        b = pd.DataFrame([r[:6] for r in v],
                         columns=["ts", "abertura", "maxima", "minima",
                                  "fechamento", "volume"]).astype(float)
        b["ts"] = pd.to_datetime(b.ts.astype("int64"), unit="ms")
        b = b[b.ts + pd.Timedelta(hours=4) <= agora].reset_index(drop=True)

        f = _paginas(FUNDING, lambda r: r["fundingTime"], de, symbol=a)
        t = pd.to_datetime([int(r["fundingTime"]) for r in f], unit="ms").round("h")
        # A cobrança das 00:00 pertence a quem segurou até o fim do dia anterior.
        dia = (t - pd.Timedelta(hours=1)).floor("D")
        s = pd.Series([float(r["fundingRate"]) for r in f], dia)
        # Sem a cobrança das 00:00 de hoje, a soma de ontem sairia menor e
        # nada acusaria: o dia existe, só está incompleto.
        if t.max() < hoje:
            raise DadosIncompletos(f"{a}: o funding das 00:00 ainda não saiu")
        return a, b, s.groupby(level=0).sum()

    with ThreadPoolExecutor(4) as ex:
        partes = list(ex.map(um, ativos))

    por_dia = {a: b.set_index("ts").fechamento.resample("D") for a, b, _ in partes}
    fech = pd.DataFrame({a: g.last() for a, g in por_dia.items()})
    n = pd.DataFrame({a: g.count() for a, g in por_dia.items()})
    fech, n = fech[fech.index < hoje], n[n.index < hoje]
    fund = pd.DataFrame({a: f for a, _, f in partes}).reindex(fech.index)

    corte = hoje - exigir_dias * UM_DIA
    if fech.empty or fech.index[-1] != hoje - UM_DIA:
        raise DadosIncompletos("o dia de ontem ainda não está completo")
    if (n[n.index >= corte] < 6).any().any():
        raise DadosIncompletos("faltam barras de 4h")
    if fund[fund.index >= corte].isna().any().any():
        raise DadosIncompletos("falta funding")
    return Mercado(fech, fund, {a: b for a, b, _ in partes})


def exigir_completo(m: Mercado, dia: pd.Timestamp, dias_preco: int,
                    dias_funding: int) -> None:
    """
    Recusa decidir `dia` com buraco nos dados que os motores leem.

    Sem isto, um funding ausente faria o carry ir para caixa EM SILÊNCIO, e o
    registro mostraria uma falha de rede como se fosse uma decisão.
    """
    vespera = dia - UM_DIA
    for nome, tabela, n in (("preço", m.fechamento, dias_preco),
                            ("funding", m.funding, dias_funding)):
        t = tabela.reindex(pd.date_range(vespera - (n - 1) * UM_DIA, vespera))
        if not finito(t):
            falhas = t.index[t.isna().any(axis=1)]
            raise DadosIncompletos(
                f"{nome} faltando em {len(falhas)} dia(s), o último em {falhas[-1]:%d/%m/%Y}")


def baixar_regras(ativos: list[str]) -> dict[str, dict[str, str]]:
    """Valor mínimo de ordem e passo de quantidade de cada perpétuo."""
    saida = {}
    for s in _api(REGRAS)["symbols"]:
        if s["symbol"] in ativos:
            f = {x["filterType"]: x for x in s["filters"]}
            passo = max(f["LOT_SIZE"]["stepSize"], f["MARKET_LOT_SIZE"]["stepSize"],
                        key=float)
            saida[s["symbol"]] = {"minimo": f["MIN_NOTIONAL"]["notional"],
                                  "passo": passo}
    faltam = set(ativos) - set(saida)
    if faltam:
        raise DadosIncompletos(f"sem regras de ordem para {sorted(faltam)}")
    return saida


def retorno_diario(m: Mercado) -> pd.DataFrame:
    return m.fechamento.pct_change(fill_method=None)


def finito(df: pd.DataFrame) -> bool:
    return bool(np.isfinite(df.to_numpy(dtype=float)).all())

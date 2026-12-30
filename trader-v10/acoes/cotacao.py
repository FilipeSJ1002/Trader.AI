# -*- coding: utf-8 -*-
"""Preço, horário do pregão, dividendos e desdobramentos dos ETFs. Só leitura pública (Yahoo)."""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

URL = "https://query1.finance.yahoo.com/v8/finance/chart/"


@dataclass(frozen=True)
class Cotacao:
    preco: float
    em: datetime                                   # quando o preço foi negociado, em UTC
    pregao: date                                   # dia do pregão desse preço, em Nova York
    abre: datetime
    fecha: datetime
    dividendos: dict[date, float] = field(default_factory=dict)
    desdobramentos: dict[date, float] = field(default_factory=dict)

    def aberta(self, agora: datetime, max_min: float) -> bool:
        """Pregão normal em curso e preço de agora. Feriado cai na segunda condição."""
        return (self.abre <= agora < self.fecha and self.em >= self.abre
                and agora - self.em <= timedelta(minutes=max_min))


def interpretar(r: dict) -> Cotacao:
    m, ev = r["meta"], r.get("events") or {}
    utc = lambda s: datetime.fromtimestamp(s, timezone.utc)
    dia = lambda s: utc(s + m["gmtoffset"]).date()
    regular, preco = m["currentTradingPeriod"]["regular"], float(m["regularMarketPrice"])
    if not preco > 0:
        raise ValueError("preço inválido")
    return Cotacao(
        preco, utc(m["regularMarketTime"]), dia(m["regularMarketTime"]),
        utc(regular["start"]), utc(regular["end"]),
        {dia(e["date"]): float(e["amount"]) for e in (ev.get("dividends") or {}).values()},
        {dia(e["date"]): float(e["numerator"]) / float(e["denominator"])
         for e in (ev.get("splits") or {}).values()})


def _uma(ativo: str) -> Cotacao:
    q = urllib.parse.urlencode({"range": "3mo", "interval": "1d", "events": "div,splits"})
    pedido = urllib.request.Request(f"{URL}{urllib.parse.quote(ativo)}?{q}",
                                    headers={"User-Agent": "Mozilla/5.0"})
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(pedido, timeout=20) as r:
                return interpretar(json.load(r)["chart"]["result"][0])
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(3 * (tentativa + 1))
    raise AssertionError


def buscar(ativos: list[str]) -> dict[str, Cotacao]:
    with ThreadPoolExecutor(4) as ex:
        return dict(zip(ativos, ex.map(_uma, ativos)))

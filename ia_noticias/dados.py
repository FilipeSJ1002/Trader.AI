# -*- coding: utf-8 -*-
"""
ia_noticias/dados.py — notícias limpas e preço do dia seguinte
==============================================================

O período de teste fica trancado: sem `abrir_teste`, nada a partir dele sai daqui,
nem notícia nem preço.
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).parent
CFG = tomllib.loads((AQUI / "config.toml").read_text(encoding="utf-8"))
RAIZ = Path(os.environ.get("TRADER_DADOS", AQUI.parent))     # onde estão data/ e datasets_brutos/
DIA = pd.Timedelta(days=1)
FIM_LIVRE = pd.Timestamp(CFG["periodos"]["teste"][0])


def _norma(s: pd.Series) -> pd.Series:
    return s.fillna("").str.lower().str.replace(r"[^a-z0-9]+", " ", regex=True).str.strip()


def _chave(u: pd.Series) -> pd.Series:
    u = u.fillna("").str.lower().str.replace(r"^https?://(www\.)?", "", regex=True)
    return u.str.replace(r"[?#].*$", "", regex=True).str.rstrip("/")


def do_ira(s: pd.Series) -> pd.Series:
    """A base principal grava a hora do Irã, não UTC. Hora ambígua vira vazia."""
    t = pd.to_datetime(s).dt.tz_localize("Asia/Tehran", ambiguous="NaT", nonexistent="NaT")
    return t.dt.tz_convert("UTC").dt.tz_localize(None)


def ler_cryptovision(pasta: Path) -> pd.DataFrame:
    d = pd.read_csv(pasta / "cryptovision/CryptoDataSet.csv", dtype=str, usecols=["URL", "Title", "Date Time"])
    t = pd.to_datetime(d["Date Time"], errors="coerce", utc=True, format="mixed").dt.tz_localize(None)
    d = pd.DataFrame({"t": t, "titulo": d.Title, "url": d.URL})
    return d[~d.url.fillna("").str.contains("cryptopanic.com", regex=False)]          # 6 h de atraso em parte


def ler_coindesk(pasta: Path) -> pd.DataFrame:
    d = pd.read_parquet(pasta / "coindesk_data/noticias.parquet",
                        columns=["published_on", "title", "source", "url"])
    d = d[d.source != "blockworks"]                                                   # parte 5 h adiantada
    return pd.DataFrame({"t": do_ira(d.published_on), "titulo": d.title, "url": d.url})


def limpar(d: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por notícia. Se ela tem duas horas, vale a mais tarde, para não saber antes."""
    prazo = pd.Timedelta(hours=CFG["noticia"]["mesma_noticia_h"])
    d = d.assign(n=_norma(d.titulo), k=_chave(d.url)).reset_index(drop=True)
    d.loc[d.k == "", "k"] = "sem endereço " + d.index[d.k == ""].astype(str)
    d = d[d.t.notna() & (d.n != "")]
    for c in ("n", "k"):
        d = d.sort_values("t", kind="stable")
        perto = d.t - d.groupby(c).t.transform("min") <= prazo
        d["t"] = d.t.where(perto).groupby(d[c]).transform("max")
        d = d.drop_duplicates(c)
    return d.sort_values("t", kind="stable")[["t", "titulo", "n"]].reset_index(drop=True)


def noticias(versao: str, abrir_teste: bool = False, pasta: Path | None = None) -> pd.DataFrame:
    pasta = pasta or RAIZ / "datasets_brutos/noticias"
    partes = [ler_cryptovision(pasta)] + ([ler_coindesk(pasta)] if versao == "estudo" else [])
    d = pd.concat(partes, ignore_index=True)
    atraso = pd.Timedelta(hours=CFG["noticia"]["atraso_h"])
    fim = pd.Timestamp(CFG["periodos"]["teste"][1]) + DIA if abrir_teste else FIM_LIVRE
    d = limpar(d[d.t + atraso < fim])
    d["dia"] = (d.t + atraso).dt.floor("D")
    return d[d.dia < fim]


def tabela_de_precos(minutos: pd.Series) -> pd.DataFrame:
    """Uma linha por dia D da notícia: retorno do dia seguinte e o que o preço já mostrava antes."""
    h, m = map(int, CFG["preco"]["entrada"].split(":"))
    dias = pd.date_range(minutos.index[0].ceil("D"), minutos.index[-1].floor("D"), freq="D")
    entrada = minutos.reindex(dias + pd.Timedelta(hours=h, minutes=m), method="bfill", tolerance=pd.Timedelta(hours=6))
    antes = minutos.reindex(dias, method="ffill")            # 00:00, conhecido antes de entrar
    entrada.index = antes.index = dias
    x = pd.DataFrame({f"ret{k}": antes / antes.shift(k) - 1 for k in CFG["preco"]["retornos_passados"]})
    x["oscilacao"] = antes.pct_change(fill_method=None).rolling(CFG["preco"]["oscilacao_dias"]).std()
    x["retorno"] = entrada.shift(-1) / entrada - 1
    x.index = x.index - DIA                                  # entra-se no dia seguinte ao da notícia
    return x


def precos(abrir_teste: bool = False) -> pd.DataFrame:
    d = pd.read_parquet(RAIZ / "data/BTCUSDT_1m.parquet", columns=["date", "open"])
    s = d.set_index(pd.to_datetime(d.date)).open.sort_index()
    s = s[~s.index.duplicated()]
    fim = pd.Timestamp(CFG["periodos"]["teste"][1]) + DIA if abrir_teste else FIM_LIVRE
    return tabela_de_precos(s[s.index < fim])                # depois do teste ninguém olha


def dias_da_parte(parte: str) -> pd.DatetimeIndex:
    a, b = CFG["periodos"][parte]
    return pd.date_range(a, pd.Timestamp(b) - DIA * CFG["periodos"]["folga_dias"], freq="D")


def limite_neutro(retornos_do_treino: pd.Series) -> float:
    return float(np.quantile(retornos_do_treino.dropna().abs(), 1 / 3))


def classes(r: pd.Series, limite: float) -> pd.Series:
    return pd.Series(np.where(r > limite, 1, np.where(r < -limite, -1, 0)), index=r.index)

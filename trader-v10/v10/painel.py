# -*- coding: utf-8 -*-
"""
v10/painel.py — o resumo que o site mostra
===========================================

Só LÊ o que o robô e os registros já gravaram, monta um JSON e envia ao site.
Roda depois do ciclo, e nenhuma falha daqui chega ao robô.

As chaves da Binance não saem deste computador: o site recebe números prontos.
Endereço e senha de envio ficam em estado/painel.json, fora do git.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import pandas as pd

from v10.carteira import apurar, medidas
from v10.config import ler_config
from v10.executor import ESTADO, ler_operacao
from v10.freio import gravar_json
from v10.mercado import UM_DIA, VELAS, Mercado, agora_utc, baixar
from v10.registrar import INICIO, MINIMO_PARA_SHARPE

ORDEM = ["carteira", "v9", "btc100", "carry7", "classificador", "tendencia", "carry",
         "segurar6", "segurar11"]
HORAS_DETALHADAS = 24 * 45        # antes disso, uma leitura por dia basta


def _csv(caminho: Path, **k) -> pd.DataFrame:
    return pd.read_csv(caminho, **k) if caminho.exists() else pd.DataFrame()


# ── registros com dinheiro fictício ─────────────────────────────────────────
def ler_registros(arquivos: list[Path]) -> dict[str, pd.DataFrame]:
    """Pesos por estratégia. As referências estão nos dois arquivos; vale a primeira."""
    saida: dict[str, pd.DataFrame] = {}
    for arq in arquivos:
        d = pd.read_csv(arq, parse_dates=["dia"])
        ativos = [c for c in d.columns if c.endswith("USDT")]
        for nome, x in d.groupby("estrategia"):
            saida.setdefault(nome, x.set_index("dia")[ativos].sort_index())
    return {k: saida[k] for k in ORDEM if k in saida}


def retornos(registros: dict[str, pd.DataFrame], m: Mercado, custo: float) -> pd.DataFrame:
    """Retorno líquido por dia FECHADO. Mesma conta do registro oficial."""
    return pd.DataFrame({k: apurar(w[w.index <= m.ultimo_dia], m, custo)
                         for k, w in registros.items() if (w.index <= m.ultimo_dia).any()})


def retornos_com_cache(registros, pasta: Path, agora: pd.Timestamp, custo: float,
                       baixar=baixar) -> pd.DataFrame:
    """Só baixa preço quando um dia novo fechou: uma vez por dia, não 24."""
    arq, ontem = pasta / "retornos.csv", agora.floor("D") - UM_DIA
    pronto = _csv(arq, index_col=0, parse_dates=True)
    if ontem < INICIO:
        return pd.DataFrame()
    esperado = {k for k, w in registros.items() if ontem in w.index}
    if len(pronto) and pronto.index[-1] == ontem and esperado <= set(pronto.columns):
        return pronto
    n = (agora.floor("D") - INICIO).days
    ativos = list(next(iter(registros.values())).columns)
    r = retornos(registros, baixar(ativos, agora, dias=n + 3, exigir_dias=n + 1), custo)
    if len(r):
        r.to_csv(arq, lineterminator="\n")
    return r


# ── conta de testnet ────────────────────────────────────────────────────────
def executado_por_dia(p: pd.DataFrame) -> pd.DataFrame:
    """
    Quanto a conta rendeu entre a primeira leitura de um dia e a do dia seguinte.
    Depósito e saque são descontados na leitura em que aparecem.
    """
    if len(p) < 2:
        return pd.DataFrame(columns=["retorno", "atraso_h"])
    fator = (p.patrimonio - p.movido.fillna(0.0)) / p.patrimonio.shift()
    acumulado = fator.fillna(1.0).cumprod()
    dia = p.em_utc.dt.floor("D")
    abre = ~dia.duplicated()
    k = pd.Series(acumulado[abre].to_numpy(), dia[abre])
    quando = pd.Series(p.em_utc[abre].to_numpy(), dia[abre])
    d = pd.DataFrame({"retorno": k.shift(-1) / k - 1,
                      "atraso_h": (quando.shift(-1) - quando.index - UM_DIA)
                      / pd.Timedelta(hours=1)})
    # Dia seguido de um buraco mede mais de um dia: não serve para comparar.
    seguido = pd.Series(d.index, d.index).shift(-1) - d.index == UM_DIA
    return d[seguido.to_numpy()]


def comparar(executado: pd.DataFrame, ideal: pd.Series, limite: float = 0.01) -> dict:
    x = executado.join(ideal.rename("ideal"), how="inner").dropna(subset=["retorno", "ideal"])
    ke, ki = (1 + x.retorno).cumprod() - 1, (1 + x.ideal).cumprod() - 1
    dif = ke - ki
    seguidos = 0
    for ok in reversed((dif.abs() < limite).tolist()):
        if not ok:
            break
        seguidos += 1
    return {"dias": [{"dia": f"{d:%Y-%m-%d}", "executado": round(float(ke[d]), 6),
                      "ideal": round(float(ki[d]), 6), "atraso_h": round(float(x.atraso_h[d]), 1)}
                     for d in x.index],
            "seguidos": seguidos, "limite": limite}


# ── o mesmo dinheiro em BTC ─────────────────────────────────────────────────
def _btc_no_minuto(quando: pd.Timestamp) -> float | None:
    """Preço público do BTC no mercado real, na abertura do minuto da leitura."""
    ini = int(quando.floor("min").timestamp() * 1000)
    with urllib.request.urlopen(f"{VELAS}?symbol=BTCUSDT&interval=1m&startTime={ini}&limit=1",
                                timeout=15) as r:
        v = json.load(r)
    return float(v[0][1]) if v and v[0][0] == ini else None


def precos_btc(quando: pd.Series, pasta: Path, buscar=_btc_no_minuto) -> pd.Series:
    """Um preço por leitura do patrimônio. Cada um é buscado uma vez e fica em estado/btc.csv."""
    arq = pasta / "btc.csv"
    tem = _csv(arq, index_col=0, parse_dates=True)
    tem = tem["preco"] if len(tem) else pd.Series(dtype=float)
    novos = {}
    for t in quando[~quando.isin(tem.index)]:
        try:
            v = buscar(t)
        except Exception:                 # sem internet: tenta de novo no próximo ciclo
            break
        if v:
            novos[t] = v
    if novos:
        extra = pd.Series(novos)
        tem = (pd.concat([tem, extra]) if len(tem) else extra).sort_index()
        tem.rename("preco").rename_axis("em_utc").to_csv(arq, lineterminator="\n")
    return tem.reindex(pd.DatetimeIndex(quando))


def mesmo_em_btc(p: pd.DataFrame, preco: pd.Series) -> pd.Series:
    """Quanto valeria a conta se o dinheiro do início (e cada depósito) tivesse virado BTC."""
    x = pd.Series(preco.to_numpy(dtype=float), p.index)
    if x.empty or pd.isna(x.iloc[0]):
        return x * float("nan")
    comprado = p.movido.fillna(0.0) / x.ffill()
    comprado.iloc[0] = p.patrimonio.iloc[0] / x.iloc[0]
    return comprado.cumsum() * x


def _afinar(p: pd.DataFrame, agora: pd.Timestamp) -> pd.DataFrame:
    velho = p.em_utc < agora - pd.Timedelta(hours=HORAS_DETALHADAS)
    return p[~velho | ~p.em_utc.dt.floor("D").duplicated()]


# ── o resumo ────────────────────────────────────────────────────────────────
def montar(pasta: Path, registros: dict[str, pd.DataFrame], r: pd.DataFrame,
           agora: pd.Timestamp, posicao: dict | None, btc=precos_btc) -> dict:
    p = _csv(pasta / "patrimonio.csv", parse_dates=["em_utc"])
    if len(p):
        p["em_btc"] = mesmo_em_btc(p, btc(p.em_utc, pasta))
    x = _csv(pasta / "execucoes.csv")
    freio = json.loads((pasta / "freio.json").read_text(encoding="utf-8"))
    alvo = registros["carteira"].iloc[-1] if "carteira" in registros else pd.Series(dtype=float)
    linhas = []
    for k in r.columns:
        s = r[k].dropna()
        md = medidas(s)
        conta = len(s) >= MINIMO_PARA_SHARPE
        linhas.append({"id": k, "retornos": [round(float(v), 7) for v in s],
                       "retorno": round(float(md["retorno"]), 6),
                       "queda": round(float(md["queda"]), 6),
                       "sharpe": round(float(md["sharpe"]), 3) if conta else None,
                       "t": round(float(md["t"]), 3) if conta else None})
    return {
        "gerado_em": f"{agora:%Y-%m-%dT%H:%M:%SZ}",
        "inicio": f"{INICIO:%Y-%m-%d}",
        "freio": {"limite": ler_operacao()["freio"]["limite_queda"], "pico": freio["pico"],
                  "disparado_em": freio["disparado_em"], "historico": freio["historico"][-10:]},
        "patrimonio": [] if p.empty else
            [[f"{t:%Y-%m-%dT%H:%M:%SZ}", round(float(v), 2)]
             for t, v in _afinar(p, agora)[["em_utc", "patrimonio"]].itertuples(index=False)],
        # na mesma ordem de "patrimonio"
        "patrimonio_btc": [] if p.empty else
            [None if pd.isna(v) else round(float(v), 2) for v in _afinar(p, agora).em_btc],
        "execucoes": json.loads(x.tail(60).to_json(orient="records")) if len(x) else [],
        "alvo": {"dia": f"{alvo.name:%Y-%m-%d}" if len(alvo) else None,
                 "pesos": {a[:-4]: round(float(v), 5) for a, v in alvo.items()}},
        "posicao": posicao,
        "motores": {k: {a[:-4]: round(float(v), 5) for a, v in registros[k].iloc[-1].items()
                        if abs(v) > 1e-9}
                    for k in ("classificador", "tendencia", "carry") if k in registros},
        "comparacao": comparar(executado_por_dia(p), r["carteira"])
            if len(p) and "carteira" in r else {"dias": [], "seguidos": 0, "limite": 0.01},
        "registro": {"dias": [f"{d:%Y-%m-%d}" for d in r.index], "series": linhas},
    }


def ler_posicao(c, ativos: list[str]) -> dict:
    pos, e, preco = c.posicoes(), c.patrimonio(), c.precos(ativos)
    return {a[:-4]: round(float(q) * float(preco[a]) / e, 5)
            for a, q in pos.items() if a in ativos}


def enviar(url: str, chave: str, tipo: str, dados: dict) -> None:
    corpo = json.dumps(dados, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")).encode("utf-8")
    if not url.startswith(("https://", "http://localhost:")):
        raise ValueError("o endereço do painel precisa ser https")
    pedido = urllib.request.Request(
        f"{url.rstrip('/')}/api/dados?tipo={tipo}", data=corpo, method="POST",
        headers={"Authorization": f"Bearer {chave}", "Content-Type": "application/json",
                 "User-Agent": "trader-v10"})
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        if resposta.status != 200:
            raise RuntimeError(f"o site respondeu {resposta.status}")


def publicar(pasta: Path = ESTADO, agora: pd.Timestamp | None = None, abrir=None,
             baixar=baixar, enviar=enviar, btc=precos_btc) -> bool:
    """Devolve False se o painel não foi configurado neste computador."""
    arq = pasta / "painel.json"
    if not arq.exists():
        return False
    c = json.loads(arq.read_text(encoding="utf-8"))
    agora = agora if agora is not None else agora_utc()
    cfg = ler_config()
    registros = ler_registros([Path(p) for p in c["registros"]])
    r = retornos_com_cache(registros, pasta, agora, cfg["custo"]["por_perna"], baixar)
    if abrir is None:
        from v10.corretora import Testnet as abrir
    try:
        posicao = ler_posicao(abrir(), cfg["universo"]["todos"])
    except Exception:                     # sem a posição, o resto ainda interessa
        posicao = None
    enviar(c["url"], c["chave"], "vivo", montar(pasta, registros, r, agora, posicao, btc))
    return True


def publicar_sem_falhar(pasta: Path = ESTADO) -> None:
    """Chamado depois do ciclo. O estado do envio fica em estado/painel_envio.json."""
    try:
        if not publicar(pasta):
            return
        erro = None
    except Exception as e:
        erro = f"{type(e).__name__}: {e}"[:300]
    try:
        gravar_json(pasta / "painel_envio.json",
                    {"em": f"{agora_utc():%Y-%m-%d %H:%M:%S}", "erro": erro})
    except OSError:
        pass

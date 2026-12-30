# -*- coding: utf-8 -*-
"""
v10/corretora.py — a única porta para a Binance com chave
==========================================================

SÓ TESTNET. Não existe parâmetro, variável de ambiente nem argumento que aponte
para a conta real: isso exigiria escrever código novo, de propósito.

Só ordem a MERCADO. A V10 sai por mudança de peso, não por preço, então não há
stop para falhar em chegar à corretora (o incidente de 06/08/2026).
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

import pandas as pd

from v10.config import RAIZ
from v10.ordens import Ordem

ENDERECO = "https://testnet.binancefuture.com/"
RESPOSTA_PERDIDA = {-1000, -1001, -1006, -1007}   # talvez tenha executado
JA_EXISTE = -4116                                  # clientOrderId repetido
NAO_EXISTE = -2013
SEM_MUDANCA = {-4046, -4059}                       # já estava como pedido
COM_POSICAO = -4048                                # margem só muda com a moeda zerada


class CorretoraIndisponivel(RuntimeError):
    """Não deu para ler ou confirmar. Quem chama não deve operar."""


class OrdemRecusada(RuntimeError):
    """A corretora disse não: a ordem com certeza não existe."""


@dataclass(frozen=True)
class Execucao:
    quantidade: Decimal
    preco_medio: float


class Corretora(Protocol):
    def patrimonio(self) -> float: ...
    def posicoes(self) -> dict[str, Decimal]: ...
    def precos(self, ativos: list[str]) -> pd.Series: ...
    def regras(self, ativos: list[str]) -> dict[str, dict[str, str]]: ...
    def ordens_abertas(self, ativos: list[str]) -> int: ...
    def cancelar_ordens(self, ativos: list[str]) -> None: ...
    def transferencias(self, desde: pd.Timestamp) -> float: ...
    def preparar(self, ativos: list[str]) -> list[str]: ...
    def enviar(self, ordem: Ordem, identidade: str) -> Execucao: ...


class Testnet:
    def __init__(self):
        from binance.client import Client
        from dotenv import dotenv_values

        env = {**dotenv_values(RAIZ.parent / ".env"), **os.environ}
        # Sem cair para BINANCE_API_KEY: aquela é da conta à vista, e chave
        # trocada já custou um dia na V4 (APIError -2015).
        chave = env.get("BINANCE_FUTURES_API_KEY")
        segredo = env.get("BINANCE_FUTURES_SECRET_KEY")
        if not (chave and segredo):
            raise CorretoraIndisponivel(
                "faltam BINANCE_FUTURES_API_KEY e BINANCE_FUTURES_SECRET_KEY no .env")
        self._api = Client(chave, segredo, testnet=True, ping=False,
                           requests_params={"timeout": 20})
        if not self._api._create_futures_api_uri("ping").startswith(ENDERECO):
            raise CorretoraIndisponivel("a biblioteca não está apontando para a testnet")
        # O relógio do Windows erra mais de 1 s, e a Binance recusa hora adiantada em 1 s,
        # mas aceita atrasada em até 5 s (-1021). Por isso conta só da resposta em diante:
        # abrir a conexão ou tentar de novo não entra, e a hora nunca sai adiantada.
        servidor = self._ler(self._api.futures_time)["serverTime"]
        self._api.timestamp_offset = int(servidor - time.time() * 1000)
        if self._ler(self._api.futures_get_position_mode)["dualSidePosition"]:
            raise CorretoraIndisponivel(
                "a conta está em modo hedge; a V10 espera uma posição por moeda")

    @staticmethod
    def _ler(f, **p):
        """Leitura pode repetir à vontade: não muda nada na corretora."""
        for tentativa in range(3):
            try:
                return f(**p)
            except Exception as e:
                if tentativa == 2:
                    raise CorretoraIndisponivel(f"{getattr(f, '__name__', f)}: {e}") from e
                time.sleep(1 + tentativa)

    # ── leitura ────────────────────────────────────────────────────────────
    def patrimonio(self) -> float:
        return float(self._ler(self._api.futures_account)["totalMarginBalance"])

    def posicoes(self) -> dict[str, Decimal]:
        x = {p["symbol"]: Decimal(p["positionAmt"]).normalize()
             for p in self._ler(self._api.futures_position_information)}
        return {a: q for a, q in x.items() if q != 0}

    def precos(self, ativos):
        x = {p["symbol"]: float(p["markPrice"])
             for p in self._ler(self._api.futures_mark_price)}
        faltam = [a for a in ativos if x.get(a, 0) <= 0]
        if faltam:
            raise CorretoraIndisponivel(f"sem preço para {faltam}")
        return pd.Series({a: x[a] for a in ativos})

    def regras(self, ativos):
        """As da TESTNET: valor mínimo e passo não são os da conta real."""
        saida = {}
        for s in self._ler(self._api.futures_exchange_info)["symbols"]:
            if s["symbol"] in ativos and s["status"] == "TRADING":
                f = {x["filterType"]: x for x in s["filters"]}
                saida[s["symbol"]] = {
                    "minimo": f["MIN_NOTIONAL"]["notional"],
                    "passo": max(f["LOT_SIZE"]["stepSize"],
                                 f["MARKET_LOT_SIZE"]["stepSize"], key=float)}
        faltam = set(ativos) - set(saida)
        if faltam:
            raise CorretoraIndisponivel(f"fora de negociação na testnet: {sorted(faltam)}")
        return saida

    def ordens_abertas(self, ativos) -> int:
        # Condicionais ficam em outro sistema e NÃO aparecem na lista comum.
        comuns = self._ler(self._api.futures_get_open_orders)
        condicionais = self._ler(self._api.futures_get_open_algo_orders)
        if isinstance(condicionais, dict):
            condicionais = condicionais.get("orders", [])
        return sum(o["symbol"] in ativos for o in [*comuns, *condicionais])

    def transferencias(self, desde) -> float:
        x = self._ler(self._api.futures_income_history, incomeType="TRANSFER",
                      startTime=int(desde.tz_localize("UTC").timestamp() * 1000), limit=1000)
        return sum(float(i["income"]) for i in x if i["asset"] == "USDT")

    # ── escrita ────────────────────────────────────────────────────────────
    def cancelar_ordens(self, ativos) -> None:
        for a in ativos:
            self._api.futures_cancel_all_open_orders(symbol=a)
            self._api.futures_cancel_all_algo_open_orders(symbol=a)

    def preparar(self, ativos) -> list[str]:
        """1x e margem cruzada. Devolve o que não conseguiu ajustar."""
        import requests
        from binance.exceptions import BinanceAPIException

        avisos, presas = [], []
        for a in ativos:
            for f, p in ((self._api.futures_change_margin_type, {"marginType": "CROSSED"}),
                         (self._api.futures_change_leverage, {"leverage": 1})):
                try:
                    f(symbol=a, **p)
                except BinanceAPIException as e:
                    if e.code == COM_POSICAO:
                        presas.append(a)
                    elif e.code not in SEM_MUDANCA:
                        avisos.append(f"{a}: {e.message}")
                except requests.RequestException as e:
                    avisos.append(f"{a}: {e!r}")
        if presas:
            avisos.append(f"margem isolada até zerar a posição: {', '.join(presas)}")
        return avisos

    def enviar(self, ordem: Ordem, identidade: str) -> Execucao:
        """
        Envia UMA vez e confirma pela identidade.

        Se a resposta se perder, a ordem pode ter executado: reenviar dobraria a
        posição. Por isso pergunta à corretora antes de concluir qualquer coisa.
        """
        import requests
        from binance.exceptions import BinanceAPIException, BinanceRequestException

        p = dict(symbol=ordem.ativo, side="BUY" if ordem.lado == "COMPRA" else "SELL",
                 type="MARKET", quantity=f"{ordem.quantidade:f}",
                 newClientOrderId=identidade, newOrderRespType="RESULT")
        if ordem.so_reduz:
            p["reduceOnly"] = "true"
        try:
            self._api.futures_create_order(**p)
        except BinanceAPIException as e:
            # Erro 5xx, ou resposta que nem é JSON, não diz se a ordem executou.
            incerto = e.status_code >= 500 or not e.code
            if not incerto and e.code not in RESPOSTA_PERDIDA | {JA_EXISTE}:
                raise OrdemRecusada(f"{ordem.ativo}: {e.message} ({e.code})") from e
        except (requests.RequestException, BinanceRequestException):
            pass
        return self._confirmar(ordem.ativo, identidade)

    def _confirmar(self, ativo: str, identidade: str) -> Execucao:
        from binance.exceptions import BinanceAPIException

        ultimo = "sem resposta"
        for espera in (0.3, 0.7, 1.5, 3, 5):
            time.sleep(espera)
            try:
                r = self._api.futures_get_order(symbol=ativo, origClientOrderId=identidade)
            except BinanceAPIException as e:
                ultimo = "a ordem não existe" if e.code == NAO_EXISTE else str(e)
                continue
            except Exception as e:
                ultimo = repr(e)
                continue
            ultimo = r["status"]
            if r["status"] in ("FILLED", "EXPIRED", "CANCELED", "REJECTED",
                               "EXPIRED_IN_MATCH"):
                return Execucao(Decimal(r["executedQty"]), float(r["avgPrice"]))
        raise CorretoraIndisponivel(f"{ativo}: ordem {identidade} não confirmada ({ultimo})")

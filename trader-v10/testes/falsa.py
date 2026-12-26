"""Uma corretora de mentira que falha de propósito."""
from decimal import Decimal

import pandas as pd

from v10.config import ler_config
from v10.corretora import CorretoraIndisponivel, Execucao, OrdemRecusada

ATIVOS = ler_config()["universo"]["todos"]


class Morreu(BaseException):
    """O processo caiu: nada do que vem depois roda."""


class Falsa:
    def __init__(self, precos, regras, caixa=5000.0):
        self.p, self.r, self.caixa = precos.astype(float), regras, caixa
        self.pos: dict[str, Decimal] = {}
        self.enviadas, self.canceladas, self.pendentes = [], 0, 0
        self.movido, self.falhas = 0.0, {}       # falhas: nº da ordem -> tipo

    def andar(self, precos):
        self.p = precos.astype(float)

    def patrimonio(self):
        return self.caixa + sum(float(q) * self.p[a] for a, q in self.pos.items())

    def posicoes(self):
        return {a: q for a, q in self.pos.items() if q != 0}

    def precos(self, ativos):
        return self.p[ativos]

    def regras(self, ativos):
        return {a: self.r[a] for a in ativos}

    def ordens_abertas(self, ativos):
        return self.pendentes

    def cancelar_ordens(self, ativos):
        self.canceladas += 1

    def transferencias(self, desde):
        if self.movido is None:
            raise CorretoraIndisponivel("income")
        x, self.movido = self.movido, 0.0
        return x

    def preparar(self, ativos):
        return []

    def _executar(self, o, q):
        s = q if o.lado == "COMPRA" else -q
        if o.so_reduz:                            # reduceOnly nunca passa de zero
            tem = self.pos.get(o.ativo, Decimal(0))
            s = max(min(s, max(-tem, Decimal(0))), min(-tem, Decimal(0)))
        self.pos[o.ativo] = self.pos.get(o.ativo, Decimal(0)) + s
        self.caixa -= float(s) * self.p[o.ativo]
        return Execucao(abs(s), float(self.p[o.ativo]))

    def enviar(self, o, identidade):
        self.enviadas.append((o, identidade))
        tipo = self.falhas.get(len(self.enviadas))
        if tipo == "morre":
            raise Morreu
        if tipo == "recusa":
            raise OrdemRecusada(o.ativo)
        if tipo == "perdida":                     # executou, mas ninguém soube
            self._executar(o, o.quantidade)
            raise CorretoraIndisponivel("sem confirmação")
        if tipo == "parcial":
            passo = Decimal(self.r[o.ativo]["passo"])
            return self._executar(o, (o.quantidade / 2 // passo) * passo)
        return self._executar(o, o.quantidade)

# -*- coding: utf-8 -*-
"""
v10/executor.py — leva a conta até a carteira desejada
=======================================================

Um ciclo: confere a conta, confere o freio, decide, envia só a diferença,
relê a conta e anota o quanto ficou longe do ideal.

Na dúvida, não opera. Recusa quando: a estratégia mudou, falta dado, a conta tem
posição que a V10 não abriu, há ordem de outro robô pendente ou outro ciclo está
rodando. A exceção é o freio, que fecha mesmo com a conta diferente do esperado.

Simulação é o padrão. Ela percorre o mesmo caminho sobre uma CÓPIA do estado e
para antes de enviar.
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import tempfile
import time
import tomllib
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

import pandas as pd

from v10 import trava
from v10.carteira import montar_motores, pesos_do_dia
from v10.config import RAIZ, ler_config
from v10.corretora import Corretora, CorretoraIndisponivel, OrdemRecusada
from v10.diario import Diario
from v10.freio import Freio, FreioIlegivel, gravar_json
from v10.mercado import Mercado, agora_utc, baixar
from v10.ordens import Ordem, aplicar, planejar
from v10.registrar import resumo

ESTADO = RAIZ / "estado"
OK, FALHOU, RECUSOU, FREIO = 0, 1, 2, 3
VALIDADE_TRANCA = 15 * 60


class Recusa(RuntimeError):
    """A V10 decidiu não operar. Nenhuma ordem foi enviada."""


class Ocupado(Recusa):
    """Outro ciclo está rodando agora."""


def ler_operacao() -> dict:
    with open(RAIZ / "config" / "operacao.toml", "rb") as f:
        return tomllib.load(f)


@contextmanager
def tranca(pasta: Path):
    """Dois ciclos ao mesmo tempo mandariam as mesmas ordens duas vezes."""
    pasta.mkdir(parents=True, exist_ok=True)
    arq = pasta / "em_uso.lock"
    if arq.exists() and time.time() - arq.stat().st_mtime > VALIDADE_TRANCA:
        arq.unlink()                       # sobra de um processo que morreu
    try:
        f = os.open(arq, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise Ocupado("outro ciclo da V10 está rodando") from None
    try:
        os.write(f, str(os.getpid()).encode())
        os.close(f)
        yield
    finally:
        arq.unlink(missing_ok=True)


@contextmanager
def pasta_de_trabalho(pasta: Path, armar: bool):
    if armar:
        yield pasta
        return
    with tempfile.TemporaryDirectory() as t:
        copia = Path(t) / "estado"
        if pasta.exists():
            shutil.copytree(pasta, copia, ignore=shutil.ignore_patterns("*.lock"))
        copia.mkdir(exist_ok=True)
        yield copia


class Conta:
    """
    O que a V10 acha que tem. Serve para notar se mais alguém mexeu.

    Antes de enviar, grava onde está e onde quer chegar. Se o processo morrer no
    meio, qualquer posição ENTRE as duas pontas ainda é reconhecida como sua.
    """

    def __init__(self, caminho: Path):
        self.caminho = caminho
        self.existe = caminho.exists()
        d = json.loads(caminho.read_text(encoding="utf-8")) if self.existe else {}
        self.de = {a: Decimal(q) for a, q in d.get("de", {}).items()}
        self.ate = {a: Decimal(q) for a, q in d.get("ate", {}).items()}
        self.em = pd.Timestamp(d["em"]) if d else None

    def estranhas(self, real: dict[str, Decimal]) -> list[str]:
        z = Decimal(0)
        fora = []
        for a in sorted(real.keys() | self.de.keys() | self.ate.keys()):
            x, y = sorted((self.de.get(a, z), self.ate.get(a, z)))
            if not x <= real.get(a, z) <= y:
                fora.append(a)
        return fora

    def gravar(self, de: dict, ate: dict, agora: pd.Timestamp) -> None:
        self.de, self.ate, self.em, self.existe = dict(de), dict(ate), agora, True
        gravar_json(self.caminho, {
            "em": f"{agora:%Y-%m-%d %H:%M:%S}",
            "de": {a: str(q) for a, q in de.items()},
            "ate": {a: str(q) for a, q in ate.items()}})


class Ciclo:
    def __init__(self, c: Corretora, armar: bool = False, pasta: Path = ESTADO,
                 agora: pd.Timestamp | None = None, log=print):
        self.c, self.armar, self.raiz = c, armar, Path(pasta)
        self.agora = agora if agora is not None else agora_utc()
        self.cfg, self.op = ler_config(), ler_operacao()
        self.ativos = self.cfg["universo"]["todos"]
        self._log, self._n = log, 0

    # ── entradas ───────────────────────────────────────────────────────────
    def executar(self, m: Mercado | None = None, previsor=None, assumir: bool = False) -> int:
        return self._rodar(lambda: self._executar(m, previsor, assumir))

    def vigiar(self) -> int:
        """Só o freio. Feito para rodar de hora em hora entre um ciclo e outro."""
        return self._rodar(self._vigiar)

    def automatico(self, m: Mercado | None = None, previsor=None) -> int:
        """Para o agendador: o ciclo do dia, se ainda falta; senão, só o freio."""
        return self.vigiar() if self.dia_feito() else self.executar(m, previsor)

    def dia_feito(self) -> bool:
        arq = self.raiz / "execucoes.csv"
        if not arq.exists():
            return False
        x = pd.read_csv(arq)
        return bool(((x.dia == f"{self.agora:%Y-%m-%d}") & (x.falhas == 0)).any())

    def zerar(self) -> int:
        """Fecha tudo e PARA. Sem acionar o freio, o ciclo seguinte reabriria."""
        return self._rodar(self._parar)

    def religar(self, motivo: str) -> None:
        with tranca(self.raiz):
            Freio(self.raiz / "freio.json",
                  self.op["freio"]["limite_queda"]).religar(motivo, self.agora)

    def _rodar(self, f) -> int:
        with tranca(self.raiz), pasta_de_trabalho(self.raiz, self.armar) as p:
            self.pasta = p
            self.log("ARMADO, na testnet" if self.armar else "SIMULAÇÃO: nada é enviado")
            try:
                self.freio = Freio(p / "freio.json", self.op["freio"]["limite_queda"])
                self.conta = Conta(p / "conta.json")
                return f()
            except Exception as e:
                self.log(f"interrompido: {e}")      # fica no log; quem chamou decide
                raise

    def log(self, msg: str) -> None:
        linha = f"[{self.agora:%Y-%m-%d %H:%M}] {msg}"
        self._log(linha)
        if self.armar:
            with open(self.pasta / "execucao.log", "a", encoding="utf-8") as f:
                f.write(linha + "\n")

    # ── freio ──────────────────────────────────────────────────────────────
    def _conferir_freio(self) -> float:
        movido: float | None = 0.0
        if self.conta.em is not None:
            try:
                movido = self.c.transferencias(self.conta.em)
            except CorretoraIndisponivel as e:
                movido = None
                self.log(f"aviso: não li depósitos e saques ({e})")
        patrimonio = self.c.patrimonio()
        queda = self.freio.avaliar(patrimonio, movido, self.agora)
        self._anotar_patrimonio(patrimonio, movido)
        self.log(f"patrimônio US$ {patrimonio:,.2f}, queda de {queda:.1%} desde o pico "
                 f"(freio em {self.freio.limite:.0%})")
        if self.conta.existe and movido is not None:
            # Depósito contado não conta de novo; o que não foi lido fica para a próxima.
            self.conta.gravar(self.conta.de, self.conta.ate, self.agora)
        return patrimonio

    def _anotar_patrimonio(self, patrimonio: float, movido: float | None) -> None:
        """Uma linha por leitura: é a curva da conta que o painel mostra."""
        if not self.armar:
            return
        arq = self.pasta / "patrimonio.csv"
        novo = not arq.exists()
        with open(arq, "a", encoding="utf-8", newline="") as f:
            if novo:
                f.write("em_utc,patrimonio,movido\n")
            f.write(f"{self.agora:%Y-%m-%d %H:%M:%S},{patrimonio:.2f},"
                    f"{'' if movido is None else format(movido, '.2f')}\n")

    def _vigiar(self) -> int:
        if not self.conta.existe:
            raise Recusa("a V10 ainda não assumiu esta conta")
        self._conferir_freio()
        return self._fechar_pelo_freio() if self.freio.disparado else OK

    def _fechar_pelo_freio(self) -> int:
        self.log("FREIO ACIONADO: zerando e parando até revisão manual")
        zerou = self._zerar()
        return FREIO if zerou == OK else FALHOU

    def _parar(self) -> int:
        self.freio.acionar("comando zerar", self.agora)
        return self._zerar()

    def _zerar(self) -> int:
        # Uma falha ao cancelar não pode impedir o fechamento.
        if self.armar:
            try:
                self.c.cancelar_ordens(self.ativos)
            except Exception as e:
                self.log(f"aviso: não cancelei ordens pendentes ({e})")
        alvo = pd.Series(0.0, self.ativos)
        self._levar_a(alvo, 1.0, passadas=3)       # peso zero: o capital não importa
        sobra = {a: q for a, q in self.c.posicoes().items() if a in self.ativos}
        if self.armar and sobra:
            self.log(f"ATENÇÃO: ainda há posição aberta: {_texto(sobra)}")
            return FALHOU
        self.log("conta zerada" if self.armar else "é o que faria para zerar")
        return OK

    # ── ciclo principal ────────────────────────────────────────────────────
    def _executar(self, m, previsor, assumir) -> int:
        # O freio vem antes de qualquer motivo para recusar.
        if self.freio.disparado or (self.conta.existe and self._freou()):
            return self._fechar_pelo_freio()
        trava.conferir()

        real = self.c.posicoes()
        problemas = []
        alheias = sorted(set(real) - set(self.ativos))
        if alheias:
            problemas.append(f"posição em moeda que a V10 não opera: {', '.join(alheias)}")
        fora = [a for a in self.conta.estranhas(real) if a in self.ativos]
        if fora and not assumir:
            problemas.append(f"posição que a V10 não abriu em {', '.join(fora)}. Se nenhum "
                             "outro robô usa esta conta, repita com --assumir-conta")
        pendentes = self.c.ordens_abertas(self.ativos)
        if pendentes:
            problemas.append(f"{pendentes} ordem(ns) pendente(s) de outro robô")
        for p in problemas:
            self.log(("recusado: " if self.armar else "armado, recusaria: ") + p)
        if problemas and self.armar:
            raise Recusa("; ".join(problemas))

        patrimonio = self.c.patrimonio() if self.conta.existe else self._conferir_freio()
        if not self.conta.existe or fora:
            nossas = {a: q for a, q in real.items() if a in self.ativos}
            self.conta.gravar(nossas, nossas, self.agora)
        dia = self.agora.floor("D")
        m = m or baixar(self.ativos, self.agora)
        w = pesos_do_dia(self.cfg, m, dia, montar_motores(self.cfg, previsor),
                         Diario(self.pasta / "diario.json"))["carteira"]
        exposicao = float(w.abs().sum())
        if exposicao > self.op["execucao"]["exposicao_maxima"]:
            raise Recusa(f"exposição pedida de {exposicao:.2f}x passa do máximo")
        self.log(f"carteira de {dia:%d/%m/%Y}: {resumo(w)}")

        precos = self.c.precos(self.ativos)
        longe = (precos / m.fechamento.iloc[-1][self.ativos] - 1).abs()
        for a, x in longe[longe > self.op["execucao"]["aviso_preco"]].items():
            self.log(f"aviso: {a} na testnet está {x:.0%} longe do último fechamento real")
        if self.armar:
            for aviso in self.c.preparar(self.ativos):
                self.log(f"aviso: {aviso}")

        feitas, falhas = self._levar_a(w, patrimonio, self.op["execucao"]["passadas"])
        self._anotar(dia, w, patrimonio, feitas, falhas)
        return FALHOU if falhas else OK

    def _freou(self) -> bool:
        self._conferir_freio()
        return self.freio.disparado

    def _levar_a(self, w: pd.Series, patrimonio: float, passadas: int):
        """
        Planeja, envia, relê e repete só o que faltou. Devolve (feitas, falhas).

        Ordem sem confirmação encerra o ciclo: ela pode executar depois, e uma
        segunda dobraria a posição. A conta fica com o intervalo aberto, para o
        ciclo seguinte reconhecer qualquer dos dois desfechos. Encerrar posição
        pode repetir, porque reduceOnly nunca passa de zero.
        """
        regras = self.c.regras(self.ativos)
        feitas, falhas = [], []
        for _ in range(passadas):
            tem = {a: q for a, q in self.c.posicoes().items() if a in self.ativos}
            precos = self.c.precos(self.ativos)
            # Capital é o patrimônio do início: a segunda passada termina a
            # primeira, não persegue o preço.
            plano = planejar(w, tem, precos, max(patrimonio, 1e-9), regras)
            if not plano:
                break
            if not self.armar:
                for o in plano:
                    self.log(f"  faria {_frase(o)}")
                return plano, []
            self.conta.gravar(tem, aplicar(tem, plano), self.agora)
            falhas, incerta = [], False
            for o in plano:
                self._n += 1
                quem = f"v10-{self.agora:%Y%m%d%H%M%S}-{os.getpid()}-{self._n}"
                try:
                    e = self.c.enviar(o, quem)
                except (OrdemRecusada, CorretoraIndisponivel) as erro:
                    falhas.append(o)
                    self.log(f"  FALHOU {_frase(o)}: {erro}")
                    if isinstance(erro, CorretoraIndisponivel):
                        incerta = True
                        if not o.so_reduz:
                            return feitas, falhas
                    continue
                if e.quantidade > 0:
                    feitas.append((o, e, float(precos[o.ativo])))
                if e.quantidade != o.quantidade:
                    falhas.append(o)
                    self.log(f"  PARCIAL {_frase(o)}: executou {e.quantidade:f}")
                else:
                    self.log(f"  feito {_frase(o)} a {e.preco_medio:g}")
            if not incerta:
                depois = {a: q for a, q in self.c.posicoes().items() if a in self.ativos}
                self.conta.gravar(depois, depois, self.agora)
            if not falhas:
                break
        return feitas, falhas

    def _anotar(self, dia, w, patrimonio, feitas, falhas) -> None:
        """Uma linha por ciclo: é daqui que sai o critério da etapa 7."""
        if not self.armar:
            return
        precos, tem = self.c.precos(self.ativos), self.c.posicoes()
        real = pd.Series({a: float(tem.get(a, 0)) * precos[a] / patrimonio for a in self.ativos})
        desvio = float((real - w[self.ativos]).abs().sum())
        valor = sum(float(e.quantidade) * e.preco_medio for _, e, _ in feitas)
        custo = sum((e.preco_medio / p - 1) * (1 if o.lado == "COMPRA" else -1)
                    * float(e.quantidade) * p for o, e, p in feitas)
        linha = {"em_utc": f"{self.agora:%Y-%m-%d %H:%M:%S}", "dia": f"{dia:%Y-%m-%d}",
                 "patrimonio": round(patrimonio, 2), "pico": round(self.freio.pico, 2),
                 "exposicao_ideal": round(float(w.abs().sum()), 4),
                 "exposicao_real": round(float(real.abs().sum()), 4),
                 "desvio": round(desvio, 4), "ordens": len(feitas), "falhas": len(falhas),
                 "negociado": round(valor, 2),
                 "deslizamento": round(custo / valor, 6) if valor else 0.0}
        arq = self.pasta / "execucoes.csv"
        novo = not arq.exists()
        with open(arq, "a", encoding="utf-8", newline="") as f:
            x = csv.DictWriter(f, linha.keys(), lineterminator="\n")
            if novo:
                x.writeheader()
            x.writerow(linha)
        self.log(f"{len(feitas)} ordem(ns), {len(falhas)} falha(s), "
                 f"desvio de {desvio:.1%} do patrimônio em relação ao ideal")


def _frase(o: Ordem) -> str:
    return f"{o.lado} {o.quantidade:f} {o.ativo} (US$ {o.valor:,.2f})"


def _texto(pos: dict[str, Decimal]) -> str:
    return ", ".join(f"{a} {q:f}" for a, q in pos.items()) or "nenhuma"

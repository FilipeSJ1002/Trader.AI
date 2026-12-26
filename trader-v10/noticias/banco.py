# -*- coding: utf-8 -*-
"""
noticias/banco.py — o que foi visto, e quando
=============================================

Guarda cada notícia com a hora em que ELA CHEGOU AQUI e cada opinião com a hora em que
a IA a deu. É isso que permite testar depois sem olhar o futuro, então nada se altera
nem se apaga: o próprio banco recusa.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS noticia(
  id INTEGER PRIMARY KEY, fonte TEXT NOT NULL, titulo TEXT NOT NULL, resumo TEXT NOT NULL,
  link TEXT NOT NULL UNIQUE, publicada_em TEXT NOT NULL, vista_em TEXT NOT NULL,
  UNIQUE(fonte, titulo));
CREATE TABLE IF NOT EXISTS opiniao(
  noticia INTEGER PRIMARY KEY REFERENCES noticia(id), julgada_em TEXT NOT NULL,
  modelo TEXT NOT NULL, regra TEXT NOT NULL, relevancia TEXT NOT NULL, efeito TEXT NOT NULL,
  ativos TEXT NOT NULL, titulo_pt TEXT NOT NULL, observacao TEXT NOT NULL, mesma_que INTEGER);
CREATE TABLE IF NOT EXISTS panorama(em TEXT PRIMARY KEY, modelo TEXT NOT NULL, texto TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS btc(dia TEXT PRIMARY KEY, retorno REAL NOT NULL);
CREATE INDEX IF NOT EXISTS por_vista ON noticia(vista_em);
CREATE INDEX IF NOT EXISTS por_julgada ON opiniao(julgada_em);
"""


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Banco:
    def __init__(self, arquivo: Path | str):
        if isinstance(arquivo, Path):
            arquivo.parent.mkdir(parents=True, exist_ok=True)
        self.c = sqlite3.connect(arquivo, timeout=30)
        self.c.row_factory = sqlite3.Row
        self.c.executescript(_ESQUEMA + "".join(
            f"CREATE TRIGGER IF NOT EXISTS {t}_{a} BEFORE {a} ON {t} "
            f"BEGIN SELECT RAISE(ABORT, 'registro nao se altera'); END;"
            for t in ("noticia", "opiniao", "panorama") for a in ("UPDATE", "DELETE")))

    def fechar(self) -> None:
        self.c.close()

    def guardar(self, noticias: list[dict], agora: datetime) -> int:
        """A mesma notícia na hora seguinte é ignorada: vale a primeira vez que foi vista."""
        antes = self.c.total_changes
        with self.c:
            self.c.executemany(
                "INSERT OR IGNORE INTO noticia(fonte,titulo,resumo,link,publicada_em,vista_em) "
                "VALUES(?,?,?,?,?,?)",
                [(n["fonte"], n["titulo"], n["resumo"], n["link"], iso(n["publicada_em"]), iso(agora))
                 for n in sorted(noticias, key=lambda n: n["publicada_em"])])
        return self.c.total_changes - antes

    def pendentes(self, agora: datetime, validade_h: int) -> list[sqlite3.Row]:
        corte = iso(agora - timedelta(hours=validade_h))
        return self.c.execute(
            "SELECT * FROM noticia WHERE publicada_em>=? AND vista_em>=? "
            "AND id NOT IN (SELECT noticia FROM opiniao) ORDER BY id", (corte, corte)).fetchall()

    def julgadas_desde(self, quando: datetime) -> int:
        return self.c.execute("SELECT COUNT(*) FROM opiniao WHERE julgada_em>=?",
                              (iso(quando),)).fetchone()[0]

    def opinar(self, opinioes: list[dict], panorama: str, modelo: str, regra: str,
               agora: datetime) -> None:
        with self.c:
            self.c.executemany(
                "INSERT INTO opiniao VALUES(?,?,?,?,?,?,?,?,?,?)",
                [(o["id"], iso(agora), modelo, regra, o["relevancia"], o["efeito"],
                  json.dumps(o["ativos"]), o["titulo_pt"], o["observacao"], o["mesma_que"])
                 for o in opinioes])
            if panorama:
                self.c.execute("INSERT OR IGNORE INTO panorama VALUES(?,?,?)",
                               (iso(agora), modelo, panorama))

    def recentes(self, desde: datetime) -> list[sqlite3.Row]:
        """Notícias vistas desde então, com a opinião quando já existe."""
        return self.c.execute(
            "SELECT n.*, o.julgada_em, o.modelo, o.relevancia, o.efeito, o.ativos, o.titulo_pt, "
            "o.observacao, o.mesma_que FROM noticia n LEFT JOIN opiniao o ON o.noticia=n.id "
            "WHERE n.vista_em>=? OR o.julgada_em>=? ORDER BY n.publicada_em DESC, n.id DESC",
            (iso(desde), iso(desde))).fetchall()

    def ultimo_panorama(self) -> sqlite3.Row | None:
        return self.c.execute("SELECT * FROM panorama ORDER BY em DESC LIMIT 1").fetchone()

    def btc(self) -> dict[str, float]:
        return dict(self.c.execute("SELECT dia, retorno FROM btc").fetchall())

    def guardar_btc(self, retornos: dict[str, float]) -> None:
        with self.c:
            self.c.executemany("INSERT OR IGNORE INTO btc VALUES(?,?)", retornos.items())

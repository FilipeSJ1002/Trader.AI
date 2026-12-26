# -*- coding: utf-8 -*-
"""Baixa os RSS. Uma fonte fora do ar não atrapalha as outras."""
from __future__ import annotations

import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urlunsplit

MAXIMO_BYTES = 3_000_000
_INVISIVEL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]+")


def limpar(texto: str | None, limite: int) -> str:
    """Tira HTML e caracteres invisíveis; corta sem partir a palavra."""
    t = re.sub(r"<[^>]*>", " ", html.unescape(texto or ""))
    t = re.sub(r"\s+", " ", _INVISIVEL.sub(" ", html.unescape(t))).strip()
    return t if len(t) <= limite else t[:limite - 1].rsplit(" ", 1)[0] + "…"


def link_seguro(link: str | None, dominio: str) -> str | None:
    """Só https e só do site da própria fonte. Sem parâmetros, que mudam a cada leitura."""
    p = urlsplit((link or "").strip())
    casa = (p.hostname or "").lower()
    if p.scheme != "https" or not (casa == dominio or casa.endswith("." + dominio)):
        return None
    return urlunsplit(("https", casa, p.path, "", ""))


def ler(xml: bytes, fonte: dict, agora: datetime) -> list[dict]:
    saida = []
    for it in ET.fromstring(xml).iter("item"):
        titulo = limpar(it.findtext("title"), 300)
        link = link_seguro(it.findtext("link"), fonte["dominio"])
        try:
            quando = parsedate_to_datetime(it.findtext("pubDate"))
            quando = (quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc)
                      ).astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        if titulo and link and quando <= agora + timedelta(hours=1):
            saida.append({"fonte": fonte["nome"], "titulo": titulo, "link": link,
                          "resumo": limpar(it.findtext("description"), 400),
                          "publicada_em": min(quando, agora)})
    return saida


def baixar(url: str) -> bytes:
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; leitor-rss)"})
    with urllib.request.urlopen(pedido, timeout=20) as r:
        corpo = r.read(MAXIMO_BYTES + 1)
    if len(corpo) > MAXIMO_BYTES:
        raise ValueError("resposta grande demais")
    return corpo


def coletar(fontes: list[dict], agora: datetime, baixar=baixar) -> tuple[list[dict], dict[str, str]]:
    """Devolve as notícias e, por fonte com problema, o motivo."""
    def uma(f: dict):
        try:
            return ler(baixar(f["url"]), f, agora), None
        except Exception as e:                      # rede, XML torto: a fonte espera a próxima hora
            return [], f"{type(e).__name__}: {e}"[:150]
    with ThreadPoolExecutor(6) as ex:
        partes = list(ex.map(uma, fontes))
    return ([n for itens, _ in partes for n in itens],
            {f["nome"]: erro for f, (_, erro) in zip(fontes, partes) if erro})

"""Notícias: nada se perde, nada olha o futuro e nada chega ao robô."""
import json
import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

from noticias import __main__ as noticias, fontes, juiz, resumo
from noticias.banco import Banco, iso
from v10.mercado import Mercado

AGORA = datetime(2026, 12, 28, 15, 45, tzinfo=timezone.utc)
H = timedelta(hours=1)
FONTE = {"nome": "Decrypt", "url": "https://decrypt.co/feed", "dominio": "decrypt.co"}
REGRA = {"peso_alta": 3, "peso_media": 1, "minimo_no_dia": 3}
CFG = noticias.ler_config()


def noticia(k, quando=AGORA - H, fonte="Decrypt"):
    return {"fonte": fonte, "titulo": f"Notícia {k}", "resumo": "", "publicada_em": quando,
            "link": f"https://decrypt.co/{fonte}/{k}"}


def nota(i, relevancia="alta", efeito="positivo", mesma=None):
    return {"id": i, "relevancia": relevancia, "efeito": efeito, "ativos": ["BTC"],
            "titulo_pt": f"Título {i}", "observacao": "Motivo.", "mesma_que": mesma}


def ia(**fixo):
    def perguntar(entrada, modelo):
        perguntar.entradas.append(entrada)
        return {"avaliacoes": [{**nota(n["id"]), **fixo} for n in entrada["noticias"]],
                "panorama": "Dia calmo."}, "claude-teste"
    perguntar.entradas = []
    return perguntar


def sem_login(entrada, modelo):
    raise juiz.SemLogin("OAuth session expired")


@pytest.fixture
def pasta(tmp_path):
    (tmp_path / "painel.json").write_text('{"url":"https://x","chave":"k","registros":[]}')
    return tmp_path


def rodada(pasta, itens, agora=AGORA, perguntar=None, falhas=None):
    envios, avisos = [], []
    codigo = noticias.rodar(pasta, agora, lambda f, a: (itens, falhas or {}), perguntar or ia(),
                            lambda *a, **k: pytest.fail("não era hora de baixar preço"),
                            lambda u, c, tipo, d: envios.append((tipo, json.loads(json.dumps(d, allow_nan=False)))),
                            lambda *a: avisos.append(a))
    return codigo, envios, avisos


# ── coleta ──────────────────────────────────────────────────────────────────
def test_leitura_limpa_o_texto_e_recusa_link_de_fora():
    def item(titulo, link, quando="Mon, 28 Dec 2026 10:00:00 -0500"):
        return (f"<item><title>{titulo}</title><link>{link}</link><pubDate>{quando}</pubDate>"
                f"<description><![CDATA[<p>Um <b>resumo</b></p><script>x</script>]]></description></item>")
    x = "<rss><channel>" + "".join([
        item("Bitcoin &amp;amp; ETF\u202e", "https://decrypt.co/1/a?utm=2#x"),
        item("falso", "https://decrypt.co.golpe.com/1"), item("falso", "http://decrypt.co/1"),
        item("falso", "javascript:alert(1)"), item("sem data", "https://decrypt.co/2", "ontem"),
        item("do futuro", "https://decrypt.co/3", "Tue, 29 Dec 2026 10:00:00 GMT")]) + "</channel></rss>"
    n, = fontes.ler(x.encode(), FONTE, AGORA)
    assert (n["titulo"], n["link"]) == ("Bitcoin & ETF", "https://decrypt.co/1/a")
    assert n["publicada_em"] == datetime(2026, 12, 28, 15, 0, tzinfo=timezone.utc)
    assert "<" not in n["resumo"]


def test_fonte_fora_do_ar_nao_atrapalha_as_outras():
    bom = b"<rss><item><title>a</title><link>https://decrypt.co/1</link><pubDate>Mon, 28 Dec 2026 10:00:00 GMT</pubDate></item></rss>"
    def baixar(url):
        if "ruim" in url:
            raise OSError("caiu")
        return b"<quebrado" if "torto" in url else bom
    itens, falhas = fontes.coletar([FONTE, {**FONTE, "nome": "R", "url": "ruim"}, {**FONTE, "nome": "T", "url": "torto"}],
                                   AGORA, baixar)
    assert len(itens) == 1 and set(falhas) == {"R", "T"}


# ── banco ───────────────────────────────────────────────────────────────────
def test_vale_a_primeira_vez_que_foi_vista_e_nada_se_altera():
    b = Banco(":memory:")
    assert b.guardar([noticia(1)], AGORA) == 1
    assert b.guardar([noticia(1), {**noticia(1), "link": "https://decrypt.co/outro"}], AGORA + H) == 0
    assert b.c.execute("SELECT vista_em FROM noticia").fetchone()[0] == iso(AGORA)
    b.opinar([nota(1)], "p", "m", "r", AGORA)
    for sql in ("UPDATE noticia SET vista_em='2020'", "DELETE FROM opiniao", "UPDATE opiniao SET efeito='neutro'"):
        with pytest.raises(sqlite3.DatabaseError, match="nao se altera"):
            b.c.execute(sql)


# ── IA ──────────────────────────────────────────────────────────────────────
def test_so_entra_opiniao_inteira():
    r = {"panorama": "ok", "avaliacoes": [
        nota(5), nota(5, efeito="negativo"), nota(99), nota(6, relevancia="enorme"), nota(7, efeito="sobe"),
        {**nota(8), "observacao": " "}, {**nota(9, "nenhuma"), "observacao": "", "titulo_pt": ""},
        {**nota(10, mesma=5), "ativos": ["BTC", "BTC", "<x>"]}, nota(11, mesma=12), nota(12, mesma=700), "lixo"]}
    boas, _ = juiz.conferir(r, set(range(5, 13)), {2})
    assert [o["id"] for o in boas] == [5, 9, 10, 11, 12]
    assert boas[0]["efeito"] == "positivo"                      # a repetida não troca a primeira
    assert boas[2]["ativos"] == ["BTC"]
    assert [o["mesma_que"] for o in boas] == [None, None, 5, None, None]   # nunca aponta para a frente


@pytest.mark.parametrize("saida,erro", [
    ('{"is_error":true,"result":"Failed to authenticate: OAuth session expired"}', juiz.SemLogin),
    ('{"is_error":true,"result":"Not logged in · Please run /login"}', juiz.SemLogin),
    ('{"is_error":true,"result":"You have hit your session limit"}', juiz.IAIndisponivel),
    ('{"is_error":false,"result":"não posso"}', juiz.IAIndisponivel),
    ("", juiz.IAIndisponivel), ("[]", juiz.IAIndisponivel)])
def test_falha_da_ia_e_reconhecida(saida, erro):
    with pytest.raises(erro) as e:
        juiz.interpretar(saida)
    assert type(e.value) is erro


def test_a_ia_roda_sem_ferramentas_e_sem_as_chaves_do_robo(monkeypatch):
    monkeypatch.setenv("BINANCE_API_KEY", "segredo")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://outro")
    visto = {}
    class R:
        stdout, stderr = json.dumps({"structured_output": {"avaliacoes": []}, "modelUsage": {
            "claude-a": {"outputTokens": 1}, "claude-b": {"outputTokens": 9}}}), ""
    monkeypatch.setattr(juiz, "achar_programa", lambda: Path("claude.exe"))
    monkeypatch.setattr(juiz.subprocess, "run", lambda c, **k: visto.update(c=c, **k) or R)
    assert juiz.perguntar({"noticias": []}, "sonnet")[1] == "claude-b"
    assert "segredo" not in str(visto) and "ANTHROPIC_BASE_URL" not in visto["env"]
    c = visto["c"]
    assert c[c.index("--tools") + 1] == "" and {"--safe-mode", "--strict-mcp-config"} <= set(c)


# ── humor e placar ──────────────────────────────────────────────────────────
def test_humor_pesa_a_relevancia_e_pede_um_minimo():
    v = [nota(1), nota(2, "media", "negativo"), nota(3, "media", "neutro"), nota(4, "baixa", "negativo")]
    assert resumo.humor(v, REGRA) == pytest.approx(2 / 5)
    assert resumo.humor(v[:2] + v[3:], REGRA) is None


def test_humor_do_dia_so_usa_o_que_ja_tinha_sido_julgado_e_olha_o_btc_do_dia_seguinte():
    def o(i, hora, efeito="positivo", mesma=None):
        return {**nota(i, efeito=efeito, mesma=mesma), "julgada_em": hora, "publicada_em": "2026-12-26T10:00:00Z"}
    v = [o(1, "2026-12-26T12:00:00Z"), o(2, "2026-12-26T12:00:00Z"), o(3, "2026-12-26T23:59:59Z"),
         o(4, "2026-12-26T13:00:00Z", "negativo", mesma=1),       # o mesmo fato em outro site
         o(5, "2026-12-27T00:00:00Z", "negativo")]                # saiu dia 26, mas só foi lida no 27
    d = resumo.por_dia(v, {x["id"]: x for x in v}, REGRA,
                       {"2026-12-26": -0.5, "2026-12-27": 0.02, "2026-12-28": 0.9}, date(2026, 12, 28))
    assert [(x["dia"], x["humor"], x["btc_seguinte"], x["negativas"]) for x in d] == [
        ("2026-12-26", 1.0, 0.02, 0), ("2026-12-27", None, 0.9, 1)]
    assert resumo.placar(d) == {"dias": 1, "acertos": 1, "sempre_igual": 1}


def test_placar_compara_com_apostar_sempre_igual():
    dias = [{"humor": h, "btc_seguinte": r} for h, r in
            [(.5, .01), (.5, -.01), (-.2, -.02), (.1, .03), (0, .9), (None, .9), (.3, None)]]
    assert resumo.placar(dias) == {"dias": 4, "acertos": 3, "sempre_igual": 2}


# ── rodada inteira ──────────────────────────────────────────────────────────
def test_rodada_julga_agrupa_e_envia(pasta):
    def perguntar(e, m):
        i = [n["id"] for n in e["noticias"]]
        return {"panorama": "Resumo.", "avaliacoes": [nota(i[0]), nota(i[1], mesma=i[0]), nota(i[2], "nenhuma")]}, "m"
    codigo, envios, _ = rodada(pasta, [noticia(1, AGORA - 3 * H), noticia(1, AGORA - 2 * H, "The Block"), noticia(3)],
                               perguntar=perguntar)
    (tipo, d), = envios
    assert codigo == 0 and tipo == "noticias" and d["panorama"]["texto"] == "Resumo."
    item, = d["itens"]
    assert item["titulo"] == "Título 1" and item["tambem"][0]["fonte"] == "The Block"
    assert d["hoje"] == {"humor": None, "lidas": 3, "positivas": 1, "negativas": 0, "neutras": 0}
    assert {"id", "fonte", "link", "publicada", "titulo", "original", "relevancia", "efeito", "ativos",
            "observacao", "tambem"} == set(item)


def test_sem_ia_nada_se_perde_e_o_aviso_e_um_por_dia(pasta):
    _, envios, avisos = rodada(pasta, [noticia(1)], perguntar=sem_login)
    d = envios[0][1]
    assert d["itens"][0]["efeito"] is None and d["ia"]["login"] and len(avisos) == 1
    _, _, avisos = rodada(pasta, [], AGORA + H, sem_login)
    assert not avisos
    p = ia()
    _, envios, _ = rodada(pasta, [], AGORA + 2 * H, p)
    assert len(p.entradas) == 1 and envios[0][1]["itens"][0]["efeito"] == "positivo"
    assert envios[0][1]["ia"] == {"ok": True, "login": False, "modelo": "claude-teste", "desde": None}


def test_noticia_velha_e_guardada_mas_nao_julgada(pasta):
    p = ia()
    rodada(pasta, [noticia(1, AGORA - 60 * H)], perguntar=p)
    assert not p.entradas
    assert Banco(pasta / "noticias.db").c.execute("SELECT COUNT(*) FROM noticia").fetchone()[0] == 1


def test_respeita_o_teto_do_dia_e_as_mais_novas_primeiro(pasta):
    p, itens = ia(), [noticia(k, AGORA - timedelta(minutes=300 - k)) for k in range(200)]
    for h in range(4):
        rodada(pasta, itens, AGORA + h * H, p)
    lidas = [n["titulo"] for e in p.entradas for n in e["noticias"]]
    assert len(lidas) == len(set(lidas)) == CFG["ia"]["por_dia"]
    assert max(len(e["noticias"]) for e in p.entradas) == CFG["ia"]["por_chamada"]
    assert "Notícia 199" in lidas and "Notícia 0" not in lidas


def test_so_envia_quando_ha_novidade(pasta):
    assert len(rodada(pasta, [noticia(1)])[1]) == 1
    assert len(rodada(pasta, [noticia(1)], AGORA + H)[1]) == 0
    assert len(rodada(pasta, [noticia(2)], AGORA + 2 * H)[1]) == 1
    assert len(rodada(pasta, [], AGORA + 8 * H)[1]) == 1


def test_todas_as_fontes_fora_vira_falha_so_se_nada_saiu(pasta):
    fora = {f["nome"]: "caiu" for f in CFG["fonte"]}
    assert rodada(pasta, [], falhas=fora)[0] == 0            # avisou o painel
    assert rodada(pasta, [], AGORA + H, falhas=fora)[0] == 1


def test_preco_do_btc_so_de_dias_fechados_depois_da_primeira_opiniao():
    b, pedidos = Banco(":memory:"), []
    def baixar(ativos, agora, dias, exigir_dias):
        pedidos.append(dias)
        i = pd.date_range(agora.floor("D") - pd.Timedelta(days=dias), agora.floor("D") - pd.Timedelta(days=1))
        return Mercado(pd.DataFrame({"BTCUSDT": [100 * 1.01 ** k for k in range(len(i))]}, i), None, {})
    noticias.atualizar_btc(b, AGORA, baixar)
    b.guardar([noticia(1)], AGORA)
    b.opinar([nota(1)], "", "m", "r", AGORA)
    noticias.atualizar_btc(b, AGORA + 24 * H, baixar)
    assert not pedidos                                       # ainda não há dia seguinte fechado
    for _ in range(2):
        noticias.atualizar_btc(b, AGORA + 72 * H, baixar)
    assert len(pedidos) == 1 and {k: round(v, 6) for k, v in b.btc().items()} == {"2026-12-29": .01, "2026-12-30": .01}
    noticias.atualizar_btc(b, AGORA + 24 * 5 * H, baixar)
    assert sorted(b.btc()) == ["2026-12-29", "2026-12-30", "2026-12-31", "2027-01-01"]


def test_o_robo_nao_le_noticias():
    raiz = Path(noticias.RAIZ)
    for arq in [*raiz.glob("v10/**/*.py"), *raiz.glob("v9_congelada/**/*.py")]:
        assert not re.search(r"\bnoticias\b", arq.read_text(encoding="utf-8")), arq.name

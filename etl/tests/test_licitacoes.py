"""Licitações abertas da Câmara e do Senado (PNCP): normalização, corpo vazio e a carga que reflete o retrato de hoje."""

import json
from datetime import date

import pytest
from sqlalchemy import text

from etl.extractors import licitacoes_extractor as ext
from etl.pipelines import licitacoes_loader
from etl.utils.http_client import HttpError


def _bruta(controle="1-1-1/2026", **extra):
    return {
        "numeroControlePNCP": controle,
        "orgaoEntidade": {"cnpj": "00530352000159", "razaoSocial": "CAMARA DOS DEPUTADOS"},
        "modalidadeNome": "Pregão - Eletrônico",
        "objetoCompra": "Aquisição   de tablets. ",
        "valorTotalEstimado": 5771377.27,
        "situacaoCompraNome": "Divulgada no PNCP",
        "dataPublicacaoPncp": "2026-10-22T04:00:54",
        "dataAberturaProposta": "2026-11-05T08:00:00",
        "dataEncerramentoProposta": "2026-11-17T10:00:00",
        "linkSistemaOrigem": "https://comprasnet.example/compra",
        **extra,
    }


def test_licitacao_normalizada_com_fuso_e_objeto_sem_espacos_repetidos():
    item = ext.licitacao("CAMARA", _bruta())
    assert item["objeto"] == "Aquisição de tablets." and item["valor_estimado"] == 5771377.27
    assert item["encerramento_propostas"] == "2026-11-17T10:00:00-03:00" and item["publicada_em"] == "2026-10-22"
    assert item["url_origem"] == "https://comprasnet.example/compra"


@pytest.mark.parametrize("valor", [0, 0.0, None, "x"])
def test_valor_estimado_zero_ou_invalido_e_nao_divulgado_nunca_zero(valor):
    assert ext.licitacao("CAMARA", _bruta(valorTotalEstimado=valor))["valor_estimado"] is None


@pytest.mark.parametrize("campos", [{"numeroControlePNCP": None}, {"objetoCompra": "  "}, {"orgaoEntidade": {}}])
def test_registro_sem_controle_objeto_ou_orgao_e_ignorado(campos):
    assert ext.licitacao("CAMARA", _bruta(**campos)) is None


class _Http:
    def __init__(self, por_cnpj):
        self.por_cnpj, self.pedidos = por_cnpj, []

    def get_bytes(self, url, **_):
        self.pedidos.append(url)
        for cnpj, resposta in self.por_cnpj.items():
            if cnpj in url:
                if isinstance(resposta, HttpError):
                    raise resposta
                return resposta if isinstance(resposta, bytes) else json.dumps(resposta).encode()
        raise AssertionError(url)


def test_paginas_sao_percorridas_e_corpo_vazio_ou_204_e_nenhuma_compra_aberta():
    pagina1 = {"data": [_bruta("a")], "paginasRestantes": 1}
    pagina2 = {"data": [_bruta("b")], "paginasRestantes": 0}

    class Paginado(_Http):
        def get_bytes(self, url, **kw):
            return json.dumps(pagina1 if "pagina=1" in url else pagina2).encode() if "00530352000159" in url else b""

    resultado = ext.LicitacoesExtractor(http=Paginado({})).run(hoje=date(2026, 11, 12))
    assert resultado["falhas"] == []
    assert [i["numero_controle_pncp"] for i in resultado["licitacoes_por_casa"]["CAMARA"]] == ["a", "b"]
    assert resultado["licitacoes_por_casa"]["SENADO"] == []  # corpo vazio

    http = _Http(
        {"00530352000159": {"data": [], "paginasRestantes": 0}, "00530493000171": HttpError("u", 204, "sem conteúdo")}
    )
    assert ext.LicitacoesExtractor(http=http).run(hoje=date(2026, 11, 12))["licitacoes_por_casa"]["SENADO"] == []


def test_falha_de_uma_casa_e_registrada_sem_derrubar_a_outra():
    http = _Http({"00530352000159": HttpError("u", 503, "fora do ar"), "00530493000171": b""})
    resultado = ext.LicitacoesExtractor(http=http).run(hoje=date(2026, 11, 12))
    assert resultado["falhas"] == ["CAMARA"] and resultado["licitacoes_por_casa"] == {"SENADO": []}


@pytest.fixture()
def limpa(pg_engine):
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE leg.licitacao RESTART IDENTITY"))
    yield
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE leg.licitacao RESTART IDENTITY"))


def _numeros(engine):
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT casa, numero_controle_pncp, valor_estimado FROM leg.licitacao ORDER BY 1, 2")
        ).all()


def test_carga_atualiza_remove_as_que_sairam_e_deixa_a_casa_que_falhou_intacta(pg_engine, limpa):
    a, b = ext.licitacao("CAMARA", _bruta("a")), ext.licitacao("CAMARA", _bruta("b", valorTotalEstimado=0))
    s = ext.licitacao("SENADO", _bruta("s"))
    licitacoes_loader.carregar(pg_engine, {"licitacoes_por_casa": {"CAMARA": [a, b], "SENADO": [s]}, "falhas": []})
    assert _numeros(pg_engine)[1][2] is None  # a "b" não divulga valor: NULL, não zero
    # a "b" deixou de estar aberta; a Câmara muda, o Senado falhou desta vez e continua como estava
    a2 = {**a, "objeto": "novo objeto"}
    contagem = licitacoes_loader.carregar(pg_engine, {"licitacoes_por_casa": {"CAMARA": [a2]}, "falhas": ["SENADO"]})
    assert contagem["removidas"] == 1
    assert [(c, n) for c, n, _ in _numeros(pg_engine)] == [("CAMARA", "a"), ("SENADO", "s")]


def test_casa_sem_nenhuma_compra_aberta_esvazia_a_lista_dela(pg_engine, limpa):
    s = ext.licitacao("SENADO", _bruta("s"))
    licitacoes_loader.carregar(pg_engine, {"licitacoes_por_casa": {"SENADO": [s]}, "falhas": []})
    licitacoes_loader.carregar(pg_engine, {"licitacoes_por_casa": {"SENADO": []}, "falhas": []})
    assert _numeros(pg_engine) == []  # o PNCP respondeu sem conteúdo: resultado válido, não falha

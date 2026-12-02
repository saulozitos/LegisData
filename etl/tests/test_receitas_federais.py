"""Receitas realizadas da União: soma por mês/origem, ano que falha e a carga que troca só os anos lidos."""

import io
import zipfile
from datetime import date

import pandas as pd
import pytest
from sqlalchemy import text

from etl.extractors import receitas_federais_extractor as ext
from etl.pipelines import receitas_federais_loader as loader
from etl.utils.http_client import HttpError


def _bloco(linhas):
    return pd.DataFrame(
        linhas, columns=["ORIGEM RECEITA", "ESPÉCIE RECEITA", "VALOR REALIZADO", "DATA LANÇAMENTO"], dtype=str
    )


def test_soma_por_mes_origem_e_especie_ignorando_linha_sem_data_valor_ou_de_outro_ano():
    blocos = [
        _bloco([
            ["Impostos", "Imposto de Renda", "1.000,50", "05/01/2026"],
            ["Impostos", "Imposto de Renda", "499,50", "20/01/2026"],
            ["Impostos", "Imposto de Renda", "10,00", "01/02/2026"],
            ["Impostos", "Imposto de Renda", "", "01/02/2026"],  # sem valor: fora, nunca zero
            ["Impostos", "Imposto de Renda", "7,00", "sem data"],
            ["Impostos", "Imposto de Renda", "9,00", "31/12/2025"],  # outro ano
            ["Contribuições", "COFINS", "-50,00", "15/01/2026"],  # estorno entra com o sinal
        ]),
        _bloco([["Impostos", "Imposto  de   Renda", "1,00", "02/02/2026"]]),  # espaços repetidos viram um
    ]  # fmt: skip
    soma = ext.somar_blocos(blocos, 2026)
    assert soma[(1, "Impostos", "Imposto de Renda")] == 1500.0
    assert soma[(2, "Impostos", "Imposto de Renda")] == 11.0
    assert soma[(1, "Contribuições", "COFINS")] == -50.0
    assert len(soma) == 3


def _zip(csv: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("2026_Receitas.csv", csv.encode("latin-1"))
    return buf.getvalue()


CSV = (
    '"ORIGEM RECEITA";"ESPÉCIE RECEITA";"VALOR REALIZADO";"DATA LANÇAMENTO";"OUTRA"\n'
    '"Impostos";"Imposto de Renda";"1.000,00";"05/01/2026";"x"\n'
    '"Contribuições";"COFINS";"500,00";"06/02/2026";"x"\n'
)


class _Http:
    def __init__(self, por_ano):
        self.por_ano = por_ano

    def get_bytes(self, url, **_):
        ano = int(url.rsplit("/", 1)[1])
        resposta = self.por_ano[ano]
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


def test_extrator_le_o_zip_e_marca_o_ano_que_falha_ou_volta_vazio():
    http = _Http({2025: HttpError("u", 503, "fora"), 2026: _zip(CSV)})
    resultado = ext.ReceitasFederaisExtractor(http=http).run(hoje=date(2026, 11, 12), primeiro_ano=2025)
    assert resultado["falhas"] == [2025]
    assert [(r["mes"], r["origem"], r["valor_realizado"]) for r in resultado["linhas"]] == [
        (1, "Impostos", 1000.0),
        (2, "Contribuições", 500.0),
    ]
    vazio = ext.ReceitasFederaisExtractor(
        http=_Http({2026: _zip('"ORIGEM RECEITA";"ESPÉCIE RECEITA";"VALOR REALIZADO";"DATA LANÇAMENTO"\n')})
    )
    assert vazio.run(hoje=date(2026, 11, 12), primeiro_ano=2026)["falhas"] == [2026]  # sem lançamento: falha, não zero


@pytest.fixture()
def limpa(pg_engine):
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE eco.receita_federal_mensal"))
    yield
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE eco.receita_federal_mensal"))


def _linha(ano, mes, valor, origem="Impostos"):
    return {"ano": ano, "mes": mes, "origem": origem, "especie": "e", "valor_realizado": valor}


def _estado(engine):
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT ano, mes, valor_realizado FROM eco.receita_federal_mensal ORDER BY 1, 2")
        ).all()


def test_carga_troca_so_os_anos_lidos_e_nao_apaga_com_extracao_vazia(pg_engine, limpa):
    loader.carregar(pg_engine, {"linhas": [_linha(2025, 1, 10.0), _linha(2026, 1, 20.0)], "falhas": []})
    # 2025 falhou desta vez (não veio nas linhas) e fica; 2026 é refeito
    contagem = loader.carregar(pg_engine, {"linhas": [_linha(2026, 1, 25.0), _linha(2026, 2, 5.0)], "falhas": [2025]})
    assert contagem == {"anos": 1, "linhas": 2}
    assert [(a, m, float(v)) for a, m, v in _estado(pg_engine)] == [(2025, 1, 10.0), (2026, 1, 25.0), (2026, 2, 5.0)]
    assert loader.carregar(pg_engine, {"linhas": [], "falhas": [2025, 2026]}) == {"anos": 0, "linhas": 0}
    assert len(_estado(pg_engine)) == 3

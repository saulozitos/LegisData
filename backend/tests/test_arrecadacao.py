"""Impostômetro: soma só tributos e contribuições como arrecadação e mantém dívida nova à parte."""

from datetime import date

import pytest
from app.services import arrecadacao_service
from sqlalchemy import text

URL = "/api/v1/economic/arrecadacao"
IMPOSTOS = "Impostos, Taxas e Contribuições de Melhoria"


def _inserir(db, ano, mes, origem, valor):
    db.execute(
        text(
            "INSERT INTO eco.receita_federal_mensal (ano, mes, origem, especie, valor_realizado) "
            "VALUES (:a, :m, :o, 'e', :v)"
        ),
        {"a": ano, "m": mes, "o": origem, "v": valor},
    )


@pytest.fixture(autouse=True)
def _limpa(db):
    db.execute(text("TRUNCATE eco.receita_federal_mensal"))
    db.commit()
    yield
    db.execute(text("TRUNCATE eco.receita_federal_mensal"))
    db.commit()


def test_sem_nenhuma_receita_a_resposta_e_404_e_nao_zero(client):
    assert client.get(URL).status_code == 404


def test_arrecadacao_soma_so_tributos_e_contribuicoes_e_separa_a_divida_nova(client, db):
    _inserir(db, 2026, 1, IMPOSTOS, 100.0)
    _inserir(db, 2026, 1, "Contribuições", 50.0)
    _inserir(db, 2026, 1, "Operações de Crédito", 1000.0)
    _inserir(db, 2026, 2, IMPOSTOS, 70.0)
    _inserir(db, 2026, 2, "Receita Patrimonial", 5.0)
    _inserir(db, 2025, 12, IMPOSTOS, 999.0)  # outro ano
    db.commit()
    corpo = client.get(URL, params={"ano": 2026}).json()
    assert corpo["arrecadacao_total"] == 220.0
    assert corpo["por_mes"] == [
        {"mes": 1, "arrecadacao": 150.0, "financeiras": 1000.0, "outras": 0.0},
        {"mes": 2, "arrecadacao": 70.0, "financeiras": 0.0, "outras": 5.0},
    ]
    grupos = {g["grupo"]: g["valor"] for g in corpo["por_grupo"]}
    assert grupos == {"TRIBUTARIA": 220.0, "FINANCEIRA": 1000.0, "OUTRAS": 5.0}
    assert corpo["por_origem"][0]["origem"] == "Operações de Crédito"  # ordenado por valor, com o grupo à vista
    assert corpo["anos_disponiveis"] == [2026, 2025] and corpo["ultimo_mes_com_dado"] == 2


def test_padrao_e_o_ano_mais_recente_e_ano_sem_dado_e_404(client, db):
    _inserir(db, 2025, 1, IMPOSTOS, 10.0)
    _inserir(db, 2026, 1, IMPOSTOS, 20.0)
    db.commit()
    assert client.get(URL).json()["ano"] == 2026
    resposta = client.get(URL, params={"ano": 2019})
    assert resposta.status_code == 404 and "2019" in resposta.json()["detail"]


def test_origem_desconhecida_conta_como_outras_nunca_como_arrecadacao(client, db):
    _inserir(db, 2026, 1, "Origem Nova", 500.0)
    _inserir(db, 2026, 1, IMPOSTOS, 1.0)
    db.commit()
    corpo = client.get(URL).json()
    assert corpo["arrecadacao_total"] == 1.0
    assert {g["grupo"]: g["valor"] for g in corpo["por_grupo"]}["OUTRAS"] == 500.0


def test_media_por_segundo_usa_os_dias_decorridos_no_ano_corrente_e_o_ano_inteiro_nos_fechados(db):
    _inserir(db, 2026, 1, IMPOSTOS, 86400.0 * 10)
    _inserir(db, 2025, 1, IMPOSTOS, 86400.0 * 365)
    db.commit()
    corrente = arrecadacao_service.arrecadacao_do_ano(db, 2026, hoje=date(2026, 1, 10))
    assert corrente["por_segundo"] == 1.0  # 10 dias decorridos
    fechado = arrecadacao_service.arrecadacao_do_ano(db, 2025, hoje=date(2026, 1, 10))
    assert fechado["por_segundo"] == 1.0  # 365 dias

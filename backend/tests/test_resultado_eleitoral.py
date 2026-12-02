"""Resultado das candidaturas no dossiê: votos, situação e "eleito, aguardando posse"."""

from datetime import date

import pytest
from app.services import resultado_eleitoral_service as svc
from sqlalchemy import text


@pytest.fixture()
def pessoa(db):
    pid = db.execute(
        text("INSERT INTO core.pessoa (nome_exibicao) VALUES ('Candidata Teste') RETURNING id")
    ).scalar_one()
    db.commit()
    yield pid
    db.execute(text("DELETE FROM core.pessoa WHERE id = :p"), {"p": pid})
    db.commit()


def _resultado(db, pessoa, ano, cargo, situacao, votos, turno=1, uf="MG"):
    db.execute(
        text(
            "INSERT INTO core.resultado_eleitoral (pessoa_id, ano_eleicao, cargo, uf, situacao, votos, turno) "
            "VALUES (:p, :a, :c, :u, :s, :v, :t)"
        ),
        {"p": pessoa, "a": ano, "c": cargo, "u": uf, "s": situacao, "v": votos, "t": turno},
    )
    db.commit()


def test_eleito_em_2026_aguarda_a_posse_de_fevereiro_de_2027_e_depois_nao_mais(db, pessoa):
    _resultado(db, pessoa, 2026, "DEPUTADO_FEDERAL", "ELEITO POR QP", 3119318)
    _resultado(db, pessoa, 2022, "DEPUTADO_FEDERAL", "ELEITO POR QP", 1000)
    antes = svc.resultados_da_pessoa(db, [pessoa], hoje=date(2026, 11, 12))
    assert [(r["ano_eleicao"], r["aguardando_posse"], r["posse_prevista"]) for r in antes] == [
        (2026, True, "2027-02-01"),
        (2022, False, "2023-02-01"),
    ]
    assert antes[0]["votos"] == 3119318 and antes[0]["eleito"] is True
    depois = svc.resultados_da_pessoa(db, [pessoa], hoje=date(2027, 2, 1))
    assert depois[0]["aguardando_posse"] is False  # no dia da posse já não está aguardando


def test_governador_toma_posse_em_janeiro_e_nao_eleito_nunca_aguarda_posse(db, pessoa):
    _resultado(db, pessoa, 2026, "GOVERNADOR", "NÃO ELEITO", 139108, turno=2, uf="AC")
    r = svc.resultados_da_pessoa(db, [pessoa], hoje=date(2026, 11, 12))[0]
    assert (r["eleito"], r["aguardando_posse"], r["posse_prevista"], r["turno"]) == (False, False, "2027-01-01", 2)


def test_votos_nao_publicados_ficam_vazios_nunca_zero_e_sem_pessoa_a_lista_e_vazia(db, pessoa):
    _resultado(db, pessoa, 2026, "SENADOR", "ELEITO", None)
    assert svc.resultados_da_pessoa(db, [pessoa], hoje=date(2026, 11, 12))[0]["votos"] is None
    assert svc.resultados_da_pessoa(db, []) == []

"""Agenda e pauta do Plenário: período, Casa, ordem e o vínculo do item com a proposição da base."""

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text

URL = "/api/v1/agenda/plenario"
BRT = timezone(timedelta(hours=-3))
HOJE = date(2026, 11, 12)


def _sessao(db, casa, id_, dia, hora=14, itens=(), **extra):
    colunas = {
        "casa": casa, "id_externo": id_, "inicio": datetime(dia.year, dia.month, dia.day, hora, 0, tzinfo=BRT),
        "situacao": "Agendada", "tipo": "Sessão Deliberativa", "descricao": "d", "local_sessao": "Plenário", **extra,
    }  # fmt: skip
    sid = db.execute(
        text(
            "INSERT INTO leg.sessao_plenario (casa, id_externo, inicio, situacao, tipo, descricao, local_sessao, pauta_confirmada) "
            "VALUES (:casa, :id_externo, :inicio, :situacao, :tipo, :descricao, :local_sessao, :pauta_confirmada) RETURNING id"
        ),
        {"pauta_confirmada": None, **colunas},
    ).scalar_one()
    for ordem, (titulo, sigla, numero, ano) in enumerate(itens, start=1):
        db.execute(
            text(
                "INSERT INTO leg.item_pauta_plenario (sessao_id, ordem, titulo, tipo_sigla, numero, ano) "
                "VALUES (:s, :o, :t, :sg, :n, :a)"
            ),
            {"s": sid, "o": ordem, "t": titulo, "sg": sigla, "n": numero, "a": ano},
        )
    return sid


@pytest.fixture(autouse=True)
def _limpa(db):
    db.execute(text("TRUNCATE leg.sessao_plenario RESTART IDENTITY CASCADE"))
    db.commit()
    yield
    db.execute(text("TRUNCATE leg.sessao_plenario RESTART IDENTITY CASCADE"))
    db.commit()


def _consulta(client, monkeypatch, **params):
    from app.services import agenda_service

    monkeypatch.setattr(agenda_service, "_hoje", lambda: HOJE)
    return client.get(URL, params=params)


def test_padrao_cobre_uma_semana_atras_e_quatro_a_frente_em_ordem_de_horario(client, db, monkeypatch):
    _sessao(db, "SENADO", "s1", HOJE + timedelta(days=1), hora=16)
    _sessao(db, "CAMARA", "c1", HOJE + timedelta(days=1), hora=9)
    _sessao(db, "CAMARA", "velha", HOJE - timedelta(days=8))  # fora da janela padrão
    _sessao(db, "CAMARA", "longe", HOJE + timedelta(days=29))
    _sessao(db, "CAMARA", "ontem", HOJE - timedelta(days=1))
    db.commit()
    corpo = _consulta(client, monkeypatch).json()
    assert [s["id"] for s in corpo["sessoes"]] and [(s["casa"], s["descricao"]) for s in corpo["sessoes"]] == [
        ("CAMARA", "d"),
        ("CAMARA", "d"),
        ("SENADO", "d"),
    ]
    assert (corpo["inicio"], corpo["fim"]) == ("2026-11-05", "2026-12-10")
    horarios = [s["inicio"] for s in corpo["sessoes"]]
    assert horarios == sorted(horarios) and horarios[0].endswith("-03:00")


def test_filtra_por_casa_e_recusa_casa_invalida(client, db, monkeypatch):
    _sessao(db, "CAMARA", "c1", HOJE)
    _sessao(db, "SENADO", "s1", HOJE)
    db.commit()
    assert [s["casa"] for s in _consulta(client, monkeypatch, casa="senado").json()["sessoes"]] == ["SENADO"]
    assert len(_consulta(client, monkeypatch, casa="ALL").json()["sessoes"]) == 2
    assert _consulta(client, monkeypatch, casa="CONGRESSO").status_code == 422


def test_item_da_pauta_aponta_para_a_proposicao_da_base_quando_a_numeracao_existe(client, db, monkeypatch):
    uid = db.execute(
        text(
            "INSERT INTO leg.proposicao (id_camara, tipo_codigo, numero, ano, titulo, data_apresentacao, status_codigo, fonte_id) "
            "VALUES (990001, 'PL', 4321, 2025, 'PL 4321/2025', '2025-03-01', 'SEM_INFORMACAO', "
            "(SELECT id FROM etl.fonte WHERE codigo = 'CAMARA_API')) RETURNING uid::text"
        )
    ).scalar_one()
    _sessao(
        db,
        "CAMARA",
        "c1",
        HOJE,
        itens=[("PL 4321/2025", "PL", 4321, 2025), ("PL 999/2030", "PL", 999, 2030), ("Sem número", None, None, None)],
    )
    db.commit()
    try:
        itens = _consulta(client, monkeypatch).json()["sessoes"][0]["itens"]
        assert [i["proposicao_id"] for i in itens] == [uid, None, None]
        assert [i["ordem"] for i in itens] == [1, 2, 3]
    finally:
        db.execute(text("DELETE FROM leg.proposicao WHERE id_camara = 990001"))
        db.commit()


def test_periodo_invertido_ou_grande_demais_e_recusado(client, monkeypatch):
    assert _consulta(client, monkeypatch, de="2026-12-01", ate="2026-11-01").status_code == 422
    resposta = _consulta(client, monkeypatch, de="2026-01-01", ate="2026-12-31")
    assert resposta.status_code == 422 and "92 dias" in resposta.json()["detail"]
    assert _consulta(client, monkeypatch, de="2026-11-01", ate="2026-11-30").status_code == 200


def test_sem_sessoes_devolve_lista_vazia_e_nao_inventa_atualizacao(client, monkeypatch):
    corpo = _consulta(client, monkeypatch).json()
    assert corpo["sessoes"] == [] and corpo["atualizado_em"] is None
    assert "podem mudar até a hora da sessão" in corpo["aviso"]


def _licitacao(db, casa, controle, encerra_em_dias, valor=None):
    db.execute(
        text(
            "INSERT INTO leg.licitacao (numero_controle_pncp, casa, orgao_cnpj, orgao_nome, objeto, valor_estimado, encerramento_propostas) "
            "VALUES (:c, :casa, '1', 'Órgão', 'Objeto', :v, :e)"
        ),
        {
            "c": controle,
            "casa": casa,
            "v": valor,
            "e": datetime(2026, 11, 12, 10, 0, tzinfo=BRT) + timedelta(days=encerra_em_dias),
        },
    )


@pytest.fixture()
def _limpa_licitacoes(db):
    db.execute(text("TRUNCATE leg.licitacao RESTART IDENTITY"))
    db.commit()
    yield
    db.execute(text("TRUNCATE leg.licitacao RESTART IDENTITY"))
    db.commit()


def test_licitacoes_vem_com_as_que_encerram_primeiro_e_valor_ausente_nunca_zero(client, db, _limpa_licitacoes):
    _licitacao(db, "CAMARA", "tarde", 10, valor=100.5)
    _licitacao(db, "SENADO", "cedo", 1)
    db.commit()
    corpo = client.get(f"{URL.replace('plenario', 'licitacoes')}").json()
    assert [i["numero_controle_pncp"] for i in corpo["licitacoes"]] == ["cedo", "tarde"]
    assert [i["valor_estimado"] for i in corpo["licitacoes"]] == [None, 100.5]
    assert corpo["licitacoes"][0]["encerramento_propostas"].endswith("-03:00") and corpo["atualizado_em"]


def test_licitacoes_filtra_por_casa_e_recusa_invalida(client, db, _limpa_licitacoes):
    _licitacao(db, "CAMARA", "a", 1)
    _licitacao(db, "SENADO", "b", 2)
    db.commit()
    url = URL.replace("plenario", "licitacoes")
    assert [i["casa"] for i in client.get(url, params={"casa": "camara"}).json()["licitacoes"]] == ["CAMARA"]
    assert client.get(url, params={"casa": "XYZ"}).status_code == 422


def test_sem_licitacoes_a_lista_e_vazia_e_sem_data_de_atualizacao(client, _limpa_licitacoes):
    corpo = client.get(URL.replace("plenario", "licitacoes")).json()
    assert corpo["licitacoes"] == [] and corpo["atualizado_em"] is None

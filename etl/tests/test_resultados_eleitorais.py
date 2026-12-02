"""Resultado das candidaturas: situação do último turno, votos somados e carga ligada ao cadastro."""

import json

import pandas as pd
import pytest
from sqlalchemy import text

from etl.extractors import tse_resultados_extractor as ext
from etl.pipelines import resultados_eleitorais_loader as loader


def _cand(linhas):
    return pd.DataFrame(linhas, columns=["SQ_CANDIDATO", "NR_TURNO", "DS_SIT_TOT_TURNO"], dtype=str)


def _votos(linhas):
    return pd.DataFrame(linhas, columns=["SQ_CANDIDATO", "NR_TURNO", "QT_VOTOS_NOMINAIS"], dtype=str)


def test_situacao_vale_a_do_ultimo_turno_que_o_candidato_disputou():
    finais = ext.situacoes_finais([_cand([["1", "1", "2º TURNO"], ["1", "2", "ELEITO"], ["2", "1", "NÃO  ELEITO"]])])
    assert finais == {"1": (2, "ELEITO"), "2": (1, "NÃO ELEITO")}


def test_votos_somam_municipios_e_zonas_por_turno_e_ignoram_valor_invalido():
    soma = ext.somar_votos([
        _votos([["1", "1", "100"], ["1", "1", "50"], ["1", "2", "70"], ["2", "1", "x"], ["2", "1", "-5"]]),
        _votos([["1", "1", "5"]]),
    ])  # fmt: skip
    assert soma == {("1", 1): 155, ("1", 2): 70}


@pytest.fixture()
def limpa(pg_engine):
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE core.resultado_eleitoral"))
        conn.execute(text("DELETE FROM core.pessoa WHERE nome_exibicao LIKE 'Resultado %'"))
    yield
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE core.resultado_eleitoral"))
        conn.execute(text("DELETE FROM core.pessoa WHERE nome_exibicao LIKE 'Resultado %'"))


def _pessoa(engine, nome, camara_id):
    with engine.begin() as conn:
        pid = conn.execute(
            text("INSERT INTO core.pessoa (nome_exibicao) VALUES (:n) RETURNING id"), {"n": nome}
        ).scalar()
        conn.execute(
            text(
                "INSERT INTO core.pessoa_identificador (pessoa_id, fonte_id, tipo, valor) VALUES (:p, "
                "(SELECT id FROM etl.fonte WHERE codigo = 'CAMARA_API'), 'CAMARA_ID', :v)"
            ),
            {"p": pid, "v": str(camara_id)},
        )
    return pid


def _item(camara_id, ano=2026, **extra):
    return {
        "nome_civil": "X", "nome_eleitoral": "X", "camara_id": camara_id, "senado_id": None, "ano_eleicao": ano,
        "cargo": "DEPUTADO_FEDERAL", "uf": "MG", "situacao": "ELEITO POR QP", "turno": 1, "votos": 3119318, **extra,
    }  # fmt: skip


def _gravar(pasta, itens):
    (pasta / loader.ARQUIVO).write_text(json.dumps(itens), encoding="utf-8")


def _estado(engine):
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT p.nome_exibicao, r.ano_eleicao, r.cargo, r.situacao, r.votos FROM core.resultado_eleitoral r "
                 "JOIN core.pessoa p ON p.id = r.pessoa_id ORDER BY 1, 2, 3")
        ).all()  # fmt: skip


def test_carga_liga_pelo_identificador_oficial_e_conta_quem_nao_se_liga(pg_engine, limpa, tmp_path):
    _pessoa(pg_engine, "Resultado Ana", 910001)
    _gravar(tmp_path, [_item(910001), _item(999999), "lixo", _item(910001, uf="X")])
    contagem = loader.carregar(pg_engine, tmp_path)
    assert contagem == {"anos": 1, "linhas": 1, "sem_pessoa": 1, "invalidos": 2}
    assert _estado(pg_engine) == [("Resultado Ana", 2026, "DEPUTADO_FEDERAL", "ELEITO POR QP", 3119318)]


def test_carga_troca_so_os_anos_do_arquivo_e_arquivo_vazio_ou_ausente_nao_apaga(pg_engine, limpa, tmp_path):
    _pessoa(pg_engine, "Resultado Ana", 910001)
    _gravar(tmp_path, [_item(910001, ano=2022, situacao="ELEITO", votos=10), _item(910001)])
    loader.carregar(pg_engine, tmp_path)
    _gravar(
        tmp_path, [_item(910001, situacao="ELEITO POR MEDIA", votos=None)]
    )  # só 2026 de novo, agora sem votos publicados
    loader.carregar(pg_engine, tmp_path)
    assert _estado(pg_engine) == [
        ("Resultado Ana", 2022, "DEPUTADO_FEDERAL", "ELEITO", 10),
        ("Resultado Ana", 2026, "DEPUTADO_FEDERAL", "ELEITO POR MEDIA", None),  # sem votos fica vazio, nunca zero
    ]
    _gravar(tmp_path, [])
    assert loader.carregar(pg_engine, tmp_path)["linhas"] == 0
    assert loader.carregar(pg_engine, tmp_path / "inexistente")["linhas"] == 0
    assert len(_estado(pg_engine)) == 2


def test_duas_candidaturas_ao_mesmo_cargo_ficam_com_a_de_mais_votos(pg_engine, limpa, tmp_path):
    _pessoa(pg_engine, "Resultado Ana", 910001)
    _gravar(tmp_path, [_item(910001, votos=5, situacao="NÃO ELEITO"), _item(910001, votos=50)])
    loader.carregar(pg_engine, tmp_path)
    assert _estado(pg_engine) == [("Resultado Ana", 2026, "DEPUTADO_FEDERAL", "ELEITO POR QP", 50)]

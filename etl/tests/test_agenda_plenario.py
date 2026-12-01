"""Agenda e pauta do Plenário: leitura das duas fontes e carga que troca a janela sem apagar por falha da fonte."""

from datetime import date

import pytest
from sqlalchemy import text

from etl.extractors import agenda_plenario_extractor as ext
from etl.pipelines import agenda_loader


def _evento(id_, inicio, plen=True, **extra):
    return {
        "id": id_,
        "dataHoraInicio": inicio,
        "dataHoraFim": None,
        "situacao": "Encerrada",
        "descricaoTipo": "Sessão Deliberativa",
        "descricao": "Sessão Deliberativa Extraordinária",
        "localCamara": {"nome": "Plenário da Câmara dos Deputados"},
        "urlRegistro": "https://youtu.be/x",
        "orgaos": [{"sigla": "PLEN" if plen else "CCJC"}],
        **extra,
    }


def test_sessao_da_camara_traz_a_pauta_com_numeracao_e_ementa():
    pauta = [
        {"ordem": 1, "topico": "Requerimentos", "regime": "Urgência", "titulo": "REQ 2965/2026",
         "proposicao_": {"ementa": "Requer urgência   para o PL 479."}},
        {"ordem": 2, "titulo": "Matéria sem número", "proposicao_": None},
        {"ordem": 3, "titulo": "   "},  # sem título não é item
    ]  # fmt: skip
    sessao = ext.sessao_da_camara(_evento(7, "2026-11-11T14:39"), pauta)
    assert sessao["inicio"] == "2026-11-11T14:39:00-03:00" and sessao["casa"] == "CAMARA"
    assert [i["titulo"] for i in sessao["itens"]] == ["REQ 2965/2026", "Matéria sem número"]
    primeiro = sessao["itens"][0]
    assert (primeiro["tipo_sigla"], primeiro["numero"], primeiro["ano"]) == ("REQ", 2965, 2026)
    assert primeiro["ementa"] == "Requer urgência para o PL 479."  # espaços repetidos viram um
    assert sessao["itens"][1]["numero"] is None
    assert sessao["pauta_confirmada"] is True


def test_sessao_da_camara_sem_pauta_nao_inventa_itens_nem_confirmacao():
    sessao = ext.sessao_da_camara(_evento(8, "2026-11-12T10:00"), [])
    assert sessao["itens"] == [] and sessao["pauta_confirmada"] is None


@pytest.mark.parametrize(
    "evento", [{"dataHoraInicio": "2026-11-11T14:39"}, {"id": 1}, {"id": 1, "dataHoraInicio": "ontem"}]
)
def test_evento_sem_id_ou_sem_data_valida_e_ignorado(evento):
    assert ext.sessao_da_camara(evento, []) is None


def test_sessao_do_senado_le_materias_e_a_confirmacao_da_pauta():
    bruta = {
        "Data": "2026-11-03", "Hora": "14:00", "CodigoSessao": "594169", "NumeroSessao": "139ª SESSÃO ",
        "TipoSessao": "SESSÃO DELIBERATIVA ORDINÁRIA ", "LocalSessao": "Plenário do Senado Federal",
        "SituacaoSessao": "Encerrada", "PautaConfirmada": "Sim",
        "Materias": {"Materia": [
            {"DescricaoIdentificacaoMateria": "RQS 729/2026", "Ementa": "Solicita sessão especial."},
            {"Identificacao": "PEC 18/2025\n"},
        ]},
    }  # fmt: skip
    sessao = ext.sessao_do_senado(bruta)
    assert sessao["id_externo"] == "594169" and sessao["tipo"] == "SESSÃO DELIBERATIVA ORDINÁRIA"
    assert sessao["pauta_confirmada"] is True and sessao["inicio"] == "2026-11-03T14:00:00-03:00"
    assert [(i["tipo_sigla"], i["numero"]) for i in sessao["itens"]] == [("RQS", 729), ("PEC", 18)]
    unica = ext.sessao_do_senado({**bruta, "Materias": {"Materia": {"DescricaoIdentificacaoMateria": "PL 1/2026"}}})
    assert len(unica["itens"]) == 1  # a fonte devolve objeto (não lista) quando há uma matéria só
    assert ext.sessao_do_senado({**bruta, "PautaConfirmada": "Não"})["pauta_confirmada"] is False
    assert ext.sessao_do_senado({"Data": "2026-11-03"}) is None


class _Http:
    def __init__(self, respostas):
        self.respostas, self.pedidos = respostas, []

    def get_json(self, url, **_):
        self.pedidos.append(url)
        for trecho, resposta in self.respostas.items():
            if trecho in url:
                return resposta
        raise AssertionError(f"url inesperada: {url}")


def test_a_camara_so_conta_sessoes_do_plenario_e_o_senado_so_as_do_senado_dentro_da_janela():
    http = _Http({
        "/eventos?": {"dados": [_evento(1, "2026-11-10T14:00"), _evento(2, "2026-11-10T09:00", plen=False)]},
        "/eventos/1/pauta": {"dados": [{"ordem": 1, "titulo": "PL 1/2026"}]},
        "plenario/agenda/mes/20261101": {"AgendaPlenario": {"Sessoes": {"Sessao": [
            {"Data": "2026-11-12", "Hora": "14:00", "CodigoSessao": "1", "Casa": "SF"},
            {"Data": "2026-11-12", "Hora": "10:00", "CodigoSessao": "2", "Casa": "CN"},
            {"Data": "2027-03-01", "Hora": "10:00", "CodigoSessao": "3", "Casa": "SF"},
        ]}}},
        "plenario/agenda/mes/": {"AgendaPlenario": {"Sessoes": {"Sessao": []}}},
    })  # fmt: skip
    resultado = ext.AgendaPlenarioExtractor(http=http).run(hoje=date(2026, 11, 12))
    assert resultado["falhas"] == []
    assert [s["id_externo"] for s in resultado["sessoes_por_casa"]["CAMARA"]] == ["1"]  # a 2 é de comissão
    assert [s["id_externo"] for s in resultado["sessoes_por_casa"]["SENADO"]] == [
        "1"
    ]  # CN e fora da janela ficam de fora
    assert not any("/eventos/2/pauta" in u for u in http.pedidos)


def test_falha_numa_casa_e_registrada_sem_derrubar_a_outra():
    from etl.utils.http_client import HttpError

    class Quebra(_Http):
        def get_json(self, url, **_):
            if "dadosabertos.camara" in url:
                raise HttpError(url, 503, "fora do ar")
            return super().get_json(url)

    http = Quebra({"plenario/agenda/mes/": {"AgendaPlenario": {"Sessoes": {"Sessao": []}}}})
    resultado = ext.AgendaPlenarioExtractor(http=http).run(hoje=date(2026, 11, 12))
    assert resultado["falhas"] == ["CAMARA"] and "SENADO" in resultado["sessoes_por_casa"]


# ── carga ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _sessao(casa, id_, inicio, itens=(), **extra):
    return {
        "casa": casa, "id_externo": id_, "inicio": inicio, "fim": None, "situacao": "Agendada", "tipo": "Sessão",
        "descricao": "d", "local_sessao": "Plenário", "url_registro": None, "pauta_confirmada": None,
        "itens": [{"ordem": n, "topico": None, "regime": None, "titulo": t, "tipo_sigla": None, "numero": None,
                   "ano": None, "ementa": None} for n, t in enumerate(itens, start=1)],
        **extra,
    }  # fmt: skip


def _resultado(camara, senado):
    return {
        "inicio": "2026-10-08",
        "fim": "2026-12-17",
        "sessoes_por_casa": {"CAMARA": camara, "SENADO": senado},
        "falhas": [],
    }


@pytest.fixture()
def limpa(pg_engine):
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE leg.sessao_plenario RESTART IDENTITY CASCADE"))
    yield
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE leg.sessao_plenario RESTART IDENTITY CASCADE"))


def _estado(engine):
    with engine.connect() as conn:
        return conn.execute(
            text(
                "SELECT s.casa, s.id_externo, count(i.id) FROM leg.sessao_plenario s "
                "LEFT JOIN leg.item_pauta_plenario i ON i.sessao_id = s.id GROUP BY 1, 2 ORDER BY 1, 2"
            )
        ).all()


def test_carga_grava_atualiza_e_remove_a_sessao_que_a_fonte_deixou_de_listar(pg_engine, limpa):
    a = _sessao("CAMARA", "1", "2026-11-10T14:00:00-03:00", ["PL 1/2026", "PL 2/2026"])
    b = _sessao("CAMARA", "2", "2026-11-11T14:00:00-03:00")
    s = _sessao("SENADO", "9", "2026-11-12T14:00:00-03:00", ["PEC 1/2026"])
    assert agenda_loader.carregar(pg_engine, _resultado([a, b], [s])) == {
        "sessoes": 3, "itens": 3, "removidas": 0, "casas_puladas": 0,
    }  # fmt: skip
    assert _estado(pg_engine) == [("CAMARA", "1", 2), ("CAMARA", "2", 0), ("SENADO", "9", 1)]
    # segunda carga: a sessão 2 sumiu da fonte, a 1 perdeu um item; repetir não duplica
    a2 = _sessao("CAMARA", "1", "2026-11-10T15:00:00-03:00", ["PL 1/2026"], situacao="Encerrada")
    contagem = agenda_loader.carregar(pg_engine, _resultado([a2], [s]))
    assert contagem["removidas"] == 1
    assert _estado(pg_engine) == [("CAMARA", "1", 1), ("SENADO", "9", 1)]
    with pg_engine.connect() as conn:
        assert (
            conn.execute(text("SELECT situacao FROM leg.sessao_plenario WHERE id_externo = '1'")).scalar()
            == "Encerrada"
        )


def test_casa_que_veio_vazia_ou_falhou_nao_apaga_o_que_ja_estava(pg_engine, limpa):
    agenda_loader.carregar(
        pg_engine,
        _resultado(
            [_sessao("CAMARA", "1", "2026-11-10T14:00:00-03:00")], [_sessao("SENADO", "9", "2026-11-12T14:00:00-03:00")]
        ),
    )
    contagem = agenda_loader.carregar(pg_engine, _resultado([], [_sessao("SENADO", "9", "2026-11-12T14:00:00-03:00")]))
    assert contagem["casas_puladas"] == 1
    assert _estado(pg_engine) == [("CAMARA", "1", 0), ("SENADO", "9", 0)]  # fonte fora do ar não é "sem sessões"


def test_so_a_janela_extraida_e_trocada(pg_engine, limpa):
    antiga = _sessao("CAMARA", "velha", "2026-01-10T14:00:00-03:00")  # fora da janela de 8/10 a 17/12
    agenda_loader.carregar(pg_engine, {**_resultado([antiga], []), "inicio": "2026-01-01", "fim": "2026-02-01"})
    agenda_loader.carregar(pg_engine, _resultado([_sessao("CAMARA", "1", "2026-11-10T14:00:00-03:00")], []))
    assert [(c, i) for c, i, _ in _estado(pg_engine)] == [("CAMARA", "1"), ("CAMARA", "velha")]

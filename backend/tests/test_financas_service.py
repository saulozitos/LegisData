"""Serviço de finanças sobre `fin`: limites, ordenação e a regra de que dado desconhecido nunca vira zero."""

import pytest
from app.core.errors import ErroDeDominio
from app.services import financas_service as fs
from sqlalchemy import text

from .conftest import fonte_id, inserir_fin


def test_formatar_cnpj_so_aceita_14_digitos():
    assert fs.formatar_cnpj("02558157000162") == "02.558.157/0001-62"
    assert (
        fs.formatar_cnpj("123") is None and fs.formatar_cnpj(None) is None and fs.formatar_cnpj("12345678901") is None
    )


def test_pessoas_do_parlamentar_junta_o_cadastro_do_uid_e_o_do_identificador(db):
    legado = db.execute(
        text("INSERT INTO core.pessoa (nome_exibicao, uid) VALUES ('Ana', gen_random_uuid()) RETURNING id, uid")
    ).one()
    novo = db.execute(text("INSERT INTO core.pessoa (nome_exibicao) VALUES ('Ana') RETURNING id")).scalar_one()
    outro = db.execute(text("INSERT INTO core.pessoa (nome_exibicao) VALUES ('Beto') RETURNING id")).scalar_one()
    for pessoa, tipo, valor in ((novo, "CAMARA_ID", "10"), (outro, "SENADO_ID", "20")):
        db.execute(
            text("INSERT INTO core.pessoa_identificador (pessoa_id, fonte_id, tipo, valor) VALUES (:p, :f, :t, :v)"),
            {"p": pessoa, "f": fonte_id(db, "CAMARA_API"), "t": tipo, "v": valor},
        )
    db.commit()
    assert sorted(fs.pessoas_do_parlamentar(db, legado.uid, 10, None)) == sorted([legado.id, novo])
    assert sorted(fs.pessoas_do_parlamentar(db, legado.uid, None, 20)) == sorted([legado.id, outro])
    assert fs.pessoas_do_parlamentar(db, legado.uid, None, None) == [legado.id]


def test_ceap_limita_a_dez_fornecedores_e_ordena_pelo_maior_total(db, pessoa):
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2024, tipo_despesa="T", valor_liquido=1000)
    for i in range(12):
        inserir_fin(
            db, "despesa_cota_fornecedor", pessoa_id=pessoa, nome=f"F{i:02d}", cnpj=None, valor_total=i + 1, notas=1
        )
    db.commit()
    forn = fs.custos_ceap(db, [pessoa])["maiores_fornecedores"]
    assert len(forn) == 10 and forn[0]["nome_fornecedor"] == "F11" and forn[-1]["nome_fornecedor"] == "F02"
    assert forn[0]["cnpj_cpf"] is None


def test_ceap_sem_resumo_de_notas_devolve_notas_desconhecidas_e_nao_zero(db, pessoa):
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2023, tipo_despesa="A", valor_liquido=10)
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2024, tipo_despesa="A", valor_liquido=30)
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2024, tipo_despesa="B", valor_liquido=5)
    db.commit()
    resumo = fs.custos_ceap(db, [pessoa])
    assert resumo["total_notas"] is None and resumo["gasto_total_recente"] == 45.0
    assert [a["ano"] for a in resumo["gastos_por_ano"]] == [2024, 2023]
    por_ano = fs.ceap_por_ano_e_tipo(db, [pessoa])
    assert por_ano["total_gasto"] == 45.0 and por_ano["total_notas"] is None
    assert [(d["ano"], d["tipo"]) for d in por_ano["despesas"]] == [(2024, "A"), (2024, "B"), (2023, "A")]
    inserir_fin(db, "despesa_cota_resumo", pessoa_id=pessoa, total_notas=7)
    db.commit()
    assert fs.ceap_por_ano_e_tipo(db, [pessoa])["total_notas"] == 7


def test_ceap_sem_pessoa_ou_sem_linhas(db, pessoa):
    assert fs.custos_ceap(db, []) is None and fs.custos_ceap(db, [pessoa]) is None
    assert fs.ceap_por_ano_e_tipo(db, []) == {
        "possui_dados": False,
        "total_gasto": None,  # sem despesa o gasto é desconhecido, não zero
        "total_notas": None,
        "despesas": [],
    }
    assert fs.ceap_por_ano_e_tipo(db, [pessoa])["total_gasto"] is None


def test_remuneracao_sem_registro_nao_inventa_total_zero(db, pessoa):
    vazio = fs.remuneracao(db, [pessoa])
    assert vazio["ano"] is None and vazio["total_bruto_ano"] is None and vazio["bruto_atual"] is None
    assert fs.remuneracao(db, [])["historico"] == []
    inserir_fin(
        db, "remuneracao", pessoa_id=pessoa, ano=2024, mes=1, salario_bruto=100, fonte_id=fonte_id(db, "CAMARA_PORTAL")
    )
    db.commit()
    com = fs.remuneracao(db, [pessoa])
    assert com["total_bruto_ano"] == 100 and com["total_ceap_ano"] is None and com["media_ceap"] is None


def test_emendas_sem_funcao_agrupam_em_outras_funcoes_e_a_lista_respeita_o_limite(db, pessoa, monkeypatch):
    for i in range(3):
        inserir_fin(
            db,
            "emenda",
            pessoa_id=pessoa,
            autor_texto="ANA",
            tipo_autor="INDIVIDUAL",
            autor_situacao="IDENTIFICADO",
            ano=2024,
            codigo_emenda=str(i),
            tipo_emenda="Individual",
            valor_empenhado=100,
            valor_pago=10 * (i + 1),
            localidade_destino="SÃO PAULO (UF)",
            funcao=None,
            fonte_id=fonte_id(db, "PORTAL_TRANSPARENCIA"),
        )
    db.commit()
    monkeypatch.setattr(fs, "MAX_EMENDAS_LISTADAS", 2)
    monkeypatch.setattr(fs, "MAX_EMENDAS_DETALHADAS", 1)
    resumo = fs.emendas_do_parlamentar(db, [pessoa])
    assert resumo["total_emendas"] == 3 and len(resumo["lista_emendas"]) == 2
    assert resumo["lista_emendas"][0]["valor_pago"] == 30.0  # maior pago primeiro
    assert resumo["distribuicao_por_area"][0]["area"] == "Outros"
    assert len(fs.emendas_detalhadas(db, [pessoa])["emendas"]) == 1
    assert fs.emendas_do_parlamentar(db, []) is None


def test_doacoes_e_certidoes_vem_ordenadas(db, pessoa):
    for nome, valor in (("Pequena", 1), ("Grande", 900), ("Media", 50)):
        inserir_fin(
            db,
            "doacao_campanha",
            pessoa_id=pessoa,
            ano_eleicao=2022,
            doador_nome=nome,
            doador_documento=None,
            valor=valor,
            fonte_id=fonte_id(db, "TSE"),
        )
    for orgao, tipo in (("TSE", "B"), ("STF", "Z"), ("TSE", "A")):
        inserir_fin(
            db, "certidao", pessoa_id=pessoa, orgao=orgao, tipo=tipo, situacao="ok", fonte_id=fonte_id(db, "TSE")
        )
    db.commit()
    assert [d["nome_doador"] for d in fs.doacoes_de_campanha(db, [pessoa])] == ["Grande", "Media", "Pequena"]
    assert [(c.court_agency, c.certificate_type) for c in fs.certidoes(db, [pessoa])] == [
        ("STF", "Z"),
        ("TSE", "A"),
        ("TSE", "B"),
    ]
    assert fs.doacoes_de_campanha(db, []) == [] and fs.certidoes(db, []) == []


def test_vazio_ceap_nao_inventa_zero_de_notas():
    assert fs.vazio_ceap()["total_notas"] is None and fs.vazio_ceap()["possui_dados"] is False


def test_vazios_sao_dicts_novos_a_cada_chamada():
    fs.vazio_ceap()["gastos_por_tipo"].append("sujeira")
    fs.vazio_emendas()["lista_emendas"].append("sujeira")
    assert fs.vazio_ceap()["gastos_por_tipo"] == [] and fs.vazio_emendas()["lista_emendas"] == []


def test_ceap_fornecedor_com_quantidade_de_notas_desconhecida_nao_mostra_zero(db, pessoa):
    fonte = fonte_id(db, "CAMARA_CSV")
    for nome, notas in (("Sol", None), ("Lua", 3)):
        inserir_fin(
            db,
            "despesa_cota_fornecedor",
            pessoa_id=pessoa,
            nome=nome,
            cnpj=None,
            valor_total=10,
            notas=notas,
            fonte_id=fonte,
        )
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2024, tipo_despesa="T", valor_liquido=20, fonte_id=fonte)
    db.commit()
    fornecedores = {f["nome_fornecedor"]: f["num_notas"] for f in fs.custos_ceap(db, [pessoa])["maiores_fornecedores"]}
    assert fornecedores == {"Sol": None, "Lua": 3}
    # o mesmo CNPJ com uma parcela desconhecida também fica desconhecido
    irma = db.execute(text("INSERT INTO core.pessoa (nome_exibicao) VALUES ('Fulano irma') RETURNING id")).scalar_one()
    for nome, notas in (("Posto A", 2), ("Posto B", None)):
        inserir_fin(
            db,
            "despesa_cota_fornecedor",
            pessoa_id=irma if nome == "Posto B" else pessoa,
            nome=nome,
            cnpj="02558157000162",
            valor_total=50,
            notas=notas,
            fonte_id=fonte_id(db, "SENADO_API") if nome == "Posto B" else fonte,
        )
    db.commit()
    posto = [f for f in fs.custos_ceap(db, [pessoa, irma])["maiores_fornecedores"] if f["cnpj_cpf"]][0]
    assert posto["total_recebido"] == 100.0 and posto["num_notas"] is None


def test_total_de_notas_parcial_e_desconhecido(db, pessoa):
    outra = db.execute(text("INSERT INTO core.pessoa (nome_exibicao) VALUES ('Beto') RETURNING id")).scalar_one()
    for p in (pessoa, outra):
        inserir_fin(db, "despesa_cota", pessoa_id=p, ano=2024, tipo_despesa="T", valor_liquido=10)
    inserir_fin(db, "despesa_cota_resumo", pessoa_id=pessoa, total_notas=3)
    db.commit()
    # só uma das duas pessoas tem resumo: somar 3 ao lado de um gasto de 20 enganaria
    assert fs.custos_ceap(db, [pessoa, outra])["total_notas"] is None
    assert fs.custos_ceap(db, [pessoa])["total_notas"] == 3
    inserir_fin(db, "despesa_cota_resumo", pessoa_id=outra, total_notas=0)
    db.commit()
    assert fs.custos_ceap(db, [pessoa, outra])["total_notas"] == 3  # zero é dado válido


def test_ceap_ordena_o_detalhe_por_ano_depois_por_valor(db, pessoa):
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2024, tipo_despesa="Z", valor_liquido=900)
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2024, tipo_despesa="A", valor_liquido=5)
    db.commit()
    # Z antes de A só se a ordem for por valor (a ordem alfabética colocaria A primeiro)
    assert [d["tipo"] for d in fs.ceap_por_ano_e_tipo(db, [pessoa])["despesas"]] == ["Z", "A"]


def test_ceap_junta_o_mesmo_cnpj_de_cadastros_irmaos_num_fornecedor_so(db, pessoa):
    # Câmara e Senado do mesmo parlamentar são duas pessoas até a unificação: o mesmo CNPJ vem com grafias diferentes
    irma = db.execute(text("INSERT INTO core.pessoa (nome_exibicao) VALUES ('Fulano irma') RETURNING id")).scalar_one()
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2024, tipo_despesa="T", valor_liquido=1000)
    for dono, nome, valor in ((pessoa, "POSTO SOL LTDA", 300), (irma, "POSTO SOL", 200)):
        inserir_fin(
            db,
            "despesa_cota_fornecedor",
            pessoa_id=dono,
            nome=nome,
            cnpj="02558157000162",
            valor_total=valor,
            notas=2,
        )
    inserir_fin(db, "despesa_cota_fornecedor", pessoa_id=pessoa, nome="SEM CNPJ", cnpj=None, valor_total=400, notas=1)
    db.commit()
    forn = fs.custos_ceap(db, [pessoa, irma])["maiores_fornecedores"]
    assert [(f["nome_fornecedor"], f["total_recebido"], f["num_notas"]) for f in forn] == [
        ("POSTO SOL LTDA", 500.0, 4),  # nome de maior valor, soma e notas das duas grafias
        ("SEM CNPJ", 400.0, 1),
    ]
    assert forn[0]["cnpj_cpf"] == "02.558.157/0001-62"


def test_remuneracao_devolve_so_os_ultimos_12_meses_do_mais_recente_para_o_mais_antigo(db, pessoa):
    for mes in range(1, 13):
        for ano in (2023, 2024):
            inserir_fin(db, "remuneracao", pessoa_id=pessoa, ano=ano, mes=mes, salario_bruto=1000 + mes)
    db.commit()
    historico = fs.remuneracao(db, [pessoa])["historico"]
    assert len(historico) == 12
    assert (historico[0]["ano"], historico[0]["mes"]) == (2024, 12) and (
        historico[-1]["ano"],
        historico[-1]["mes"],
    ) == (
        2024,
        1,
    )


def _folhas_cheias(db, ano, mes, valor, quantas):
    for i in range(quantas):
        outra = db.execute(
            text("INSERT INTO core.pessoa (nome_exibicao) VALUES (:n) RETURNING id"), {"n": f"Colega {ano}{mes}{i}"}
        ).scalar_one()
        inserir_fin(db, "remuneracao", pessoa_id=outra, ano=ano, mes=mes, salario_bruto=valor)


def test_salario_atual_de_mes_parcial_vale_o_subsidio_integral_do_mes(db, pessoa):
    # saiu no meio de setembro: a folha dele veio proporcional, mas o salário é o pago em folha cheia aos colegas
    inserir_fin(db, "remuneracao", pessoa_id=pessoa, ano=2026, mes=9, salario_bruto=6182.16)
    _folhas_cheias(db, 2026, 9, 46366.19, fs.MINIMO_DE_FOLHAS_PARA_O_SUBSIDIO_CHEIO)
    db.commit()
    resumo = fs.remuneracao(db, [pessoa])
    assert resumo["bruto_atual"] == 46366.19
    assert resumo["historico"][0]["salario_bruto"] == 6182.16  # o histórico mês a mês continua com o valor real


def test_salario_atual_sem_folhas_suficientes_no_mes_fica_com_o_valor_registrado(db, pessoa):
    inserir_fin(db, "remuneracao", pessoa_id=pessoa, ano=2026, mes=9, salario_bruto=6182.16)
    _folhas_cheias(
        db, 2026, 9, 46366.19, fs.MINIMO_DE_FOLHAS_PARA_O_SUBSIDIO_CHEIO - 2
    )  # com a dele, uma a menos que o mínimo
    db.commit()
    assert fs.remuneracao(db, [pessoa])["bruto_atual"] == 6182.16  # sem referência confiável, nada é inferido


def test_salario_atual_de_quem_recebeu_mais_que_o_subsidio_nao_e_rebaixado(db, pessoa):
    inserir_fin(db, "remuneracao", pessoa_id=pessoa, ano=2026, mes=9, salario_bruto=50000)
    _folhas_cheias(db, 2026, 9, 46366.19, fs.MINIMO_DE_FOLHAS_PARA_O_SUBSIDIO_CHEIO)
    db.commit()
    assert fs.remuneracao(db, [pessoa])["bruto_atual"] == 50000.0


def _doacao(nome, valor, ano=2022, doc=None, tipo=None, id_="1", agregado=False, qtd=1):
    return {
        "id": id_,
        "ano_eleicao": ano,
        "nome_doador": nome,
        "cpf_cnpj_doador": doc,
        "valor_doado": float(valor),
        "tipo_receita": tipo,
        "agregado": agregado,
        "quantidade_doadores": qtd,
    }


def test_resumo_das_doacoes_soma_tudo_mas_lista_so_os_cinco_maiores_com_a_participacao_de_cada_um():
    doacoes = [_doacao(f"D{i}", valor) for i, valor in enumerate((50, 20, 10, 10, 5, 3, 2))]
    resumo = fs.resumo_das_doacoes(doacoes)
    assert resumo["total_arrecadado"] == 100.0 and resumo["total_doadores"] == 7 and resumo["ano_eleicao"] == 2022
    assert [d["nome_doador"] for d in resumo["top_doadores"]] == ["D0", "D1", "D2", "D3", "D4"]
    assert resumo["top_doadores"][0]["percentual"] == 50.0
    vazio = {
        "ano_eleicao": None,
        "eleicoes_disponiveis": [],
        "total_arrecadado": None,  # sem doação o total é desconhecido, não zero
        "total_todas_as_campanhas": None,
        "total_por_eleicao": {},
        "total_doadores": None,
        "demais_doadores": None,
        "top_doadores": [],
        "todas_doacoes": [],
    }
    assert fs.resumo_das_doacoes([]) == vazio


def test_resumo_das_doacoes_so_considera_a_campanha_mais_recente():
    doacoes = [_doacao("Antigo", 900, ano=2018), _doacao("Novo", 100, ano=2022), _doacao("Outro", 50, ano=2022)]
    resumo = fs.resumo_das_doacoes(doacoes)
    assert resumo["ano_eleicao"] == 2022 and resumo["total_arrecadado"] == 150.0 and resumo["total_doadores"] == 2
    assert [d["nome_doador"] for d in resumo["todas_doacoes"]] == ["Novo", "Outro"]
    assert [d["nome_doador"] for d in resumo["top_doadores"]] == ["Novo", "Outro"]
    # o acumulado de todas as campanhas vai à parte e não muda o total da campanha escolhida
    assert resumo["total_todas_as_campanhas"] == 1050.0
    assert resumo["total_por_eleicao"] == {"2022": 150.0, "2018": 900.0}


def test_resumo_das_doacoes_conta_doador_distinto_e_soma_os_recibos_dele():
    doacoes = [
        _doacao("Ana", 60, doc="***.111.222-**", tipo="Cheque"),
        _doacao("Beto", 30),
        _doacao("Ana", 10, doc="***.111.222-**", tipo="PIX"),
    ]
    resumo = fs.resumo_das_doacoes(doacoes)
    assert resumo["total_doadores"] == 2 and resumo["total_arrecadado"] == 100.0
    ana = resumo["top_doadores"][0]
    assert ana["nome_doador"] == "Ana" and ana["valor_doado"] == 70.0 and ana["percentual"] == 70.0
    assert ana["tipo_receita"] == "Cheque"  # o tipo é o do maior recibo


def test_resumo_das_doacoes_aceita_pedir_uma_eleicao_e_lista_as_disponiveis():
    doacoes = [_doacao("Antigo", 900, ano=2018), _doacao("Novo", 100, ano=2022)]
    recente = fs.resumo_das_doacoes(doacoes)
    antiga = fs.resumo_das_doacoes(doacoes, 2018)
    assert recente["eleicoes_disponiveis"] == antiga["eleicoes_disponiveis"] == [2022, 2018]
    assert recente["ano_eleicao"] == 2022 and antiga["ano_eleicao"] == 2018 and antiga["total_arrecadado"] == 900.0
    with pytest.raises(ErroDeDominio) as erro:
        fs.resumo_das_doacoes(doacoes, 2010)
    assert erro.value.status_code == 404


def test_resumo_das_doacoes_nao_funde_doadores_anonimos_nem_homonimos_com_documentos_diferentes():
    doacoes = [
        _doacao("Doador não identificado", 40, id_="a"),
        _doacao("Doador não identificado", 30, id_="b"),
        _doacao("Ana", 20, doc="***.111.222-**", id_="c"),
        _doacao("Ana", 10, doc="***.333.444-**", id_="d"),
    ]
    resumo = fs.resumo_das_doacoes(doacoes)
    assert resumo["total_doadores"] == 4
    assert [d["valor_doado"] for d in resumo["top_doadores"]] == [40.0, 30.0, 20.0, 10.0]


@pytest.mark.parametrize("inverter", [False, True])
def test_resumo_das_doacoes_desempata_na_fronteira_do_top_5_pelo_nome_em_qualquer_ordem(inverter):
    # os empatados em 5 chegam em ordem contrária à alfabética: sem o desempate por nome ficariam G, F e a sobra seria outra
    doacoes = [
        _doacao(n, v, id_=n) for n, v in (("A", 50), ("B", 20), ("D", 10), ("C", 10), ("G", 5), ("F", 5), ("E", 5))
    ]
    if inverter:
        doacoes.reverse()
    nomes = [d["nome_doador"] for d in fs.resumo_das_doacoes(doacoes)["top_doadores"]]
    assert nomes == ["A", "B", "C", "D", "E"]  # entre E, F e G (5 cada) fica o primeiro pelo nome


@pytest.mark.parametrize("inverter", [False, True])
def test_resumo_das_doacoes_junta_o_mesmo_cnpj_com_e_sem_pontuacao(inverter):
    doacoes = [
        _doacao("EMPRESA X LTDA", 60, doc="12345678000190", id_="a"),
        _doacao("EMPRESA X", 40, doc="12.345.678/0001-90", id_="b"),
    ]
    if inverter:
        doacoes.reverse()
    resumo = fs.resumo_das_doacoes(doacoes)
    assert resumo["total_doadores"] == 1
    assert resumo["top_doadores"][0]["valor_doado"] == 100.0 and resumo["top_doadores"][0]["percentual"] == 100.0
    # nome e documento exibidos são os do recibo que chega primeiro: a lista vem ordenada por valor DESC, id
    esperado = ("EMPRESA X LTDA", "12345678000190") if not inverter else ("EMPRESA X", "12.345.678/0001-90")
    assert (resumo["top_doadores"][0]["nome_doador"], resumo["top_doadores"][0]["cpf_cnpj_doador"]) == esperado


@pytest.mark.parametrize("inverter", [False, True])
def test_resumo_das_doacoes_desempata_homonimos_com_documentos_diferentes_pelo_documento(inverter):
    base = [("A", 50, "1"), ("B", 20, "2"), ("C", 10, "3"), ("D", 10, "4")]
    ana = [("Ana", 5, "***.333.444-**"), ("Ana", 5, "***.111.222-**")]
    doacoes = [_doacao(n, v, id_=i) for n, v, i in base] + [_doacao(n, v, doc=d, id_=d) for n, v, d in ana]
    if inverter:
        doacoes.reverse()
    top = fs.resumo_das_doacoes(doacoes)["top_doadores"]
    assert [d["nome_doador"] for d in top] == ["A", "B", "C", "D", "Ana"]
    assert top[-1]["cpf_cnpj_doador"] == "***.111.222-**"  # o documento menor vence o empate, qualquer que seja a ordem


def test_resumo_das_doacoes_desempata_por_centavos_e_nao_por_erro_de_ponto_flutuante():
    # 0.10 + 0.20 dá 0.30000000000000004 em float e não pode ficar à frente de uma doação de 0.30 com nome anterior
    doacoes = [
        _doacao("Beto", 0.10, doc="***.111.111-**", id_="a"),
        _doacao("Beto", 0.20, doc="***.111.111-**", id_="b"),
        _doacao("Ana", 0.30, doc="***.222.222-**", id_="c"),
    ]
    assert [d["nome_doador"] for d in fs.resumo_das_doacoes(doacoes)["top_doadores"]] == ["Ana", "Beto"]


def test_financiamento_da_campanha_traz_o_bloco_do_dossie_e_o_vazio():
    vazio = fs.financiamento_da_campanha([])
    assert vazio["possui_dados"] is False and vazio["ano_eleicao"] is None and vazio["todas_doacoes"] == []
    bloco = fs.financiamento_da_campanha([_doacao("Ana", 10, ano=2018), _doacao("Beto", 5, ano=2022)])
    assert bloco["possui_dados"] is True and bloco["ano_eleicao"] == 2022 and bloco["total_arrecadado"] == 5.0
    assert bloco["eleicoes_disponiveis"] == [2022, 2018] and [d["nome_doador"] for d in bloco["top_doadores"]] == [
        "Beto"
    ]


def test_emendas_detalhadas_sem_pessoa_devolve_o_vazio_nomeado(db):
    assert fs.emendas_detalhadas(db, []) == fs.vazio_emendas_detalhadas()
    assert fs.vazio_emendas_detalhadas()["possui_dados"] is False


def test_vazio_de_emendas_detalhadas_tem_as_mesmas_chaves_do_caminho_cheio(db, pessoa):
    inserir_fin(
        db,
        "emenda",
        pessoa_id=pessoa,
        autor_texto="FULANO",
        tipo_autor="INDIVIDUAL",
        autor_situacao="IDENTIFICADO",
        ano=2024,
        codigo_emenda="E9",
        tipo_emenda="INDIVIDUAL",
        valor_empenhado=10,
        valor_pago=5,
        localidade_destino="SP",
        fonte_id=fonte_id(db, "PORTAL_TRANSPARENCIA"),
    )
    db.commit()
    cheio = fs.emendas_detalhadas(db, [pessoa])
    assert cheio["possui_dados"] is True and set(fs.vazio_emendas_detalhadas()) == set(cheio)
    assert fs.vazio_emendas_detalhadas() is not fs.vazio_emendas_detalhadas()


def test_fornecedor_com_o_mesmo_valor_em_cadastros_irmaos_mostra_o_nome_de_forma_fixa(db, pessoa):
    irma = db.execute(text("INSERT INTO core.pessoa (nome_exibicao) VALUES ('Fulano irma') RETURNING id")).scalar_one()
    fonte = fonte_id(db, "CAMARA_CSV")
    inserir_fin(db, "despesa_cota", pessoa_id=pessoa, ano=2024, tipo_despesa="T", valor_liquido=100, fonte_id=fonte)
    for dono, nome in ((pessoa, "ALFA LTDA"), (irma, "ALFA LIMITADA")):
        inserir_fin(
            db,
            "despesa_cota_fornecedor",
            pessoa_id=dono,
            nome=nome,
            cnpj="02558157000162",
            valor_total=50,
            notas=1,
            fonte_id=fonte,
        )
    db.commit()
    for ordem in ([pessoa, irma], [irma, pessoa]):
        forn = fs.custos_ceap(db, ordem)["maiores_fornecedores"]
        assert forn[0]["nome_fornecedor"] == "ALFA LTDA"  # o maior nome, igual ao que o ETL escolhe no empate


def test_resumo_das_doacoes_nao_conta_a_linha_agregada_como_doador_nem_a_poe_no_top_5():
    doacoes = [
        _doacao("Demais doadores (26)", 24804, tipo="Agregado", id_="z", agregado=True, qtd=26),  # a maior da campanha
        _doacao("Ana", 100, doc="***.111.222-**", id_="a"),
        _doacao("Beto", 50, id_="b"),
    ]
    resumo = fs.resumo_das_doacoes(doacoes)
    assert resumo["total_doadores"] == 28  # 2 listados + os 26 da linha agregada
    assert resumo["total_arrecadado"] == 24954.0
    assert [d["nome_doador"] for d in resumo["top_doadores"]] == ["Ana", "Beto"]
    assert resumo["demais_doadores"] == {"quantidade": 26, "valor": 24804.0}
    assert resumo["top_doadores"][0]["percentual"] == 0.4  # participação sobre o total, com a agregada dentro
    assert [d["nome_doador"] for d in resumo["todas_doacoes"]][0] == "Demais doadores (26)"  # a relação mostra tudo


def test_resumo_das_doacoes_com_agregada_sem_quantidade_deixa_o_total_de_doadores_desconhecido():
    doacoes = [
        _doacao("Ana", 10, id_="a"),
        _doacao("Demais doadores", 5, tipo="Agregado", id_="z", agregado=True, qtd=None),
    ]
    resumo = fs.resumo_das_doacoes(doacoes)
    assert resumo["total_doadores"] is None and resumo["demais_doadores"] == {"quantidade": None, "valor": 5.0}


def test_resumo_das_doacoes_so_com_a_linha_agregada_nao_tem_top_5():
    resumo = fs.resumo_das_doacoes([_doacao("Demais doadores (3)", 9, tipo="Agregado", agregado=True, qtd=3)])
    assert resumo["top_doadores"] == [] and resumo["total_doadores"] == 3 and resumo["total_arrecadado"] == 9.0


def test_doacoes_de_campanha_traz_se_a_linha_e_agregada_e_quantos_doadores_ela_vale(db, pessoa):
    for nome, valor, agregado, qtd in (("Ana", 10, False, 1), ("Demais doadores (4)", 5, True, 4)):
        inserir_fin(
            db,
            "doacao_campanha",
            pessoa_id=pessoa,
            ano_eleicao=2022,
            doador_nome=nome,
            doador_documento=None,
            valor=valor,
            tipo_receita="Agregado" if agregado else "PF",
            agregado=agregado,
            quantidade_doadores=qtd,
            fonte_id=fonte_id(db, "TSE"),
        )
    db.commit()
    linhas = {d["nome_doador"]: (d["agregado"], d["quantidade_doadores"]) for d in fs.doacoes_de_campanha(db, [pessoa])}
    assert linhas == {"Ana": (False, 1), "Demais doadores (4)": (True, 4)}


def test_processos_do_mesmo_numero_em_dois_cadastros_da_pessoa_saem_uma_vez_com_o_movimento_mais_novo(db, pessoa):
    outro = db.execute(text("INSERT INTO core.pessoa (nome_exibicao) VALUES ('Ana (2)') RETURNING id")).scalar_one()
    # o mais novo entra primeiro (menor id) e há um cadastro sem data de movimento: nem o id nem o NULL decidem
    for dono, movimento, data in ((outro, "Conclusão", "2024-05-06"), (pessoa, "Distribuição", None)):
        inserir_fin(
            db,
            "processo_judicial",
            pessoa_id=dono,
            numero_cnj="0000001-78.2020.8.26.0100",
            classe="Ação Penal",
            ultimo_movimento=movimento,
            data_ultimo_movimento=data,
            consultado_em="2026-10-26",
            vinculo_url="https://exemplo.jus.br/p",
            fonte_id=fonte_id(db, "DATAJUD"),
        )
    db.commit()
    (processo,) = fs.processos(db, [pessoa, outro])
    assert processo.ultimo_movimento == "Conclusão" and processo.data_ultimo_movimento == "2024-05-06"
    assert processo.consultado_em == "2026-10-26"


def test_processos_ordena_pelo_mais_recente_e_sem_pessoa_nao_consulta(db, pessoa):
    for numero, ajuizado in (
        ("0000001-78.2020.8.26.0100", "2020-03-04"),
        ("0000002-46.2021.4.03.6100", "2021-07-01"),
        ("0000003-14.2022.8.26.0100", None),  # sem data de ajuizamento: vai para o fim
    ):
        inserir_fin(
            db,
            "processo_judicial",
            pessoa_id=pessoa,
            numero_cnj=numero,
            classe="Classe",
            assuntos="{A,B}",
            data_ajuizamento=ajuizado,
            vinculo_url="https://exemplo.jus.br/p",
            fonte_id=fonte_id(db, "DATAJUD"),
        )
    db.commit()
    achados = fs.processos(db, [pessoa])
    assert [p.numero_processo for p in achados] == [
        "0000002-46.2021.4.03.6100",
        "0000001-78.2020.8.26.0100",
        "0000003-14.2022.8.26.0100",
    ]
    assert (
        achados[0].classe == "Classe" and achados[0].assuntos == ("A", "B") and achados[0].data_processo == "2021-07-01"
    )
    assert achados[2].data_processo is None and achados[2].consultado_em is None
    assert fs.processos(db, []) == []


VALIDO = {
    "numero_cnj": "0000001-78.2020.8.26.0100",
    "classe": "Classe",
    "assuntos": "{A,B}",
    "total_movimentacoes": 3,
    "vinculo_url": "https://exemplo.jus.br/p",
}


@pytest.mark.parametrize(
    "coluna, valor",
    [
        ("numero_cnj", "6527"),
        ("numero_cnj", "0000001-78.2020.8.26.010"),  # origem com 3 dígitos
        ("numero_cnj", "0000001-78.2020.8.26.01000"),  # origem com 5 dígitos
        ("numero_cnj", "00000017820208260100"),  # sem a formatação
        ("numero_cnj", "AIJE 0000001-78.2020.8.26.0100"),  # texto em volta
        (
            "numero_cnj",
            VALIDO["numero_cnj"].translate({ord(c): ord(c) + 0xFEE0 for c in "0123456789"}),
        ),  # dígitos de largura total
        ("total_movimentacoes", -1),
        ("classe", "   "),
        ("assuntos", "{A,NULL}"),
        ("vinculo_url", "javascript:alert(1)"),
        ("vinculo_url", "ftp://exemplo.jus.br/x"),
        ("vinculo_url", "http://exemplo.jus.br/p"),  # só https
        ("vinculo_url", "https://exemplo.jus.br/a b"),  # espaço no link
        ("vinculo_url", "https://evil.example\\.jus.br/x"),  # barra invertida: o navegador a lê como caminho
        ("vinculo_url", "http:/exemplo"),
        ("vinculo_url", "https://"),
    ],
)
def test_tabela_de_processos_recusa_o_que_o_check_nao_aceita(db, pessoa, coluna, valor):
    """O CHECK é a última camada: vale mesmo se alguém gravar sem passar pelo ETL (inserção manual, outra carga)."""
    with pytest.raises(Exception, match=f"processo_judicial_{coluna}_check"):  # a constraint da coluna testada
        inserir_fin(
            db, "processo_judicial", pessoa_id=pessoa, fonte_id=fonte_id(db, "DATAJUD"), **{**VALIDO, coluna: valor}
        )
    db.rollback()


def test_tabela_de_processos_aceita_o_valido_e_o_minimo(db, pessoa):
    inserir_fin(db, "processo_judicial", pessoa_id=pessoa, fonte_id=fonte_id(db, "DATAJUD"), **VALIDO)
    inserir_fin(
        db,
        "processo_judicial",
        pessoa_id=pessoa,
        fonte_id=fonte_id(db, "DATAJUD"),
        numero_cnj="0000002-46.2021.4.03.6100",
        classe="Classe",
        vinculo_url="https://exemplo.jus.br/p",
    )
    db.commit()
    assert db.execute(text("SELECT count(*) FROM fin.processo_judicial")).scalar_one() == 2


def test_assunto_vazio_do_array_nao_chega_ao_dossie(db, pessoa):
    inserir_fin(
        db,
        "processo_judicial",
        pessoa_id=pessoa,
        fonte_id=fonte_id(db, "DATAJUD"),
        **{**VALIDO, "assuntos": '{A,"",B}'},
    )
    db.commit()
    (processo,) = fs.processos(db, [pessoa])
    assert processo.assuntos == ("A", "B")

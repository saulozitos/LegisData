"""O IPLE conta as proposições do Executivo por data: a consulta precisa achar o índice parcial, não varrer a tabela."""

from sqlalchemy import text


def test_indice_parcial_do_executivo_existe_e_e_usado_pela_contagem_do_iple(db):
    indice = db.execute(
        text("SELECT indexdef FROM pg_indexes WHERE schemaname = 'leg' AND indexname = 'ix_proposicao_executivo_data'")
    ).scalar()
    assert indice is not None and "iniciativa_executivo IS TRUE" in indice
    db.execute(text("SET LOCAL enable_seqscan = off"))
    plano = db.execute(
        text(
            "EXPLAIN SELECT count(*) FROM leg.proposicao "
            "WHERE iniciativa_executivo IS true AND data_apresentacao >= '2023-01-01' AND data_apresentacao < '2027-01-01'"
        )
    ).fetchall()
    assert any("ix_proposicao_executivo_data" in linha[0] for linha in plano)

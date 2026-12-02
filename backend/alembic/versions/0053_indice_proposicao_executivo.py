"""Índice parcial das proposições de iniciativa do Executivo.

O IPLE do mandato em curso conta as proposições do Executivo apresentadas desde o início do mandato. Sem índice, cada
contagem lia a tabela inteira de `leg.proposicao` (cerca de 385 mil linhas, com a ementa) para achar algumas dezenas de
linhas, e a matriz de mandatos e o confronto de dois mandatos levavam cerca de 7 s em produção. O índice cobre só as
linhas do Executivo e fica minúsculo.

Revision ID: 0053
Revises: 0052
"""

from alembic import op

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_proposicao_executivo_data "
        "ON leg.proposicao (data_apresentacao) WHERE iniciativa_executivo IS TRUE"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS leg.ix_proposicao_executivo_data")

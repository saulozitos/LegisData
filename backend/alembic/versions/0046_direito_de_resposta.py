"""Direito de resposta no canal de relatos.

O mesmo canal de "Encontrou uma informação incorreta?" passa a receber o direito de resposta: a pessoa citada (ou quem a
representa) pede para a base registrar a versão dela. A `natureza` separa os dois para a equipe tratar cada um no seu prazo, e
o direito de resposta exige contato (sem ele não há como responder). Continua tabela interna, sem CPF.

Revision ID: 0046
Revises: 0045
"""

from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE etl.relato_erro ADD COLUMN natureza text NOT NULL DEFAULT 'ERRO' "
        "CHECK (natureza IN ('ERRO', 'DIREITO_DE_RESPOSTA'))"
    )
    op.execute(
        "ALTER TABLE etl.relato_erro ADD CONSTRAINT ck_relato_direito_de_resposta_com_contato "
        "CHECK (natureza <> 'DIREITO_DE_RESPOSTA' OR contato IS NOT NULL)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE etl.relato_erro DROP CONSTRAINT ck_relato_direito_de_resposta_com_contato")
    op.execute("ALTER TABLE etl.relato_erro DROP COLUMN natureza")

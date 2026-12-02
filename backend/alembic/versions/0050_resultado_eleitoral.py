"""Resultado de cada candidatura federal e governador (votos e situação), por eleição.

Alimenta "votos na última eleição" e "eleito, aguardando posse". Uma linha por pessoa, eleição e cargo disputado; `turno` é o
último turno disputado pelo candidato (governador pode ir ao segundo) e `votos` são os do turno em que a situação foi apurada.
Situação e votos vêm do TSE; pessoa sem identificador oficial ou nome único no cadastro não ganha linha (nada é ligado por palpite).

Revision ID: 0050
Revises: 0049
"""

from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE core.resultado_eleitoral (
            pessoa_id bigint NOT NULL REFERENCES core.pessoa (id) ON DELETE CASCADE,
            ano_eleicao smallint NOT NULL CHECK (ano_eleicao >= 1994),
            cargo text NOT NULL,
            uf character(2) NOT NULL,
            situacao text NOT NULL,
            votos integer CHECK (votos IS NULL OR votos >= 0),
            turno smallint NOT NULL CHECK (turno IN (1, 2)),
            fonte_id smallint REFERENCES etl.fonte (id),
            atualizado_em timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (pessoa_id, ano_eleicao, cargo)
        )
        """
    )
    op.execute("CREATE INDEX ix_resultado_eleitoral_ano ON core.resultado_eleitoral (ano_eleicao, situacao)")


def downgrade() -> None:
    op.execute("DROP TABLE core.resultado_eleitoral")

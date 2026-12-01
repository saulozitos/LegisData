"""Agenda e pauta do Plenário da Câmara e do Senado.

A pauta e a agenda vêm das duas Casas com atraso de minutos (nenhuma fonte oficial transmite em tempo real) e mudam até a hora
da sessão. Um job diário grava aqui as sessões de cerca de cinco semanas antes e depois de hoje, com os itens da pauta de cada
uma, e a API só lê o banco. `pauta_confirmada` é o que a fonte informa (o Senado marca; a Câmara só publica a pauta quando
existe). Sessão que a fonte deixa de listar dentro da janela é apagada na carga seguinte: a agenda é o retrato de hoje, não
histórico (o histórico das votações está em `leg.votacao`).

Revision ID: 0047
Revises: 0046
"""

from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE leg.sessao_plenario (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            casa text NOT NULL CHECK (casa IN ('CAMARA', 'SENADO')),
            id_externo text NOT NULL,
            inicio timestamptz NOT NULL,
            fim timestamptz,
            situacao text,
            tipo text,
            descricao text,
            local_sessao text,
            url_registro text,
            pauta_confirmada boolean,
            fonte_id smallint REFERENCES etl.fonte (id),
            atualizado_em timestamptz NOT NULL DEFAULT now(),
            UNIQUE (casa, id_externo)
        )
        """
    )
    op.execute("CREATE INDEX ix_sessao_plenario_inicio ON leg.sessao_plenario (inicio)")
    op.execute(
        """
        CREATE TABLE leg.item_pauta_plenario (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            sessao_id bigint NOT NULL REFERENCES leg.sessao_plenario (id) ON DELETE CASCADE,
            ordem integer NOT NULL,
            topico text,
            regime text,
            titulo text NOT NULL,
            tipo_sigla text,
            numero integer,
            ano integer,
            ementa text,
            UNIQUE (sessao_id, ordem)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE leg.item_pauta_plenario")
    op.execute("DROP TABLE leg.sessao_plenario")

"""Licitações da Câmara e do Senado com propostas abertas (PNCP).

O Portal Nacional de Contratações Públicas publica as compras de cada órgão. Um job diário grava aqui as que estão recebendo
propostas, para a tela mostrar o que o Legislativo está contratando e por quanto. O valor estimado `0` do PNCP quer dizer
"não divulgado" (registro de preços, sigilo): é gravado como NULL, nunca como zero real. A tabela é o retrato de hoje: a compra
que deixa de constar como aberta sai na carga seguinte.

Revision ID: 0048
Revises: 0047
"""

from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO etl.fonte (codigo, nome, orgao, url_base, formato, periodicidade) VALUES "
        "('PNCP', 'Portal Nacional de Contratações Públicas (consulta)', 'Ministério da Gestão e da Inovação', "
        "'https://pncp.gov.br/api/consulta/v1', 'JSON', 'DIARIA') ON CONFLICT (codigo) DO NOTHING"
    )
    op.execute(
        """
        CREATE TABLE leg.licitacao (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            numero_controle_pncp text NOT NULL UNIQUE,
            casa text NOT NULL CHECK (casa IN ('CAMARA', 'SENADO')),
            orgao_cnpj text NOT NULL,
            orgao_nome text NOT NULL,
            modalidade text,
            objeto text NOT NULL,
            valor_estimado numeric(16, 2) CHECK (valor_estimado IS NULL OR valor_estimado > 0),
            situacao text,
            publicada_em date,
            abertura_propostas timestamptz,
            encerramento_propostas timestamptz,
            url_origem text,
            fonte_id smallint REFERENCES etl.fonte (id),
            atualizado_em timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX ix_licitacao_encerramento ON leg.licitacao (encerramento_propostas)")


def downgrade() -> None:
    op.execute("DROP TABLE leg.licitacao")
    op.execute("DELETE FROM etl.fonte WHERE codigo = 'PNCP'")

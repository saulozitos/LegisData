"""Foto normalizada do parlamentar (400x500, WebP), servida pela API.

As fotos oficiais chegam em tamanhos e pesos muito diferentes (do Senado, 480x600 e 320 KB; de parte dos deputados, 114x152). O job
diário baixa a foto de cada parlamentar, recorta na proporção 4:5, reduz ou amplia para 400x500 e grava em WebP (cerca de 15 KB):
todas as caras ficam do mesmo tamanho e a tela carrega uma fração dos bytes. A chave é o identificador da foto na Casa de origem
(`CAMARA`: id do deputado; `SENADO`: código do senador), que é o que as telas já têm na URL oficial; `largura_origem` e
`altura_origem` dizem o tamanho do original, para a tela e a equipe saberem quando a foto foi ampliada.

Revision ID: 0052
Revises: 0051
"""

from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE core.foto_normalizada (
            origem text NOT NULL CHECK (origem IN ('CAMARA', 'SENADO')),
            ext_id integer NOT NULL,
            url_origem text NOT NULL,
            largura_origem integer NOT NULL CHECK (largura_origem > 0),
            altura_origem integer NOT NULL CHECK (altura_origem > 0),
            mime text NOT NULL DEFAULT 'image/webp',
            conteudo bytea NOT NULL,
            sha256 character(64) NOT NULL,
            atualizado_em timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (origem, ext_id)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE core.foto_normalizada")

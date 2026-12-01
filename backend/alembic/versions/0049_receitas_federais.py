"""Receitas realizadas da União por mês e origem (Portal da Transparência / SIAFI).

Alimenta o Impostômetro: quanto o governo federal arrecadou no ano, mês a mês, e de que origem (impostos, contribuições,
receita patrimonial...). A fonte é a receita REALIZADA lançada no SIAFI e publicada no Portal da Transparência; as operações de
crédito (dívida nova) não são arrecadação e ficam em origem própria para a tela poder separá-las. O arquivo traz uma linha por
lançamento; a carga grava a soma por (ano, mês, origem, espécie) e troca o ano inteiro a cada execução.

Revision ID: 0049
Revises: 0048
"""

from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None


# origem (como o Portal publica) -> grupo. TRIBUTARIA é o que a tela chama de arrecadação (tributos e contribuições);
# FINANCEIRA é dívida nova e retorno de empréstimos, que não são arrecadação; OUTRAS é o resto da receita da União.
ORIGENS = [
    ("Impostos, Taxas e Contribuições de Melhoria", "TRIBUTARIA"),
    ("Contribuições", "TRIBUTARIA"),
    ("Operações de Crédito", "FINANCEIRA"),
    ("Amortizações de Empréstimos", "FINANCEIRA"),
    ("Receita Patrimonial", "OUTRAS"),
    ("Receita Agropecuária", "OUTRAS"),
    ("Receita Industrial", "OUTRAS"),
    ("Receita de Serviços", "OUTRAS"),
    ("Transferências Correntes", "OUTRAS"),
    ("Transferências de Capital", "OUTRAS"),
    ("Outras Receitas Correntes", "OUTRAS"),
    ("Outras Receitas de Capital", "OUTRAS"),
    ("Alienação de Bens", "OUTRAS"),
    ("Receitas Correntes - a classificar", "OUTRAS"),
    ("Sem informação", "OUTRAS"),
]


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE ref.origem_receita (
            origem text PRIMARY KEY,
            grupo text NOT NULL CHECK (grupo IN ('TRIBUTARIA', 'FINANCEIRA', 'OUTRAS'))
        )
        """
    )
    for origem, grupo in ORIGENS:
        op.execute(
            f"INSERT INTO ref.origem_receita (origem, grupo) VALUES ('{origem}', '{grupo}')"
        )  # nosec B608 - constantes
    op.execute(
        """
        CREATE TABLE eco.receita_federal_mensal (
            ano smallint NOT NULL CHECK (ano >= 1995),
            mes smallint NOT NULL CHECK (mes BETWEEN 1 AND 12),
            origem text NOT NULL,
            especie text NOT NULL,
            valor_realizado numeric(20, 2) NOT NULL,
            fonte_id smallint REFERENCES etl.fonte (id),
            atualizado_em timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (ano, mes, origem, especie)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE eco.receita_federal_mensal")
    op.execute("DROP TABLE ref.origem_receita")

"""Cobertura dos painéis novos (agenda, licitações, arrecadação, eleições) e a nova janela da cota.

A cota parlamentar passou a começar em 2009 (antes 2019). Os painéis novos entram em `ref.cobertura_painel` para a página "Como
atualizamos" mostrar fonte, período e última atualização deles; a data da última carga vem da própria tabela de cada painel
(o serviço lê `atualizado_em`), porque essas cargas não passam pela execução registrada da carga direta.

Revision ID: 0051
Revises: 0050
"""

from alembic import op

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None

NOVOS = [
    ("agenda", "Agenda e pauta do Plenário", "Dados Abertos da Câmara dos Deputados e do Senado Federal", ["CAMARA_API", "SENADO_API"], 2026),
    ("licitacoes", "Licitações do Legislativo", "Portal Nacional de Contratações Públicas (PNCP)", ["PNCP"], 2026),
    ("arrecadacao", "Arrecadação federal (Impostômetro)", "Portal da Transparência (SIAFI)", ["PORTAL_TRANSPARENCIA"], 2019),
    ("eleicoes", "Resultado das eleições", "Tribunal Superior Eleitoral (TSE)", ["TSE"], 2022),
]  # fmt: skip


def upgrade() -> None:
    op.execute("UPDATE ref.cobertura_painel SET inicio_alvo = 2009 WHERE painel = 'gastos'")
    bind = op.get_bind()
    for linha in NOVOS:
        bind.exec_driver_sql("INSERT INTO ref.cobertura_painel VALUES (%s, %s, %s, %s, %s)", linha)


def downgrade() -> None:
    op.execute("DELETE FROM ref.cobertura_painel WHERE painel IN ('agenda', 'licitacoes', 'arrecadacao', 'eleicoes')")
    op.execute("UPDATE ref.cobertura_painel SET inicio_alvo = 2019 WHERE painel = 'gastos'")

"""
Carga das receitas realizadas da União (`eco.receita_federal_mensal`).

Cada carga troca os anos que a extração leu com sucesso; ano que falhou fica como estava (arrecadação de um ano que não
baixou não é zero). Uma extração sem nenhuma linha não apaga nada.
"""

import logging
from typing import Any, Dict, List, Set

from etl.utils.bootstrap import ensure_backend_on_path

ensure_backend_on_path()

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402

logger = logging.getLogger("ReceitasFederaisLoader")

_APAGA_ANO = text("DELETE FROM eco.receita_federal_mensal WHERE ano = :ano")
_INSERE = text(
    """
    INSERT INTO eco.receita_federal_mensal (ano, mes, origem, especie, valor_realizado, fonte_id)
    VALUES (:ano, :mes, :origem, :especie, :valor_realizado, (SELECT id FROM etl.fonte WHERE codigo = 'PORTAL_TRANSPARENCIA'))
    """
)


def carregar(engine: Engine, resultado: Dict[str, Any]) -> Dict[str, int]:
    linhas: List[Dict[str, Any]] = resultado["linhas"]
    anos: Set[int] = {linha["ano"] for linha in linhas}
    if not linhas:
        logger.warning("Receitas federais sem nenhuma linha: o banco não foi alterado.")
        return {"anos": 0, "linhas": 0}
    with engine.begin() as conn:
        for ano in sorted(anos):
            conn.execute(_APAGA_ANO, {"ano": ano})
        conn.execute(_INSERE, linhas)
    return {"anos": len(anos), "linhas": len(linhas)}

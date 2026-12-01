"""
Carga das licitações abertas da Câmara e do Senado (`leg.licitacao`).

É o retrato de hoje: a compra que o PNCP deixou de listar como aberta sai. Ao contrário da agenda do Plenário, uma Casa que
voltou sem nenhuma compra aberta é um resultado válido (o PNCP responde sem conteúdo), então a lista dela fica vazia; só a Casa
que FALHOU na extração (ausente de `licitacoes_por_casa`) não é tocada.
"""

import logging
from typing import Any, Dict, List

from etl.utils.bootstrap import ensure_backend_on_path

ensure_backend_on_path()

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402

logger = logging.getLogger("LicitacoesLoader")

_UPSERT = text(
    """
    INSERT INTO leg.licitacao (numero_controle_pncp, casa, orgao_cnpj, orgao_nome, modalidade, objeto, valor_estimado, situacao,
                               publicada_em, abertura_propostas, encerramento_propostas, url_origem, fonte_id, atualizado_em)
    VALUES (:numero_controle_pncp, :casa, :orgao_cnpj, :orgao_nome, :modalidade, :objeto, :valor_estimado, :situacao,
            :publicada_em, :abertura_propostas, :encerramento_propostas, :url_origem,
            (SELECT id FROM etl.fonte WHERE codigo = 'PNCP'), now())
    ON CONFLICT (numero_controle_pncp) DO UPDATE SET
        casa = EXCLUDED.casa, orgao_cnpj = EXCLUDED.orgao_cnpj, orgao_nome = EXCLUDED.orgao_nome,
        modalidade = EXCLUDED.modalidade, objeto = EXCLUDED.objeto, valor_estimado = EXCLUDED.valor_estimado,
        situacao = EXCLUDED.situacao, publicada_em = EXCLUDED.publicada_em,
        abertura_propostas = EXCLUDED.abertura_propostas, encerramento_propostas = EXCLUDED.encerramento_propostas,
        url_origem = EXCLUDED.url_origem, atualizado_em = now()
    """
)
_APAGA_AS_QUE_SAIRAM = text(
    "DELETE FROM leg.licitacao WHERE casa = :casa AND NOT (numero_controle_pncp = ANY(:vistas))"
)


def carregar(engine: Engine, resultado: Dict[str, Any]) -> Dict[str, int]:
    contagem = {"licitacoes": 0, "removidas": 0, "casas_puladas": 0}
    falhas: List[str] = list(resultado.get("falhas") or [])
    with engine.begin() as conn:
        for casa, licitacoes in resultado["licitacoes_por_casa"].items():
            if casa in falhas:
                contagem["casas_puladas"] += 1
                continue
            for item in licitacoes:
                conn.execute(_UPSERT, item)
                contagem["licitacoes"] += 1
            apagadas = conn.execute(
                _APAGA_AS_QUE_SAIRAM, {"casa": casa, "vistas": [i["numero_controle_pncp"] for i in licitacoes]}
            )
            contagem["removidas"] += int(apagadas.rowcount or 0)
    return contagem

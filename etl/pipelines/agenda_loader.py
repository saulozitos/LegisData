"""
Carga da agenda e da pauta do Plenário (`leg.sessao_plenario`, `leg.item_pauta_plenario`).

A agenda é o retrato de hoje: cada carga troca as sessões da janela extraída, Casa por Casa. Uma Casa que a extração não
conseguiu ler, ou que voltou sem nenhuma sessão, não apaga nada (fonte fora do ar não é "sem sessões"). Sessão que a fonte
deixou de listar dentro da janela sai; a que continua é atualizada pela chave (casa, id_externo) e os itens dela são refeitos.
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List

from etl.utils.bootstrap import ensure_backend_on_path

ensure_backend_on_path()

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402

logger = logging.getLogger("AgendaLoader")

_UPSERT_SESSAO = text(
    """
    INSERT INTO leg.sessao_plenario (casa, id_externo, inicio, fim, situacao, tipo, descricao, local_sessao, url_registro,
                                     pauta_confirmada, fonte_id, atualizado_em)
    VALUES (:casa, :id_externo, :inicio, :fim, :situacao, :tipo, :descricao, :local_sessao, :url_registro,
            :pauta_confirmada, (SELECT id FROM etl.fonte WHERE codigo = :fonte), now())
    ON CONFLICT (casa, id_externo) DO UPDATE SET
        inicio = EXCLUDED.inicio, fim = EXCLUDED.fim, situacao = EXCLUDED.situacao, tipo = EXCLUDED.tipo,
        descricao = EXCLUDED.descricao, local_sessao = EXCLUDED.local_sessao, url_registro = EXCLUDED.url_registro,
        pauta_confirmada = EXCLUDED.pauta_confirmada, fonte_id = EXCLUDED.fonte_id, atualizado_em = now()
    RETURNING id
    """
)
_APAGA_ITENS = text("DELETE FROM leg.item_pauta_plenario WHERE sessao_id = :id")
_INSERE_ITEM = text(
    """
    INSERT INTO leg.item_pauta_plenario (sessao_id, ordem, topico, regime, titulo, tipo_sigla, numero, ano, ementa)
    VALUES (:sessao_id, :ordem, :topico, :regime, :titulo, :tipo_sigla, :numero, :ano, :ementa)
    ON CONFLICT (sessao_id, ordem) DO NOTHING
    """
)
_APAGA_SESSOES_QUE_SUMIRAM = text(
    """
    DELETE FROM leg.sessao_plenario
    WHERE casa = :casa AND inicio >= :inicio AND inicio < :fim_exclusivo AND NOT (id_externo = ANY(:vistas))
    """
)
_FONTE_DA_CASA = {"CAMARA": "CAMARA_API", "SENADO": "SENADO_API"}


def carregar(engine: Engine, resultado: Dict[str, Any]) -> Dict[str, int]:
    inicio = datetime.fromisoformat(resultado["inicio"] + "T00:00:00-03:00")
    fim_exclusivo = datetime.fromisoformat(resultado["fim"] + "T00:00:00-03:00") + timedelta(days=1)
    contagem = {"sessoes": 0, "itens": 0, "removidas": 0, "casas_puladas": 0}
    with engine.begin() as conn:
        for casa, sessoes in resultado["sessoes_por_casa"].items():
            if not sessoes:
                logger.warning("Agenda do Plenário (%s) veio vazia: nada foi alterado.", casa)
                contagem["casas_puladas"] += 1
                continue
            vistas: List[str] = []
            for sessao in sessoes:
                id_sessao = conn.execute(
                    _UPSERT_SESSAO,
                    {**{k: v for k, v in sessao.items() if k != "itens"}, "fonte": _FONTE_DA_CASA[casa]},
                ).scalar_one()
                vistas.append(sessao["id_externo"])
                conn.execute(_APAGA_ITENS, {"id": id_sessao})
                for item in sessao["itens"]:
                    conn.execute(_INSERE_ITEM, {**item, "sessao_id": id_sessao})
                    contagem["itens"] += 1
                contagem["sessoes"] += 1
            apagadas = conn.execute(
                _APAGA_SESSOES_QUE_SUMIRAM,
                {"casa": casa, "inicio": inicio, "fim_exclusivo": fim_exclusivo, "vistas": vistas},
            )
            contagem["removidas"] += int(apagadas.rowcount or 0)
    return contagem

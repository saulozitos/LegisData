"""Agenda e pauta do Plenário da Câmara e do Senado, lidas de `leg.sessao_plenario` (carga diária, ver o ETL)."""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.core.errors import ErroDeDominio
from sqlalchemy import text
from sqlalchemy.orm import Session

CASAS = {"CAMARA": "CAMARA", "SENADO": "SENADO"}
JANELA_MAXIMA_EM_DIAS = 92
FUSO_BRASIL = timezone(timedelta(hours=-3))

_SESSOES_SQL = text(
    """
    SELECT s.id, s.casa, s.id_externo, s.inicio, s.fim, s.situacao, s.tipo, s.descricao, s.local_sessao, s.url_registro,
           s.pauta_confirmada, s.atualizado_em
    FROM leg.sessao_plenario s
    WHERE s.inicio >= :inicio AND s.inicio < :fim_exclusivo AND (CAST(:casa AS text) IS NULL OR s.casa = CAST(:casa AS text))
    ORDER BY s.inicio, s.casa, s.id
    """
)

# a proposição da base com a mesma numeração (a de menor uid, se houver mais de uma), para o item abrir a votação dela
_ITENS_SQL = text(
    """
    SELECT i.sessao_id, i.ordem, i.topico, i.regime, i.titulo, i.ementa, i.tipo_sigla, i.numero, i.ano,
           (SELECT min(p.uid::text) FROM leg.proposicao p
             WHERE p.tipo_codigo = i.tipo_sigla AND p.numero = i.numero AND p.ano = i.ano) AS proposicao_id
    FROM leg.item_pauta_plenario i WHERE i.sessao_id = ANY(:ids) ORDER BY i.sessao_id, i.ordem
    """
)


def _hoje() -> date:
    return datetime.now(FUSO_BRASIL).date()


def agenda_do_plenario(
    db: Session, casa: Optional[str], de: Optional[date], ate: Optional[date], hoje: Optional[date] = None
) -> Dict[str, Any]:
    """Sessões do Plenário no período (padrão: uma semana atrás até quatro semanas à frente) com a pauta de cada uma."""
    hoje = hoje or _hoje()
    chave = (casa or "ALL").strip().upper()
    if chave != "ALL" and chave not in CASAS:
        raise ErroDeDominio(422, "Casa inválida. Use ALL, CAMARA ou SENADO.")
    inicio = de or hoje - timedelta(days=7)
    fim = ate or hoje + timedelta(days=28)
    if inicio > fim:
        raise ErroDeDominio(422, "A data inicial não pode ser maior que a final.")
    if (fim - inicio).days > JANELA_MAXIMA_EM_DIAS:
        raise ErroDeDominio(422, f"O período pode ter no máximo {JANELA_MAXIMA_EM_DIAS} dias.")
    limites = {
        "inicio": datetime.combine(inicio, datetime.min.time(), tzinfo=FUSO_BRASIL),
        "fim_exclusivo": datetime.combine(fim + timedelta(days=1), datetime.min.time(), tzinfo=FUSO_BRASIL),
        "casa": None if chave == "ALL" else chave,
    }
    sessoes = [dict(r) for r in db.execute(_SESSOES_SQL, limites).mappings()]
    itens_por_sessao: Dict[int, List[Dict[str, Any]]] = {}
    if sessoes:
        for r in db.execute(_ITENS_SQL, {"ids": [s["id"] for s in sessoes]}).mappings():
            itens_por_sessao.setdefault(r["sessao_id"], []).append(
                {
                    "ordem": r["ordem"],
                    "topico": r["topico"],
                    "regime": r["regime"],
                    "titulo": r["titulo"],
                    "ementa": r["ementa"],
                    "proposicao_id": r["proposicao_id"],
                }
            )
    atualizado = max((s["atualizado_em"] for s in sessoes), default=None)
    return {
        "inicio": inicio.isoformat(),
        "fim": fim.isoformat(),
        "casa": chave,
        "atualizado_em": atualizado.isoformat() if atualizado else None,
        "sessoes": [
            {
                "id": s["id"],
                "casa": s["casa"],
                "inicio": s["inicio"].astimezone(FUSO_BRASIL).isoformat(),
                "fim": s["fim"].astimezone(FUSO_BRASIL).isoformat() if s["fim"] else None,
                "situacao": s["situacao"],
                "tipo": s["tipo"],
                "descricao": s["descricao"],
                "local": s["local_sessao"],
                "url_registro": s["url_registro"],
                "pauta_confirmada": s["pauta_confirmada"],
                "itens": itens_por_sessao.get(s["id"], []),
            }
            for s in sessoes
        ],
        "aviso": (
            "A agenda e a pauta vêm das duas Casas com atraso de minutos e podem mudar até a hora da sessão; nenhuma fonte "
            "oficial transmite em tempo real. Sessão sem pauta publicada aparece sem itens."
        ),
    }


_LICITACOES_SQL = text(
    """
    SELECT casa, numero_controle_pncp, orgao_nome, modalidade, objeto, valor_estimado, situacao, publicada_em,
           abertura_propostas, encerramento_propostas, url_origem, atualizado_em
    FROM leg.licitacao
    WHERE CAST(:casa AS text) IS NULL OR casa = CAST(:casa AS text)
    ORDER BY encerramento_propostas NULLS LAST, numero_controle_pncp
    """
)


def licitacoes_abertas(db: Session, casa: Optional[str]) -> Dict[str, Any]:
    """Licitações da Câmara e do Senado com propostas abertas, as que encerram primeiro na frente (PNCP, carga diária)."""
    chave = (casa or "ALL").strip().upper()
    if chave != "ALL" and chave not in CASAS:
        raise ErroDeDominio(422, "Casa inválida. Use ALL, CAMARA ou SENADO.")
    linhas = [dict(r) for r in db.execute(_LICITACOES_SQL, {"casa": None if chave == "ALL" else chave}).mappings()]
    atualizado = max((r["atualizado_em"] for r in linhas), default=None)
    return {
        "casa": chave,
        "atualizado_em": atualizado.isoformat() if atualizado else None,
        "licitacoes": [
            {
                "numero_controle_pncp": r["numero_controle_pncp"],
                "casa": r["casa"],
                "orgao": r["orgao_nome"],
                "modalidade": r["modalidade"],
                "objeto": r["objeto"],
                # valor estimado ausente = "não divulgado" (registro de preços, sigilo), nunca zero
                "valor_estimado": float(r["valor_estimado"]) if r["valor_estimado"] is not None else None,
                "situacao": r["situacao"],
                "publicada_em": r["publicada_em"].isoformat() if r["publicada_em"] else None,
                "abertura_propostas": (
                    r["abertura_propostas"].astimezone(FUSO_BRASIL).isoformat() if r["abertura_propostas"] else None
                ),
                "encerramento_propostas": (
                    r["encerramento_propostas"].astimezone(FUSO_BRASIL).isoformat()
                    if r["encerramento_propostas"]
                    else None
                ),
                "url_origem": r["url_origem"],
            }
            for r in linhas
        ],
    }

"""Resultado das candidaturas de uma pessoa (votos e situação por eleição), lido de `core.resultado_eleitoral`."""

from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

_SQL = text(
    """
    SELECT ano_eleicao, cargo, uf, situacao, votos, turno FROM core.resultado_eleitoral
    WHERE pessoa_id = :p ORDER BY ano_eleicao DESC, cargo
    """
)
# posse dos eleitos (Constituição): presidente e governador em 1º de janeiro; deputados federais e senadores em 1º de fevereiro
_MES_DA_POSSE = {"GOVERNADOR": 1, "PRESIDENTE": 1, "DEPUTADO_FEDERAL": 2, "SENADOR": 2}


def _eleito(situacao: str) -> bool:
    return situacao.upper().startswith("ELEITO")


def posse_prevista(ano_eleicao: int, cargo: str) -> Optional[date]:
    mes = _MES_DA_POSSE.get(cargo)
    return date(ano_eleicao + 1, mes, 1) if mes else None


def resultados_da_pessoa(db: Session, pessoa_ids: List[int], hoje: Optional[date] = None) -> List[Dict[str, Any]]:
    """Uma linha por eleição e cargo. `aguardando_posse` só vale para eleito cuja posse ainda não chegou."""
    hoje = hoje or date.today()
    if not pessoa_ids:
        return []
    saida: List[Dict[str, Any]] = []
    for pessoa_id in pessoa_ids:
        for r in db.execute(_SQL, {"p": pessoa_id}).mappings():
            posse = posse_prevista(int(r["ano_eleicao"]), str(r["cargo"]))
            saida.append(
                {
                    "ano_eleicao": int(r["ano_eleicao"]),
                    "cargo": r["cargo"],
                    "uf": r["uf"],
                    "situacao": r["situacao"],
                    "votos": int(r["votos"]) if r["votos"] is not None else None,
                    "turno": int(r["turno"]),
                    "eleito": _eleito(str(r["situacao"])),
                    "posse_prevista": posse.isoformat() if posse else None,
                    "aguardando_posse": bool(_eleito(str(r["situacao"])) and posse is not None and posse > hoje),
                }
            )
    return sorted(saida, key=lambda x: (-x["ano_eleicao"], x["cargo"]))

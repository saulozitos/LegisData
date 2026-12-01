from datetime import date
from typing import Any, Dict, Optional

from app.core.database import get_db
from app.services import agenda_service
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

router = APIRouter()


@router.get("/plenario", response_model=Dict[str, Any])
def agenda_do_plenario(
    casa: Optional[str] = Query("ALL", max_length=10, description="ALL, CAMARA ou SENADO"),
    de: Optional[date] = Query(None, description="Primeiro dia (padrão: uma semana atrás)"),
    ate: Optional[date] = Query(
        None, description="Último dia (padrão: quatro semanas à frente; no máximo 92 dias de período)"
    ),
    db: Session = Depends(get_db),
):
    """Sessões do Plenário da Câmara e do Senado (agendadas, em andamento e encerradas) com a pauta de cada uma."""
    return agenda_service.agenda_do_plenario(db, casa, de, ate)


@router.get("/licitacoes", response_model=Dict[str, Any])
def licitacoes_abertas(
    casa: Optional[str] = Query("ALL", max_length=10, description="ALL, CAMARA ou SENADO"),
    db: Session = Depends(get_db),
):
    """Licitações da Câmara e do Senado com propostas abertas (PNCP), as que encerram primeiro na frente."""
    return agenda_service.licitacoes_abertas(db, casa)

from app.api.v1.agenda import router as agenda_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.attendance import router as attendance_router
from app.api.v1.cidadania import router as cidadania_router
from app.api.v1.cobertura import router as cobertura_router
from app.api.v1.economic import router as economic_router
from app.api.v1.emendas import router as emendas_router
from app.api.v1.executivo import router as executivo_router
from app.api.v1.feedback import router as feedback_router
from app.api.v1.fotos import router as fotos_router
from app.api.v1.legislative import router as legislative_router
from app.api.v1.parties import router as parties_router
from app.api.v1.politicians import router as politicians_router
from fastapi import APIRouter

api_router = APIRouter()
api_router.include_router(politicians_router, prefix="/politicians", tags=["Políticos & Mandatos"])
api_router.include_router(parties_router, prefix="/parties", tags=["Partidos Políticos"])
api_router.include_router(economic_router, prefix="/economic", tags=["Indicadores Macroeconômicos"])
api_router.include_router(analytics_router, prefix="/analytics", tags=["Cruzamentos Analíticos"])
api_router.include_router(legislative_router, prefix="/legislative", tags=["Atividade Legislativa"])
api_router.include_router(cidadania_router, prefix="/cidadania", tags=["Cidadania Ativa & Consultas"])
api_router.include_router(executivo_router, prefix="/executivo", tags=["Raio-X do Executivo"])
api_router.include_router(emendas_router, prefix="/emendas", tags=["Emendas Orçamentárias"])
api_router.include_router(attendance_router, prefix="/attendance", tags=["Presença & Faltas"])
api_router.include_router(cobertura_router, prefix="/cobertura", tags=["Cobertura dos dados"])
api_router.include_router(feedback_router, prefix="/feedback", tags=["Relatos de erro"])
api_router.include_router(agenda_router, prefix="/agenda", tags=["Agenda do Plenário"])
api_router.include_router(fotos_router, prefix="/fotos", tags=["Fotos dos parlamentares"])

"""
Licitações da Câmara dos Deputados e do Senado Federal com propostas abertas, do PNCP (Portal Nacional de Contratações Públicas).

Endpoint de consulta pública `/v1/contratacoes/proposta` (sem credencial), filtrado pelo CNPJ de cada Casa. O PNCP responde
corpo vazio quando não há compra aberta: isso é "nenhuma licitação aberta", não falha. O valor estimado `0` é "não divulgado".
"""

import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from etl.utils.http_client import HttpClient, HttpError

logger = logging.getLogger("LicitacoesExtractor")

BASE_PNCP = "https://pncp.gov.br/api/consulta/v1"
CASAS = {"CAMARA": "00530352000159", "SENADO": "00530493000171"}  # CNPJ de cada Casa no PNCP
TAMANHO_DA_PAGINA = 50
MAXIMO_DE_PAGINAS = 20
FUSO_BRASIL = timezone(timedelta(hours=-3))


def _texto(valor: Any) -> Optional[str]:
    texto = " ".join(str(valor).split()) if valor is not None else ""
    return texto or None


def _instante(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(valor).replace(tzinfo=FUSO_BRASIL).isoformat()
    except ValueError:
        return None


def _data(valor: Optional[str]) -> Optional[str]:
    return valor[:10] if valor and len(valor) >= 10 else None


def licitacao(casa: str, bruta: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Registro normalizado, ou None se faltar o número de controle ou o objeto."""
    controle, objeto = _texto(bruta.get("numeroControlePNCP")), _texto(bruta.get("objetoCompra"))
    orgao = bruta.get("orgaoEntidade") or {}
    if not controle or not objeto or not orgao.get("cnpj"):
        return None
    try:
        valor = float(bruta.get("valorTotalEstimado") or 0)
    except (TypeError, ValueError):
        valor = 0.0
    return {
        "numero_controle_pncp": controle,
        "casa": casa,
        "orgao_cnpj": str(orgao["cnpj"]),
        "orgao_nome": _texto(orgao.get("razaoSocial")) or casa,
        "modalidade": _texto(bruta.get("modalidadeNome")),
        "objeto": objeto,
        "valor_estimado": round(valor, 2) if valor > 0 else None,  # 0 do PNCP = não divulgado
        "situacao": _texto(bruta.get("situacaoCompraNome")),
        "publicada_em": _data(bruta.get("dataPublicacaoPncp")),
        "abertura_propostas": _instante(bruta.get("dataAberturaProposta")),
        "encerramento_propostas": _instante(bruta.get("dataEncerramentoProposta")),
        "url_origem": _texto(bruta.get("linkSistemaOrigem")) or _texto(bruta.get("linkProcessoEletronico")),
    }


class LicitacoesExtractor:
    def __init__(self, http: Optional[HttpClient] = None):
        self.http = http or HttpClient(timeout=30.0, max_retries=3, min_interval=0.3)

    def abertas_da_casa(self, casa: str, ate: date) -> List[Dict[str, Any]]:
        encontradas: List[Dict[str, Any]] = []
        for pagina in range(1, MAXIMO_DE_PAGINAS + 1):
            url = (
                f"{BASE_PNCP}/contratacoes/proposta?dataFinal={ate:%Y%m%d}&cnpj={CASAS[casa]}"
                f"&pagina={pagina}&tamanhoPagina={TAMANHO_DA_PAGINA}"
            )
            try:
                corpo = self.http.get_bytes(url, headers={"Accept": "application/json"})
            except HttpError as erro:
                if erro.status == 204:  # sem conteúdo: nenhuma compra aberta
                    return encontradas
                raise
            if not corpo.strip():  # o PNCP responde corpo vazio quando não há compra aberta
                return encontradas
            try:
                resposta = json.loads(corpo.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as erro:
                raise HttpError(url, None, f"JSON inválido: {erro}") from erro
            for bruta in resposta.get("data") or []:
                item = licitacao(casa, bruta)
                if item:
                    encontradas.append(item)
            if not resposta.get("paginasRestantes"):
                return encontradas
        logger.warning("PNCP (%s): mais de %d páginas; o resto ficou de fora.", casa, MAXIMO_DE_PAGINAS)
        return encontradas

    def run(self, hoje: Optional[date] = None) -> Dict[str, Any]:
        hoje = hoje or datetime.now(FUSO_BRASIL).date()
        por_casa: Dict[str, List[Dict[str, Any]]] = {}
        falhas: List[str] = []
        for casa in CASAS:
            try:
                por_casa[casa] = self.abertas_da_casa(casa, hoje + timedelta(days=365))
            except (HttpError, KeyError, TypeError, AttributeError) as erro:
                logger.error("Licitações (%s) falharam: %s", casa, erro)
                falhas.append(casa)
        return {"gerado_em": hoje.isoformat(), "licitacoes_por_casa": por_casa, "falhas": falhas}

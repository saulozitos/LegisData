"""
Agenda e pauta do Plenário da Câmara e do Senado, de cerca de cinco semanas antes a cinco semanas depois de hoje.

Fontes oficiais (dados abertos, sem credencial):
- Câmara: `/eventos` filtrado nas sessões deliberativas do Plenário e `/eventos/{id}/pauta` (itens com o regime e a proposição);
- Senado: `/plenario/agenda/mes/{AAAAMMDD}` (sessões do mês com a pauta de matérias e a situação).

Nenhuma das duas transmite em tempo real: a pauta pode mudar até a hora da sessão. A extração só descreve o que a fonte
publicou naquele momento; sessão sem pauta fica sem itens (nunca uma pauta suposta).
"""

import logging
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

from etl.utils.http_client import HttpClient, HttpError

logger = logging.getLogger("AgendaPlenarioExtractor")

BASE_CAMARA = "https://dadosabertos.camara.leg.br/api/v2"
BASE_SENADO = "https://legis.senado.leg.br/dadosabertos"
FUSO_BRASIL = timezone(timedelta(hours=-3))  # sem horário de verão desde 2019
COD_TIPO_EVENTO_SESSAO_DELIBERATIVA = 110
DIAS_ANTES = 35
DIAS_DEPOIS = 35
SIGLAS_NUMERADAS = re.compile(r"^([A-Za-z]+)\s*(\d+)\s*/\s*(\d{4})$")


def _como_lista(valor: Any) -> List[Any]:
    if valor is None:
        return []
    return valor if isinstance(valor, list) else [valor]


def _texto(valor: Any) -> Optional[str]:
    texto = " ".join(str(valor).split()) if valor is not None else ""
    return texto or None


def _instante(data: Optional[str], hora: Optional[str] = None) -> Optional[str]:
    """ISO com o fuso de Brasília; a Câmara manda `AAAA-MM-DDTHH:MM`, o Senado a data e a hora separadas."""
    if not data:
        return None
    bruto = data if "T" in data else f"{data}T{(hora or '00:00')[:5]}"
    try:
        return datetime.fromisoformat(bruto).replace(tzinfo=FUSO_BRASIL).isoformat()
    except ValueError:
        return None


def _numerado(titulo: Optional[str]) -> Dict[str, Any]:
    """('PL', 215, 2015) de "PL 215/2015"; sem numeração reconhecível, tudo vazio."""
    achado = SIGLAS_NUMERADAS.match(titulo or "")
    if not achado:
        return {"tipo_sigla": None, "numero": None, "ano": None}
    return {"tipo_sigla": achado.group(1).upper(), "numero": int(achado.group(2)), "ano": int(achado.group(3))}


def sessao_da_camara(evento: Dict[str, Any], pauta: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    inicio = _instante(evento.get("dataHoraInicio"))
    if not evento.get("id") or inicio is None:
        return None
    itens = []
    for item in pauta:
        titulo = _texto(item.get("titulo"))
        if not titulo:
            continue
        proposicao = item.get("proposicao_") or {}
        itens.append(
            {
                "ordem": int(item.get("ordem") or len(itens) + 1),
                "topico": _texto(item.get("topico")),
                "regime": _texto(item.get("regime")),
                "titulo": titulo,
                **_numerado(titulo),
                "ementa": _texto(proposicao.get("ementa")),
            }
        )
    return {
        "casa": "CAMARA",
        "id_externo": str(evento["id"]),
        "inicio": inicio,
        "fim": _instante(evento.get("dataHoraFim")),
        "situacao": _texto(evento.get("situacao")),
        "tipo": _texto(evento.get("descricaoTipo")),
        "descricao": _texto(evento.get("descricao")),
        "local_sessao": _texto((evento.get("localCamara") or {}).get("nome")),
        "url_registro": _texto(evento.get("urlRegistro")),
        "pauta_confirmada": True if itens else None,
        "itens": itens,
    }


def sessao_do_senado(sessao: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    inicio = _instante(sessao.get("Data"), sessao.get("Hora"))
    if not sessao.get("CodigoSessao") or inicio is None:
        return None
    itens = []
    for ordem, materia in enumerate(_como_lista((sessao.get("Materias") or {}).get("Materia")), start=1):
        titulo = _texto(materia.get("DescricaoIdentificacaoMateria")) or _texto(materia.get("Identificacao"))
        if not titulo:
            continue
        itens.append(
            {
                "ordem": ordem,
                "topico": None,
                "regime": None,
                "titulo": titulo,
                **_numerado(titulo),
                "ementa": _texto(materia.get("Ementa")),
            }
        )
    confirmada = _texto(sessao.get("PautaConfirmada"))
    return {
        "casa": "SENADO",
        "id_externo": str(sessao["CodigoSessao"]),
        "inicio": inicio,
        "fim": None,
        "situacao": _texto(sessao.get("SituacaoSessao")),
        "tipo": _texto(sessao.get("TipoSessao")),
        "descricao": _texto(sessao.get("NumeroSessao")),
        "local_sessao": _texto(sessao.get("LocalSessao")),
        "url_registro": None,
        "pauta_confirmada": None if confirmada is None else confirmada.lower().startswith("s"),
        "itens": itens,
    }


def _meses_da_janela(inicio: date, fim: date) -> List[date]:
    meses, atual = [], inicio.replace(day=1)
    while atual <= fim:
        meses.append(atual)
        atual = (atual.replace(day=28) + timedelta(days=4)).replace(day=1)
    return meses


class AgendaPlenarioExtractor:
    def __init__(self, http: Optional[HttpClient] = None):
        self.http = http or HttpClient(timeout=25.0, max_retries=3, min_interval=0.2)

    def sessoes_da_camara(self, inicio: date, fim: date) -> List[Dict[str, Any]]:
        url = (
            f"{BASE_CAMARA}/eventos?dataInicio={inicio.isoformat()}&dataFim={fim.isoformat()}"
            f"&codTipoEvento={COD_TIPO_EVENTO_SESSAO_DELIBERATIVA}&itens=100&ordem=ASC&ordenarPor=dataHoraInicio"
        )
        sessoes = []
        for evento in self.http.get_json(url).get("dados") or []:
            orgaos = [str(o.get("sigla") or "").upper() for o in evento.get("orgaos") or []]
            if "PLEN" not in orgaos:  # só o Plenário (comissões também fazem "sessão deliberativa")
                continue
            pauta = self.http.get_json(f"{BASE_CAMARA}/eventos/{evento['id']}/pauta").get("dados") or []
            sessao = sessao_da_camara(evento, pauta)
            if sessao:
                sessoes.append(sessao)
        return sessoes

    def sessoes_do_senado(self, inicio: date, fim: date) -> List[Dict[str, Any]]:
        sessoes = []
        for mes in _meses_da_janela(inicio, fim):
            dados = self.http.get_json(f"{BASE_SENADO}/plenario/agenda/mes/{mes:%Y%m%d}.json")
            lista = ((dados.get("AgendaPlenario") or {}).get("Sessoes") or {}).get("Sessao")
            for bruta in _como_lista(lista):
                if (
                    str(bruta.get("Casa") or "SF").upper() != "SF"
                ):  # sessões do Congresso (CN) ficam de fora desta lista
                    continue
                sessao = sessao_do_senado(bruta)
                if sessao and inicio <= datetime.fromisoformat(sessao["inicio"]).date() <= fim:
                    sessoes.append(sessao)
        return sessoes

    def run(self, hoje: Optional[date] = None) -> Dict[str, Any]:
        hoje = hoje or datetime.now(FUSO_BRASIL).date()
        inicio, fim = hoje - timedelta(days=DIAS_ANTES), hoje + timedelta(days=DIAS_DEPOIS)
        por_casa: Dict[str, List[Dict[str, Any]]] = {}
        falhas: List[str] = []
        for casa, buscar in (("CAMARA", self.sessoes_da_camara), ("SENADO", self.sessoes_do_senado)):
            try:
                por_casa[casa] = buscar(inicio, fim)
            except (HttpError, ValueError, KeyError, TypeError) as erro:
                logger.error("Agenda do Plenário (%s) falhou: %s", casa, erro)
                falhas.append(casa)
        return {"inicio": inicio.isoformat(), "fim": fim.isoformat(), "sessoes_por_casa": por_casa, "falhas": falhas}


def todas(resultado: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    for sessoes in resultado["sessoes_por_casa"].values():
        yield from sessoes

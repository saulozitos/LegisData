"""
Resultado das candidaturas a Deputado Federal, Senador e Governador de um ano (situação e votos), do TSE.

Fontes: `consulta_cand/consulta_cand_{ano}.zip` (situação final: ELEITO, ELEITO POR QP, ELEITO POR MEDIA, SUPLENTE, NÃO ELEITO...)
e `votacao_candidato_munzona/votacao_candidato_munzona_{ano}.zip` (votos por município e zona, somados por candidato). Os votos vêm só
dos arquivos por UF (o consolidado `*_BRASIL.csv` repetiria todos e pesa gigabytes). Candidato a Governador que foi ao segundo turno
fica com a situação e os votos do segundo turno. A ligação ao parlamentar é a de `casar_candidatos` (CPF; nome e nascimento; nome e UF),
e o que é ambíguo fica de fora.
"""

import logging
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import pandas as pd

from etl.config import PROCESSED_DATA_DIR
from etl.extractors.tse_core import (
    TSE_RAW_DIR,
    Politico,
    baixar,
    carregar_universo,
    casar_candidatos,
    fonte,
    ler_candidatos,
    ler_csv_zip,
)
from etl.utils.io_utils import write_json_if_valid
from etl.utils.provenance import mark_official

logger = logging.getLogger("TSEResultadosExtractor")

CARGOS = {"DEPUTADO FEDERAL": "DEPUTADO_FEDERAL", "SENADOR": "SENADOR", "GOVERNADOR": "GOVERNADOR"}
SAIDA = "resultados_eleitorais.json"
MEMBROS_POR_UF = r"_[A-Z]{2}\.csv$"  # `_BR.csv` (presidente) e os 27 por UF; nunca `_BRASIL.csv`


def _inteiro(valor: Any) -> Optional[int]:
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return None


def situacoes_finais(blocos: Iterable[pd.DataFrame]) -> Dict[str, Tuple[int, str]]:
    """{SQ_CANDIDATO: (último turno, situação nesse turno)}: o candidato aparece uma vez por turno que disputou."""
    finais: Dict[str, Tuple[int, str]] = {}
    for bloco in blocos:
        for sq, turno, situacao in zip(bloco["SQ_CANDIDATO"], bloco["NR_TURNO"], bloco["DS_SIT_TOT_TURNO"]):
            numero = _inteiro(turno) or 1
            atual = finais.get(str(sq))
            if atual is None or numero > atual[0]:
                finais[str(sq)] = (numero, " ".join(str(situacao).split()))
    return finais


def somar_votos(blocos: Iterable[pd.DataFrame]) -> Dict[Tuple[str, int], int]:
    """{(SQ_CANDIDATO, turno): votos nominais somados em todos os municípios e zonas}."""
    soma: Dict[Tuple[str, int], int] = defaultdict(int)
    for bloco in blocos:
        for sq, turno, votos in zip(bloco["SQ_CANDIDATO"], bloco["NR_TURNO"], bloco["QT_VOTOS_NOMINAIS"]):
            numero = _inteiro(votos)
            if numero is not None and numero >= 0:
                soma[(str(sq), _inteiro(turno) or 1)] += numero
    return soma


class TSEResultadosExtractor:
    def __init__(self, processed_dir: Path = PROCESSED_DATA_DIR, raw_dir: Path = TSE_RAW_DIR):
        self.data_dir = processed_dir
        self.raw_dir = raw_dir

    def _ano(self, ano: int, universo: Sequence[Politico], force: bool) -> List[Dict[str, Any]]:
        cand_zip = baixar("consulta_cand", f"consulta_cand_{ano}.zip", self.raw_dir, force)
        votos_zip = baixar("votacao_candidato_munzona", f"votacao_candidato_munzona_{ano}.zip", self.raw_dir, force)
        if not cand_zip or not votos_zip:
            logger.warning("Eleição %s sem arquivos completos no TSE: ignorada.", ano)
            return []
        candidatos = ler_candidatos(cand_zip)
        casamento = casar_candidatos(universo, candidatos)
        finais = situacoes_finais(
            ler_csv_zip(cand_zip, usecols=lambda c: c in {"SQ_CANDIDATO", "NR_TURNO", "DS_SIT_TOT_TURNO"})
        )
        votos = somar_votos(
            ler_csv_zip(
                votos_zip,
                membros=MEMBROS_POR_UF,
                usecols=lambda c: c in {"SQ_CANDIDATO", "NR_TURNO", "QT_VOTOS_NOMINAIS"},
            )
        )
        por_chave = {p.chave: p for p in universo}
        origem = f"{fonte('consulta_cand', f'consulta_cand_{ano}.zip')} + votacao_candidato_munzona_{ano}.zip"
        registros: List[Dict[str, Any]] = []
        for chave, idx in casamento.casados.items():
            linha = candidatos.iloc[idx]
            cargo = CARGOS.get(str(linha["DS_CARGO"]).strip().upper())
            sq = str(linha["SQ_CANDIDATO"])
            if cargo is None or sq not in finais:
                continue
            turno, situacao = finais[sq]
            if not situacao or situacao.startswith("#"):  # "#NULO": o TSE ainda não apurou
                continue
            registros.append(
                mark_official(
                    {
                        **por_chave[chave].identificadores(),
                        "ano_eleicao": ano,
                        "cargo": cargo,
                        "uf": str(linha["SG_UF"]).strip().upper(),
                        "situacao": situacao,
                        "turno": turno if turno in (1, 2) else 1,
                        "votos": votos.get((sq, turno)),  # sem votação publicada fica vazio (nunca zero)
                    },
                    origem,
                )
            )
        logger.info("[%s] %d resultados entre %d políticos casados.", ano, len(registros), len(casamento.casados))
        return registros

    def run(
        self,
        anos: Optional[Iterable[int]] = None,
        universo: Optional[Sequence[Politico]] = None,
        force: bool = False,
    ) -> List[Dict[str, Any]]:
        universo = universo if universo is not None else carregar_universo(self.data_dir)
        resultados: List[Dict[str, Any]] = []
        for ano in anos or (2022, 2026):
            resultados.extend(self._ano(int(ano), universo, force))
        resultados.sort(key=lambda r: (r["ano_eleicao"], r["nome_eleitoral"], r["cargo"]))
        if write_json_if_valid(self.data_dir / SAIDA, resultados):
            logger.info("%d resultados eleitorais salvos em %s.", len(resultados), SAIDA)
        else:
            logger.warning("Nenhum resultado obtido: %s preservado.", SAIDA)
        return resultados

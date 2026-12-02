"""
Receitas realizadas da União por mês, origem e espécie (Portal da Transparência, dados do SIAFI).

Fonte: `https://portaldatransparencia.gov.br/download-de-dados/receitas/{ano}` (zip anual com um CSV de uma linha por
lançamento, de dezenas de MB). A extração soma `VALOR REALIZADO` por (ano, mês da data de lançamento, origem, espécie): o arquivo
processado fica pequeno e a carga não precisa do CSV. Ano que não baixa ou volta vazio é falha (não vira "arrecadação zero").
"""

import io
import logging
import zipfile
from collections import defaultdict
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from etl.utils.http_client import HttpClient, HttpError

logger = logging.getLogger("ReceitasFederaisExtractor")

URL_ANO = "https://portaldatransparencia.gov.br/download-de-dados/receitas/{ano}"
PRIMEIRO_ANO = 2019
TETO_DO_DOWNLOAD = 400 * 1024 * 1024
TETO_DO_CSV = 2 * 1024 * 1024 * 1024
COLUNAS = {"ORIGEM RECEITA", "ESPÉCIE RECEITA", "VALOR REALIZADO", "DATA LANÇAMENTO"}


def _valor(texto: Any) -> Optional[float]:
    """'1.234,56' ou '1234,56' em reais; vazio ou inválido é None (nunca zero)."""
    bruto = str(texto if texto is not None else "").strip().replace(".", "").replace(",", ".")
    try:
        return float(bruto)
    except ValueError:
        return None


def somar_blocos(blocos: Iterable[pd.DataFrame], ano: int) -> Dict[Tuple[int, str, str], float]:
    """{(mês, origem, espécie): soma} dos lançamentos do ano; linha sem data, sem valor ou de outro ano fica de fora."""
    soma: Dict[Tuple[int, str, str], float] = defaultdict(float)
    for bloco in blocos:
        for origem, especie, valor, data in zip(
            bloco["ORIGEM RECEITA"], bloco["ESPÉCIE RECEITA"], bloco["VALOR REALIZADO"], bloco["DATA LANÇAMENTO"]
        ):
            numero = _valor(valor)
            partes = str(data).split("/")
            if numero is None or len(partes) != 3 or not partes[1].isdigit() or partes[2] != str(ano):
                continue
            mes = int(partes[1])
            if not 1 <= mes <= 12:
                continue
            soma[(mes, " ".join(str(origem).split()), " ".join(str(especie).split()))] += numero
    return soma


class ReceitasFederaisExtractor:
    def __init__(self, http: Optional[HttpClient] = None):
        self.http = http or HttpClient(timeout=120.0, max_retries=3, min_interval=1.0)

    def ano(self, ano: int) -> List[Dict[str, Any]]:
        conteudo = self.http.get_bytes(URL_ANO.format(ano=ano), max_bytes=TETO_DO_DOWNLOAD)
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            membro = z.infolist()[0]
            if membro.file_size > TETO_DO_CSV:
                raise ValueError(f"CSV descomprimido de {membro.file_size} bytes passa do teto")
            with z.open(membro) as f:
                blocos = pd.read_csv(
                    f,
                    sep=";",
                    encoding="latin-1",
                    dtype=str,
                    usecols=lambda c: c in COLUNAS,
                    chunksize=200_000,
                )
                soma = somar_blocos(blocos, ano)
        if not soma:
            raise ValueError(f"receitas de {ano} sem nenhum lançamento utilizável")
        return [
            {"ano": ano, "mes": mes, "origem": origem, "especie": especie, "valor_realizado": round(valor, 2)}
            for (mes, origem, especie), valor in sorted(soma.items())
        ]

    def run(self, hoje: Optional[date] = None, primeiro_ano: int = PRIMEIRO_ANO) -> Dict[str, Any]:
        hoje = hoje or date.today()
        linhas: List[Dict[str, Any]] = []
        falhas: List[int] = []
        for ano in range(primeiro_ano, hoje.year + 1):
            try:
                linhas += self.ano(ano)
            except (HttpError, ValueError, zipfile.BadZipFile, KeyError, OSError) as erro:
                logger.error("Receitas federais %s falharam: %s", ano, erro)
                falhas.append(ano)
        return {"linhas": linhas, "falhas": falhas, "primeiro_ano": primeiro_ano, "ultimo_ano": hoje.year}

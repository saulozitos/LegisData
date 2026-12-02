"""
Carga do resultado das candidaturas (`core.resultado_eleitoral`) a partir de `resultados_eleitorais.json`.

Troca as linhas dos anos presentes no arquivo (o resultado de 2026 é refeito a cada carga; os anos que o arquivo não traz ficam
como estão). A ligação à pessoa é a do cadastro (identificador oficial; senão nome único): quem não se liga fica de fora e é contado.
Arquivo ausente, de formato inválido ou sem nenhum resultado não apaga nada.
"""

import logging
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from etl.config import PROCESSED_DATA_DIR
from etl.pipelines.pessoa_resolver import ResolvedorDePessoas
from etl.utils.bootstrap import ensure_backend_on_path
from etl.utils.datafiles import load_json

ensure_backend_on_path()

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402

logger = logging.getLogger("ResultadosEleitoraisLoader")

ARQUIVO = "resultados_eleitorais.json"
_APAGA_ANO = text("DELETE FROM core.resultado_eleitoral WHERE ano_eleicao = :ano")
_INSERE = text(
    """
    INSERT INTO core.resultado_eleitoral (pessoa_id, ano_eleicao, cargo, uf, situacao, votos, turno, fonte_id)
    VALUES (:pessoa_id, :ano_eleicao, :cargo, :uf, :situacao, :votos, :turno, (SELECT id FROM etl.fonte WHERE codigo = 'TSE'))
    """
)


def _inteiro_ou_none(valor: Any) -> Optional[int]:
    return int(valor) if isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0 else None


def carregar(engine: Engine, processed_dir: Path = PROCESSED_DATA_DIR) -> Dict[str, int]:
    dados = load_json(Path(processed_dir) / ARQUIVO, None)
    if not isinstance(dados, list) or not dados:
        logger.warning("%s ausente, inválido ou vazio: o banco não foi alterado.", ARQUIVO)
        return {"anos": 0, "linhas": 0, "sem_pessoa": 0, "invalidos": 0}
    contagem = {"anos": 0, "linhas": 0, "sem_pessoa": 0, "invalidos": 0}
    with engine.begin() as conn:
        resolvedor = ResolvedorDePessoas(conn)
        linhas: Dict[Tuple[int, int, str], Dict[str, Any]] = {}
        for item in dados:
            if not isinstance(item, dict):
                contagem["invalidos"] += 1
                continue
            ano, cargo, uf, situacao = item.get("ano_eleicao"), item.get("cargo"), item.get("uf"), item.get("situacao")
            if not (isinstance(ano, int) and cargo and isinstance(uf, str) and len(uf) == 2 and situacao):
                contagem["invalidos"] += 1
                continue
            pessoa = resolvedor.resolver(item, ano=ano).pessoa_id
            if pessoa is None:
                contagem["sem_pessoa"] += 1
                continue
            turno = item.get("turno") if item.get("turno") in (1, 2) else 1
            nova = {
                "pessoa_id": pessoa, "ano_eleicao": ano, "cargo": str(cargo), "uf": uf.upper(),
                "situacao": str(situacao), "votos": _inteiro_ou_none(item.get("votos")), "turno": turno,
            }  # fmt: skip
            chave = (pessoa, ano, str(cargo))
            anterior = linhas.get(chave)
            if anterior is None or (nova["votos"] or 0) > (anterior["votos"] or 0):
                linhas[chave] = nova
        anos = sorted({k[1] for k in linhas})
        if not linhas:
            return contagem
        for ano in anos:
            conn.execute(_APAGA_ANO, {"ano": ano})
        conn.execute(_INSERE, list(linhas.values()))
    contagem["anos"], contagem["linhas"] = len(anos), len(linhas)
    return contagem

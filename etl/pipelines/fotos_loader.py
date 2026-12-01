"""
Foto normalizada de cada parlamentar (`core.foto_normalizada`): 400x500, proporção 4:5, WebP.

Baixa a foto oficial de cada pessoa com foto cadastrada (Câmara e Senado), recorta no centro-topo para 4:5 (o rosto fica no
alto), leva a 400x500 e grava o WebP. Foto que chega pequena é AMPLIADA, e `largura_origem`/`altura_origem` registram isso: a
origem não tem foto melhor (o TSE publica cerca de 160x225). Idempotente e incremental: foto já gravada da mesma URL e com menos de
`VALIDADE_EM_DIAS` não é baixada de novo. Falha numa foto não derruba as outras; a foto antiga fica como estava.
"""

import hashlib
import io
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageOps, UnidentifiedImageError

from etl.utils.bootstrap import ensure_backend_on_path
from etl.utils.http_client import HttpClient, HttpError

ensure_backend_on_path()

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402

logger = logging.getLogger("FotosLoader")

LARGURA, ALTURA = 400, 500
QUALIDADE_WEBP = 82
TETO_DA_FOTO = 3 * 1024 * 1024
PAUSA_APOS_429_EM_SEGUNDOS = 60.0
VALIDADE_EM_DIAS = 30
FRACAO_MAXIMA_DE_FALHAS = 0.2
# fora do alcance da decodificação de uma imagem maliciosa: o Pillow recusa acima disso
Image.MAX_IMAGE_PIXELS = 25_000_000

_CAMARA = re.compile(r"^https?://www\.camara\.leg\.br/internet/deputado/bandep/(\d+)\.jpg$", re.I)
_SENADO = re.compile(
    r"^https?://(?:www|legis)\.senado\.leg\.br/senadores/(?:img/fotos-oficiais/senador|fotos-oficiais/)(\d+)(?:\.jpg)?$",
    re.I,
)


def origem_da_url(url: str) -> Optional[Tuple[str, int]]:
    """('CAMARA' | 'SENADO', identificador) de uma URL de foto oficial; qualquer outra URL não é baixada."""
    texto = (url or "").strip()
    for origem, padrao in (("CAMARA", _CAMARA), ("SENADO", _SENADO)):
        achado = padrao.match(texto)
        if achado:
            return origem, int(achado.group(1))
    return None


def normalizar(conteudo: bytes) -> Tuple[bytes, int, int]:
    """(WebP 400x500, largura do original, altura do original). Levanta ValueError se não for uma imagem decodificável."""
    try:
        with Image.open(io.BytesIO(conteudo)) as bruta:
            imagem = ImageOps.exif_transpose(bruta).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as erro:
        raise ValueError(f"imagem inválida: {erro}") from erro
    largura, altura = imagem.size
    if largura < 16 or altura < 16:
        raise ValueError(f"imagem pequena demais ({largura}x{altura})")
    # recorte 4:5 centrado na horizontal e colado ao topo: o rosto fica no alto da foto de busto
    alvo = ImageOps.fit(imagem, (LARGURA, ALTURA), method=Image.Resampling.LANCZOS, centering=(0.5, 0.0))
    saida = io.BytesIO()
    alvo.save(saida, format="WEBP", quality=QUALIDADE_WEBP, method=6)
    return saida.getvalue(), largura, altura


_CANDIDATAS = text(
    """
    SELECT DISTINCT m.url_origem FROM core.pessoa p JOIN core.midia m ON m.id = p.foto_midia_id
    WHERE m.tipo = 'FOTO_PESSOA' AND m.url_origem IS NOT NULL
    """
)
_GRAVADAS = text("SELECT origem, ext_id, url_origem, atualizado_em FROM core.foto_normalizada")
_UPSERT = text(
    """
    INSERT INTO core.foto_normalizada (origem, ext_id, url_origem, largura_origem, altura_origem, conteudo, sha256, atualizado_em)
    VALUES (:origem, :ext_id, :url, :largura, :altura, :conteudo, :sha256, now())
    ON CONFLICT (origem, ext_id) DO UPDATE SET url_origem = EXCLUDED.url_origem, largura_origem = EXCLUDED.largura_origem,
        altura_origem = EXCLUDED.altura_origem, conteudo = EXCLUDED.conteudo, sha256 = EXCLUDED.sha256, atualizado_em = now()
    """
)


def carregar(
    engine: Engine,
    http: Optional[HttpClient] = None,
    agora: Optional[datetime] = None,
    limite: Optional[int] = None,
    dormir: Callable[[float], None] = time.sleep,
) -> Dict[str, int]:
    http = http or HttpClient(
        timeout=30.0, max_retries=3, min_interval=1.0
    )  # a Câmara responde 429 a ritmo mais rápido
    agora = agora or datetime.now(timezone.utc)
    contagem = {"candidatas": 0, "gravadas": 0, "em_dia": 0, "falhas": 0, "ignoradas": 0}
    with engine.connect() as conn:
        urls = [r[0] for r in conn.execute(_CANDIDATAS)]
        gravadas = {(o, i): (u, quando) for o, i, u, quando in conn.execute(_GRAVADAS)}
    pendentes: List[Tuple[str, int, str]] = []
    for url in urls:
        chave = origem_da_url(url)
        if chave is None:
            contagem["ignoradas"] += 1
            continue
        contagem["candidatas"] += 1
        anterior = gravadas.get(chave)
        if anterior and anterior[0] == url and agora - anterior[1] < timedelta(days=VALIDADE_EM_DIAS):
            contagem["em_dia"] += 1
            continue
        pendentes.append((chave[0], chave[1], url))
    for origem, ext_id, url in pendentes[:limite]:
        try:
            bruto = http.get_bytes(url, max_bytes=TETO_DA_FOTO)
            webp, largura, altura = normalizar(bruto)
        except (HttpError, ValueError) as erro:
            logger.warning("Foto %s/%s não gravada: %s", origem, ext_id, erro)
            contagem["falhas"] += 1
            if getattr(erro, "status", None) == 429:
                dormir(PAUSA_APOS_429_EM_SEGUNDOS)  # o limite da Câmara é por janela: esperar libera a fila
            continue
        with engine.begin() as conn:
            conn.execute(
                _UPSERT,
                {
                    "origem": origem, "ext_id": ext_id, "url": url, "largura": largura, "altura": altura,
                    "conteudo": webp, "sha256": hashlib.sha256(webp).hexdigest(),
                },
            )  # fmt: skip
        contagem["gravadas"] += 1
    return contagem


def falhas_demais(contagem: Dict[str, Any]) -> bool:
    """Mais de 20% das fotos pedidas falharam: a fonte está com problema, e a etapa avisa (as fotos antigas continuam)."""
    tentadas = contagem["gravadas"] + contagem["falhas"]
    return tentadas > 0 and contagem["falhas"] / tentadas > FRACAO_MAXIMA_DE_FALHAS

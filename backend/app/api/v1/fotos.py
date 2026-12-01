from app.core.database import get_db
from fastapi import APIRouter, Depends, Header, HTTPException, Path, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

router = APIRouter()

_SQL = text("SELECT conteudo, mime, sha256 FROM core.foto_normalizada WHERE origem = :origem AND ext_id = :ext_id")


@router.get(
    "/{origem}/{ext_id}",
    response_class=Response,
    responses={
        200: {"content": {"image/webp": {}}},
        304: {"description": "Foto não mudou"},
        404: {"description": "Sem foto"},
    },
)
def foto_do_parlamentar(
    origem: str = Path(..., pattern="^(camara|senado)$", description="Casa de origem da foto: camara ou senado"),
    ext_id: int = Path(..., ge=1, le=10_000_000, description="Identificador do parlamentar na Casa"),
    if_none_match: str = Header(None),
    db: Session = Depends(get_db),
):
    """Foto do parlamentar normalizada (400x500, WebP) para a tela. Sem foto gravada, 404: a tela volta à foto oficial."""
    linha = db.execute(_SQL, {"origem": origem.upper(), "ext_id": ext_id}).first()
    if linha is None:
        raise HTTPException(status_code=404, detail="Foto não encontrada.")
    conteudo, mime, sha256 = linha[0], linha[1], linha[2]
    corpo: bytes = bytes(conteudo)  # noqa  # o driver devolve memoryview
    etag = f'"{sha256}"'
    cabecalhos = {"ETag": etag, "Cache-Control": "public, max-age=86400"}
    if if_none_match and if_none_match.strip() == etag:
        return Response(status_code=304, headers=cabecalhos)
    return Response(content=corpo, media_type=mime, headers=cabecalhos)

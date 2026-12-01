"""Foto normalizada do parlamentar: bytes, cache por ETag e 404 para o front voltar à foto oficial."""

import hashlib

import pytest
from sqlalchemy import text

WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 fake"


@pytest.fixture()
def foto(db):
    sha = hashlib.sha256(WEBP).hexdigest()
    db.execute(text("DELETE FROM core.foto_normalizada WHERE ext_id IN (990001, 990002)"))
    db.execute(
        text(
            "INSERT INTO core.foto_normalizada (origem, ext_id, url_origem, largura_origem, altura_origem, conteudo, sha256) "
            "VALUES ('CAMARA', 990001, 'u', 114, 152, :c, :s), ('SENADO', 990002, 'u', 480, 600, :c, :s)"
        ),
        {"c": WEBP, "s": sha},
    )
    db.commit()
    yield sha
    db.execute(text("DELETE FROM core.foto_normalizada WHERE ext_id IN (990001, 990002)"))
    db.commit()


def test_devolve_os_bytes_com_tipo_etag_e_cache(client, foto):
    r = client.get("/api/v1/fotos/camara/990001")
    assert r.status_code == 200 and r.content == WEBP
    assert r.headers["content-type"] == "image/webp"
    assert r.headers["etag"] == f'"{foto}"' and "max-age=86400" in r.headers["cache-control"]
    assert client.get("/api/v1/fotos/senado/990002").content == WEBP


def test_mesma_etag_devolve_304_sem_corpo(client, foto):
    r = client.get("/api/v1/fotos/camara/990001", headers={"If-None-Match": f'"{foto}"'})
    assert r.status_code == 304 and r.content == b""


def test_a_casa_vale_na_chave_e_sem_foto_e_404(client, foto):
    assert client.get("/api/v1/fotos/senado/990001").status_code == 404  # o 990001 é da Câmara
    assert client.get("/api/v1/fotos/camara/1").status_code == 404


@pytest.mark.parametrize("caminho", ["/camara/0", "/camara/abc", "/stf/1", "/CAMARA/1", "/camara/99999999999"])
def test_parametros_invalidos_sao_recusados(client, caminho):
    assert client.get(f"/api/v1/fotos{caminho}").status_code == 422

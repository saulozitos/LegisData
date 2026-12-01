"""Foto normalizada: recorte 4:5, WebP 400x500, URLs aceitas e carga incremental."""

import io
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image
from sqlalchemy import text

from etl.pipelines import fotos_loader as fl
from etl.utils.http_client import HttpError


def _jpeg(largura, altura, cor=(200, 30, 30)):
    imagem = Image.new("RGB", (largura, altura), cor)
    saida = io.BytesIO()
    imagem.save(saida, format="JPEG")
    return saida.getvalue()


def _tamanho_webp(conteudo):
    with Image.open(io.BytesIO(conteudo)) as imagem:
        return imagem.format, imagem.size


@pytest.mark.parametrize("largura, altura", [(114, 152), (354, 472), (480, 600), (600, 400), (50, 400)])
def test_normalizar_sempre_devolve_webp_400x500_e_informa_o_tamanho_original(largura, altura):
    webp, w, h = fl.normalizar(_jpeg(largura, altura))
    assert _tamanho_webp(webp) == ("WEBP", (400, 500)) and (w, h) == (largura, altura)
    assert len(webp) < 40_000  # a ideia é carregar uma fração dos bytes do original


def test_recorte_fica_colado_ao_topo_para_nao_cortar_o_rosto():
    imagem = Image.new("RGB", (400, 400), (0, 0, 255))  # quadrada: o recorte 4:5 corta nas laterais, nunca no topo
    for x in range(400):
        for y in range(40):
            imagem.putpixel((x, y), (255, 0, 0))  # faixa vermelha no topo
    saida = io.BytesIO()
    imagem.save(saida, format="PNG")
    webp, _, _ = fl.normalizar(saida.getvalue())
    with Image.open(io.BytesIO(webp)) as r:
        topo = r.convert("RGB").getpixel((200, 5))
    assert topo[0] > 200 and topo[2] < 80  # o vermelho do topo continua lá


@pytest.mark.parametrize("lixo", [b"", b"nao e imagem", _jpeg(8, 8)])
def test_normalizar_recusa_o_que_nao_e_imagem_ou_e_pequeno_demais(lixo):
    with pytest.raises(ValueError):
        fl.normalizar(lixo)


@pytest.mark.parametrize(
    "url, esperado",
    [
        ("https://www.camara.leg.br/internet/deputado/bandep/209787.jpg", ("CAMARA", 209787)),
        ("https://legis.senado.leg.br/senadores/fotos-oficiais/5672", ("SENADO", 5672)),
        ("https://www.senado.leg.br/senadores/img/fotos-oficiais/senador5672.jpg", ("SENADO", 5672)),
        ("https://exemplo.com/camara.leg.br/internet/deputado/bandep/1.jpg", None),
        ("javascript:alert(1)", None),
        ("", None),
    ],
)
def test_so_urls_oficiais_da_camara_e_do_senado_sao_baixadas(url, esperado):
    assert fl.origem_da_url(url) == esperado


class _Http:
    def __init__(self, respostas):
        self.respostas, self.pedidos = respostas, []

    def get_bytes(self, url, **_):
        self.pedidos.append(url)
        resposta = self.respostas[url]
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


@pytest.fixture()
def limpa(pg_engine):
    def apagar():
        with pg_engine.begin() as conn:
            conn.execute(text("TRUNCATE core.foto_normalizada"))
            conn.execute(text("DELETE FROM core.pessoa WHERE nome_exibicao LIKE 'Foto %'"))
            conn.execute(text("DELETE FROM core.midia WHERE url_origem LIKE '%/bandep/9100%'"))

    apagar()
    yield
    apagar()


def _pessoa_com_foto(engine, nome, url):
    with engine.begin() as conn:
        midia = conn.execute(
            text("INSERT INTO core.midia (tipo, url_origem) VALUES ('FOTO_PESSOA', :u) RETURNING id"), {"u": url}
        ).scalar()
        conn.execute(
            text("INSERT INTO core.pessoa (nome_exibicao, foto_midia_id) VALUES (:n, :m)"), {"n": nome, "m": midia}
        )


def test_carga_grava_ignora_url_estranha_conta_falha_e_nao_baixa_de_novo_o_que_esta_em_dia(pg_engine, limpa):
    boa = "https://www.camara.leg.br/internet/deputado/bandep/91001.jpg"
    ruim = "https://www.camara.leg.br/internet/deputado/bandep/91002.jpg"
    estranha = "https://www.camara.leg.br/internet/deputado/bandep/91003.png"
    for i, u in enumerate((boa, ruim, estranha)):
        _pessoa_com_foto(pg_engine, f"Foto {i}", u)
    http = _Http({boa: _jpeg(114, 152), ruim: HttpError(ruim, 503, "fora")})
    contagem = fl.carregar(pg_engine, http=http)
    assert contagem["gravadas"] == 1 and contagem["falhas"] == 1 and contagem["ignoradas"] == 1
    with pg_engine.connect() as conn:
        linha = conn.execute(
            text("SELECT origem, ext_id, largura_origem, altura_origem, mime FROM core.foto_normalizada")
        ).one()
    assert tuple(linha) == (
        "CAMARA",
        91001,
        114,
        152,
        "image/webp",
    )  # a de 114x152 foi ampliada e isso ficou registrado
    # segunda carga: a boa está em dia (não baixa); a ruim volta a ser tentada
    http2 = _Http({ruim: _jpeg(354, 472)})
    segunda = fl.carregar(pg_engine, http=http2)
    assert http2.pedidos == [ruim] and segunda["em_dia"] == 1 and segunda["gravadas"] == 1


def test_foto_vencida_ou_com_url_nova_e_baixada_de_novo_e_substituida(pg_engine, limpa):
    url = "https://www.camara.leg.br/internet/deputado/bandep/91001.jpg"
    _pessoa_com_foto(pg_engine, "Foto 0", url)
    fl.carregar(pg_engine, http=_Http({url: _jpeg(114, 152)}))
    daqui_a_um_mes = datetime.now(timezone.utc) + timedelta(days=fl.VALIDADE_EM_DIAS + 1)
    http = _Http({url: _jpeg(354, 472)})
    contagem = fl.carregar(pg_engine, http=http, agora=daqui_a_um_mes)
    assert contagem["gravadas"] == 1 and http.pedidos == [url]
    with pg_engine.connect() as conn:
        assert conn.execute(text("SELECT largura_origem FROM core.foto_normalizada")).scalar() == 354


def test_falhas_demais_avisa_so_acima_de_20_por_cento():
    assert fl.falhas_demais({"gravadas": 8, "falhas": 3})
    assert not fl.falhas_demais({"gravadas": 9, "falhas": 1})
    assert not fl.falhas_demais({"gravadas": 0, "falhas": 0})


def test_erro_429_da_camara_faz_pausa_antes_da_proxima_foto(pg_engine, limpa):
    a = "https://www.camara.leg.br/internet/deputado/bandep/91011.jpg"
    b = "https://www.camara.leg.br/internet/deputado/bandep/91012.jpg"
    for i, u in enumerate((a, b)):
        _pessoa_com_foto(pg_engine, f"Foto {i}", u)
    pausas = []
    http = _Http({a: HttpError(a, 429, "muitas"), b: _jpeg(354, 472)})
    contagem = fl.carregar(pg_engine, http=http, dormir=pausas.append)
    assert pausas == [fl.PAUSA_APOS_429_EM_SEGUNDOS]
    assert contagem["falhas"] == 1 and contagem["gravadas"] == 1

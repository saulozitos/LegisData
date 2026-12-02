import importlib
import logging
from unittest.mock import patch

import pytest
from app import main as main_module
from app.core.config import settings
from fastapi.testclient import TestClient


@pytest.fixture()
def plain_client():
    """Cliente sem banco: usado nas rotas utilitárias e nos middlewares."""
    return TestClient(main_module.app)


def test_root_and_health(plain_client):
    root = plain_client.get("/")
    assert root.status_code == 200
    data = root.json()
    assert data["status"] == "online"
    assert data["service"] == settings.PROJECT_NAME
    assert data["docs_url"] == "/docs"

    health = plain_client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}


def test_security_headers_on_every_response(plain_client):
    response = plain_client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "geolocation=()" in response.headers["permissions-policy"]
    # HSTS só em produção (evita fixar HTTPS em ambientes locais)
    assert "strict-transport-security" not in response.headers


def test_security_headers_also_on_error_responses(plain_client):
    response = plain_client.get("/rota-que-nao-existe")
    assert response.status_code == 404
    assert response.headers["x-content-type-options"] == "nosniff"


def test_hsts_enabled_in_production(plain_client, monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    response = plain_client.get("/health")
    assert "max-age=31536000" in response.headers["strict-transport-security"]


def test_interactive_docs_are_not_blocked_by_strict_csp(plain_client):
    docs = plain_client.get("/docs")
    assert docs.status_code == 200
    assert "content-security-policy" not in docs.headers
    assert docs.headers["x-frame-options"] == "DENY"


def test_docs_and_openapi_disabled_in_production(monkeypatch):
    original = settings.ENVIRONMENT
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    reloaded = importlib.reload(main_module)
    try:
        prod_client = TestClient(reloaded.app)
        assert prod_client.get("/docs").status_code == 404
        assert prod_client.get("/redoc").status_code == 404
        assert prod_client.get(f"{settings.API_V1_STR}/openapi.json").status_code == 404
        assert prod_client.get("/").json()["docs_url"] is None
    finally:
        monkeypatch.setattr(settings, "ENVIRONMENT", original)
        importlib.reload(main_module)


@pytest.mark.parametrize(
    "origin",
    ["http://localhost:3000", "https://legisdata.vercel.app", "https://legisdata-git-feat-x-team.vercel.app"],
)
def test_cors_allows_project_origins(plain_client, origin):
    response = plain_client.get("/health", headers={"Origin": origin})
    assert response.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in response.headers


@pytest.mark.parametrize(
    "origin", ["https://evil.vercel.app", "https://legisdata.vercel.app.evil.com", "http://evil.example"]
)
def test_cors_rejects_foreign_origins(plain_client, origin):
    response = plain_client.get("/health", headers={"Origin": origin})
    assert "access-control-allow-origin" not in response.headers


# A API é de leitura, com uma única exceção deliberada: o relato de informação incorreta (docs/TRANSPARENCIA_NA_TELA.md).
ESCRITA_PERMITIDA = {("/api/v1/feedback/erros", "post")}


def test_cors_preflight_allows_reads_and_the_single_report_write(plain_client):
    headers = {"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"}
    ok = plain_client.options("/api/v1/politicians", headers=headers)
    assert ok.status_code == 200
    permitidos = {m.strip() for m in ok.headers["access-control-allow-methods"].split(",")}
    assert permitidos == {"GET", "HEAD", "POST", "OPTIONS"}
    for metodo in ("PUT", "PATCH", "DELETE"):
        headers["Access-Control-Request-Method"] = metodo
        assert plain_client.options("/api/v1/politicians", headers=headers).status_code == 400


def test_post_is_refused_on_every_route_except_the_report(plain_client):
    assert plain_client.post("/api/v1/politicians", json={}).status_code == 405
    assert plain_client.post("/api/v1/cidadania/consultas", json={}).status_code == 405


def test_api_exposes_no_write_routes_besides_the_error_report(plain_client):
    schema = plain_client.get(f"{settings.API_V1_STR}/openapi.json").json()
    escritas = {(path, method) for path, item in schema["paths"].items() for method in item if method != "get"}
    assert escritas == ESCRITA_PERMITIDA


def test_rate_limit_returns_429_with_retry_after(plain_client, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_PER_MINUTE", 2)
    url = f"{settings.API_V1_STR}/openapi.json"  # rota sem banco: o limite conta qualquer requisição da API
    assert plain_client.get(url).status_code == 200
    assert plain_client.get(url).status_code == 200
    blocked = plain_client.get(url)
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "60"
    # Health checks não sofrem limite
    assert plain_client.get("/health").status_code == 200
    assert plain_client.get("/").status_code == 200


def test_rate_limit_ignores_forwarded_header_unless_trusted(plain_client, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_PER_MINUTE", 1)
    url = f"{settings.API_V1_STR}/openapi.json"
    assert plain_client.get(url, headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    # Sem proxy confiável, trocar o cabeçalho não burla o limite
    assert plain_client.get(url, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429

    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", True)
    assert plain_client.get(url, headers={"X-Forwarded-For": "3.3.3.3, 10.0.0.1"}).status_code == 200
    assert plain_client.get(url, headers={"X-Forwarded-For": "3.3.3.3"}).status_code == 429


def test_rate_limiter_sliding_window_expires(monkeypatch):
    limiter = main_module._RateLimiter()
    clock = {"now": 1000.0}
    monkeypatch.setattr(main_module.time, "monotonic", lambda: clock["now"])
    assert limiter.allow("ip", 2) and limiter.allow("ip", 2)
    assert not limiter.allow("ip", 2)
    clock["now"] += 61
    assert limiter.allow("ip", 2)


def test_startup_applies_only_the_alembic_migrations():
    with patch.object(main_module, "upgrade_schema") as upgrade:
        main_module.startup_db_migrations()
    upgrade.assert_called_once_with()
    assert not hasattr(main_module, "run_db_migrations")  # o DDL de partida saiu: o schema é só das migrações


def test_startup_logs_error_but_does_not_crash_when_db_is_down(caplog):
    with (
        patch.object(main_module, "upgrade_schema", side_effect=RuntimeError("db down")),
        caplog.at_level(logging.ERROR, logger="uvicorn"),
    ):
        main_module.startup_db_migrations()  # não pode levantar
    assert any(r.levelno == logging.ERROR and "auto-migration failed" in r.getMessage() for r in caplog.records)


def test_openapi_documents_the_public_contract(plain_client):
    paths = plain_client.get(f"{settings.API_V1_STR}/openapi.json").json()["paths"]
    for expected in (
        "/politicians/presidents",
        "/politicians/{politician_id}",
        "/analytics/mandates-performance",
        "/economic/annual-summary",
        "/legislative/propositions",
        "/executivo/mandates",
    ):
        assert f"{settings.API_V1_STR}{expected}" in paths


def test_resposta_grande_sai_comprimida_e_a_pequena_nao(plain_client):
    grande = plain_client.get("/api/v1/openapi.json", headers={"Accept-Encoding": "gzip"})
    assert grande.status_code == 200
    assert grande.headers.get("content-encoding") == "gzip"
    pequena = plain_client.get("/health", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in pequena.headers
    sem_pedir = plain_client.get("/api/v1/openapi.json", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in sem_pedir.headers


def test_aquecimento_tenta_de_novo_e_nao_derruba_o_boot_quando_o_banco_falha(caplog):
    with (
        patch.object(main_module, "calculate_party_ippm_evolution", side_effect=RuntimeError("db down")),
        patch.object(main_module, "calculate_party_ippm_ranking", side_effect=RuntimeError("db down")),
        patch.object(main_module, "proposicoes_com_votacao", side_effect=RuntimeError("db down")),
        patch.object(main_module.time, "sleep") as dormir,
        caplog.at_level(logging.WARNING, logger="uvicorn"),
    ):
        main_module.aquecer_caches()  # não pode levantar
    avisos = [r for r in caplog.records if "Aquecimento de cache" in r.getMessage()]
    assert len(avisos) == 3 * main_module.TENTATIVAS_DE_AQUECIMENTO
    assert dormir.call_count == 3 * main_module.TENTATIVAS_DE_AQUECIMENTO


def test_aquecimento_para_de_tentar_depois_do_primeiro_sucesso():
    with (
        patch.object(main_module, "calculate_party_ippm_evolution") as evolucao,
        patch.object(main_module, "calculate_party_ippm_ranking", side_effect=[RuntimeError("x"), None]) as ranking,
        patch.object(main_module, "proposicoes_com_votacao") as proposicoes,
        patch.object(main_module.time, "sleep"),
    ):
        main_module.aquecer_caches()
    assert ranking.call_count == 2
    evolucao.assert_called_once()
    proposicoes.assert_called_once()

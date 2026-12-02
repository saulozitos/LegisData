import threading

from app.core import ttl_cache
from app.core.ttl_cache import CacheTTL


def _relogio(monkeypatch, inicio=100.0):
    relogio = {"t": inicio}
    monkeypatch.setattr(ttl_cache.time, "monotonic", lambda: relogio["t"])
    return relogio


def test_cache_calcula_uma_vez_enquanto_fresco(monkeypatch):
    _relogio(monkeypatch)
    cache = CacheTTL(ttl_segundos=10, validade_maxima_segundos=20)
    chamadas = []

    def calcular(sessao):
        chamadas.append(sessao)
        return {"n": len(chamadas)}

    primeiro = cache.obter("a", calcular, "db1")
    assert cache.obter("a", calcular, "db2") is primeiro
    assert chamadas == ["db1"]


def test_valor_velho_sai_na_hora_e_e_recalculado_em_segundo_plano(monkeypatch):
    relogio = _relogio(monkeypatch)
    cache = CacheTTL(ttl_segundos=10, validade_maxima_segundos=100)
    pronto = threading.Event()

    class Sessao:
        def __enter__(self):
            return "sessao-propria"

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(ttl_cache, "SessionLocal", Sessao)
    usadas = []

    def calcular(sessao):
        usadas.append(sessao)
        pronto.set()
        return len(usadas)

    assert cache.obter("a", calcular, "db") == 1
    relogio["t"] += 50  # velho, mas dentro da validade máxima
    assert cache.obter("a", calcular, "db") == 1  # devolve o velho sem esperar
    assert pronto.wait(2)
    for _ in range(100):  # espera a thread guardar o valor novo
        if not cache._atualizando:
            break
        threading.Event().wait(0.02)
    assert usadas == ["db", "sessao-propria"]
    assert cache.obter("a", calcular, "db") == 2


def test_falha_na_atualizacao_mantem_o_valor_velho(monkeypatch):
    relogio = _relogio(monkeypatch)
    cache = CacheTTL(ttl_segundos=10, validade_maxima_segundos=100)

    class Sessao:
        def __enter__(self):
            return None

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(ttl_cache, "SessionLocal", Sessao)
    estado = {"falhar": False}

    def calcular(_sessao):
        if estado["falhar"]:
            raise RuntimeError("db down")
        return "ok"

    assert cache.obter("a", calcular, "db") == "ok"
    relogio["t"] += 50
    estado["falhar"] = True
    assert cache.obter("a", calcular, "db") == "ok"
    for _ in range(100):
        if not cache._atualizando:
            break
        threading.Event().wait(0.02)
    assert cache.obter("a", calcular, "db") == "ok"


def test_alem_da_validade_maxima_recalcula_na_hora(monkeypatch):
    relogio = _relogio(monkeypatch)
    cache = CacheTTL(ttl_segundos=10, validade_maxima_segundos=20)
    cache.obter("a", lambda s: 1, "db")
    relogio["t"] += 30
    assert cache.obter("a", lambda s: 2, "db") == 2


def test_descarta_a_entrada_mais_antiga_e_limpa(monkeypatch):
    relogio = _relogio(monkeypatch, 0.0)
    cache = CacheTTL(ttl_segundos=100, max_entradas=2)
    for i, chave in enumerate("abc"):
        relogio["t"] = float(i)
        cache.obter(chave, lambda s, i=i: i, "db")
    assert set(cache._dados) == {"b", "c"}
    ttl_cache.limpar_todos()
    assert cache._dados == {}

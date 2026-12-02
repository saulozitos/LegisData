from app.core import ttl_cache
from app.core.ttl_cache import CacheTTL


def test_cache_calcula_uma_vez_ate_vencer(monkeypatch):
    relogio = {"t": 100.0}
    monkeypatch.setattr(ttl_cache.time, "monotonic", lambda: relogio["t"])
    cache = CacheTTL(ttl_segundos=10, max_entradas=2)
    chamadas = []

    def calcular():
        chamadas.append(1)
        return {"n": len(chamadas)}

    primeiro = cache.obter("a", calcular)
    assert cache.obter("a", calcular) is primeiro
    relogio["t"] += 11
    assert cache.obter("a", calcular) is not primeiro
    assert len(chamadas) == 2


def test_cache_descarta_a_entrada_mais_antiga_e_limpa(monkeypatch):
    relogio = {"t": 0.0}
    monkeypatch.setattr(ttl_cache.time, "monotonic", lambda: relogio["t"])
    cache = CacheTTL(ttl_segundos=100, max_entradas=2)
    for i, chave in enumerate("abc"):
        relogio["t"] = float(i)
        cache.obter(chave, lambda i=i: i)
    assert set(cache._dados) == {"b", "c"}
    ttl_cache.limpar_todos()
    assert cache._dados == {}

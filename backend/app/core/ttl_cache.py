"""Cache em memória com validade, para resultados caros que só mudam quando o ETL carrega dados (uma vez por dia).

Cada processo guarda a sua cópia (a API roda com vários workers). Uma chave vencida é recalculada por uma única
requisição: as concorrentes esperam pelo resultado em vez de repetir a consulta.
"""

import threading
import time
from typing import Any, Callable, Dict, Hashable, Tuple

_registro: "list[CacheTTL]" = []


class CacheTTL:
    def __init__(self, ttl_segundos: float = 1800.0, max_entradas: int = 32) -> None:
        self.ttl_segundos = ttl_segundos
        self.max_entradas = max_entradas
        self._dados: Dict[Hashable, Tuple[float, Any]] = {}
        self._trava = threading.Lock()
        _registro.append(self)

    def _valido(self, chave: Hashable) -> Any:
        guardado = self._dados.get(chave)
        if guardado and time.monotonic() - guardado[0] < self.ttl_segundos:
            return guardado
        return None

    def obter(self, chave: Hashable, calcular: Callable[[], Any]) -> Any:
        guardado = self._valido(chave)
        if guardado:
            return guardado[1]
        with self._trava:
            guardado = self._valido(chave)  # outra requisição pode ter recalculado enquanto esta esperava
            if guardado:
                return guardado[1]
            valor = calcular()
            if len(self._dados) >= self.max_entradas:
                self._dados.pop(min(self._dados, key=lambda k: self._dados[k][0]))
            self._dados[chave] = (time.monotonic(), valor)
            return valor

    def limpar(self) -> None:
        with self._trava:
            self._dados.clear()


def limpar_todos() -> None:
    for cache in _registro:
        cache.limpar()

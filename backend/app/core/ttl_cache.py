"""Cache em memória para resultados caros que só mudam quando o ETL carrega dados (uma vez por dia).

Cada processo guarda a sua cópia (a API roda com vários workers). Um valor tem duas idades:

- até `ttl_segundos` está fresco e sai direto;
- até `validade_maxima_segundos` está velho mas ainda serve: sai na hora e UMA thread em segundo plano o recalcula
  (com sessão própria), então nenhum visitante espera pelo recálculo;
- depois disso (ou sem valor) o primeiro visitante calcula e as requisições concorrentes esperam por ele.
"""

import logging
import threading
import time
from typing import Any, Callable, Dict, Hashable, List, Optional, Tuple

from app.core.database import SessionLocal
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

_registro: "List[CacheTTL]" = []


class CacheTTL:
    def __init__(
        self, ttl_segundos: float = 1800.0, validade_maxima_segundos: float = 43200.0, max_entradas: int = 32
    ) -> None:
        self.ttl_segundos = ttl_segundos
        self.validade_maxima_segundos = validade_maxima_segundos
        self.max_entradas = max_entradas
        self._dados: Dict[Hashable, Tuple[float, Any]] = {}
        self._trava = threading.Lock()
        self._atualizando: set = set()
        _registro.append(self)

    def _idade(self, chave: Hashable) -> Optional[float]:
        guardado = self._dados.get(chave)
        return None if guardado is None else time.monotonic() - guardado[0]

    def _guardar(self, chave: Hashable, valor: Any) -> None:
        if len(self._dados) >= self.max_entradas and chave not in self._dados:
            self._dados.pop(min(self._dados, key=lambda k: self._dados[k][0]))
        self._dados[chave] = (time.monotonic(), valor)

    def _atualizar_em_segundo_plano(self, chave: Hashable, calcular: Callable[[Session], Any]) -> None:
        with self._trava:
            if chave in self._atualizando:
                return
            self._atualizando.add(chave)

        def trabalho() -> None:
            try:
                with SessionLocal() as sessao:
                    valor = calcular(sessao)
                with self._trava:
                    self._guardar(chave, valor)
            except Exception as e:  # o valor velho continua valendo até o próximo pedido tentar de novo
                logger.warning("Atualização do cache falhou: %s", e)
            finally:
                with self._trava:
                    self._atualizando.discard(chave)

        threading.Thread(target=trabalho, name="atualizar-cache", daemon=True).start()

    def obter(self, chave: Hashable, calcular: Callable[[Session], Any], db: Session) -> Any:
        idade = self._idade(chave)
        if idade is not None and idade < self.ttl_segundos:
            return self._dados[chave][1]
        if idade is not None and idade < self.validade_maxima_segundos:
            valor_velho = self._dados[chave][1]
            self._atualizar_em_segundo_plano(chave, calcular)
            return valor_velho
        with self._trava:
            idade = self._idade(chave)
            if idade is not None and idade < self.ttl_segundos:  # outra requisição recalculou enquanto esta esperava
                return self._dados[chave][1]
            valor = calcular(db)
            self._guardar(chave, valor)
            return valor

    def limpar(self) -> None:
        with self._trava:
            self._dados.clear()
            self._atualizando.clear()


def limpar_todos() -> None:
    for cache in _registro:
        cache.limpar()

"use client";

import { useCallback, useEffect, useState } from "react";

/** Parlamentar que a pessoa quer acompanhar. Fica só neste navegador: nada é enviado ao servidor. */
export interface Monitorado {
  id: string;
  nome: string;
  /** Cargo e partido na hora de seguir, só para a lista abrir já com rótulo. */
  detalhe?: string | null;
}

export const CHAVE_MONITORANDO = "legisdata:monitorando";
export const MAXIMO_MONITORADOS = 50;

function lerDoArmazenamento(): Monitorado[] {
  try {
    const bruto = window.localStorage.getItem(CHAVE_MONITORANDO);
    if (!bruto) return [];
    const lista: unknown = JSON.parse(bruto);
    if (!Array.isArray(lista)) return [];
    return lista
      .filter(
        (x): x is Monitorado =>
          typeof x === "object" && x !== null && typeof (x as Monitorado).id === "string" && typeof (x as Monitorado).nome === "string"
      )
      .slice(0, MAXIMO_MONITORADOS);
  } catch {
    return []; // armazenamento bloqueado, vazio ou corrompido: a tela funciona sem ele
  }
}

function gravar(lista: Monitorado[]): void {
  try {
    window.localStorage.setItem(CHAVE_MONITORANDO, JSON.stringify(lista.slice(0, MAXIMO_MONITORADOS)));
  } catch {
    /* sem armazenamento disponível: a lista vale só nesta visita */
  }
  window.dispatchEvent(new Event(EVENTO));
}

const EVENTO = "legisdata:monitorando-mudou";

/** Lista de parlamentares monitorados, sincronizada entre componentes e abas do navegador. */
export function useMonitorando() {
  const [lista, setLista] = useState<Monitorado[]>([]);

  useEffect(() => {
    const atualizar = () => setLista(lerDoArmazenamento());
    atualizar();
    window.addEventListener(EVENTO, atualizar);
    window.addEventListener("storage", atualizar);
    return () => {
      window.removeEventListener(EVENTO, atualizar);
      window.removeEventListener("storage", atualizar);
    };
  }, []);

  const monitora = useCallback((id: string) => lista.some((m) => m.id === id), [lista]);

  const alternar = useCallback((item: Monitorado) => {
    const atual = lerDoArmazenamento();
    if (atual.some((m) => m.id === item.id)) {
      gravar(atual.filter((m) => m.id !== item.id));
      return;
    }
    if (atual.length >= MAXIMO_MONITORADOS) return;
    gravar([...atual, item]);
  }, []);

  const remover = useCallback((id: string) => gravar(lerDoArmazenamento().filter((m) => m.id !== id)), []);

  return { lista, monitora, alternar, remover, cheio: lista.length >= MAXIMO_MONITORADOS };
}

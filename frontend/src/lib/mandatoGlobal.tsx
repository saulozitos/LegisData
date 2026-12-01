"use client";

import { createContext, useContext } from "react";
import type { MandateRange } from "@/lib/mandate";
import type { PeriodoEmAnos } from "@/services/api";

/** Mandato presidencial escolhido na linha do tempo da página inicial; todo painel que depende de período o lê daqui. */
export interface MandatoGlobal {
  /** `null` = todos os mandatos (sem recorte de período). */
  id: string | null;
  rotulo: string | null;
  anoInicio?: number;
  anoFim?: number;
}

export const SEM_MANDATO: MandatoGlobal = { id: null, rotulo: null };

export const MandatoGlobalContext = createContext<MandatoGlobal>(SEM_MANDATO);

export function useMandatoGlobal(): MandatoGlobal {
  return useContext(MandatoGlobalContext);
}

export function mandatoDoIntervalo(range: MandateRange | null): MandatoGlobal {
  if (!range) return SEM_MANDATO;
  return { id: range.id, rotulo: range.label, anoInicio: range.start, anoFim: range.end };
}

/** Anos do mandato no formato das chamadas de API; vazio quando nenhum mandato está escolhido. */
export function periodoDoMandato(m: MandatoGlobal): PeriodoEmAnos {
  return m.id ? { anoInicio: m.anoInicio, anoFim: m.anoFim } : {};
}

/** Parte da chave de cache do `useApi`: muda quando o mandato muda, para refazer a consulta. */
export function chaveDoMandato(m: MandatoGlobal): string {
  return m.id ? `${m.anoInicio}-${m.anoFim}` : "todos";
}

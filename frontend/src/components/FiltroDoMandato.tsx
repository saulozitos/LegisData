"use client";

import React from "react";
import { CalendarRange } from "lucide-react";
import { useMandatoGlobal } from "@/lib/mandatoGlobal";

interface FiltroDoMandatoProps {
  /** Explica o que o painel faz com o período (ou por que ele não o aplica). */
  nota?: string;
}

/** Avisa, no topo de um painel, que ele está recortado pelo mandato escolhido na linha do tempo. */
export default function FiltroDoMandato({ nota }: FiltroDoMandatoProps) {
  const mandato = useMandatoGlobal();
  if (!mandato.id) return null;
  return (
    <div
      role="status"
      className="flex items-start gap-2 rounded-xl border border-cyan-500/30 bg-cyan-500/5 px-3 py-2 text-xs text-cyan-100"
    >
      <CalendarRange className="w-4 h-4 mt-0.5 shrink-0 text-cyan-300" aria-hidden="true" />
      <p>
        <strong>Período do governo {mandato.rotulo}</strong> ({mandato.anoInicio} a {mandato.anoFim}), escolhido na linha do
        tempo. {nota ?? "Os números abaixo cobrem só esse período."}
      </p>
    </div>
  );
}

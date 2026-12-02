"use client";

import React from "react";
import { CAMINHOS_DOS_ESTADOS, ESCALA_BRASIL, VIEWBOX_BRASIL } from "@/lib/malhaBrasil";

interface MapaDoBrasilProps {
  /** UF marcada (sigla), ou `null`/vazia para nenhuma. */
  selecionada?: string | null;
  /** Chamado com a sigla do estado clicado; clicar no estado já marcado chama com `null` (limpa o filtro). */
  aoEscolher: (uf: string | null) => void;
  /** Texto de cada estado para leitores de tela e dica (ex.: "SP: 70 deputados"). */
  descricao?: (uf: string) => string;
}

/** Mapa dos estados. A cor não carrega informação (só marca a seleção): nada de partido ou nota por cor. */
export default function MapaDoBrasil({ selecionada, aoEscolher, descricao }: MapaDoBrasilProps) {
  return (
    <svg viewBox={VIEWBOX_BRASIL} role="group" aria-label="Mapa dos estados do Brasil" className="w-full max-w-md mx-auto">
      <g transform={ESCALA_BRASIL}>
        {Object.entries(CAMINHOS_DOS_ESTADOS).map(([uf, caminho]) => {
          const marcado = selecionada === uf;
          const rotulo = descricao ? descricao(uf) : uf;
          return (
            <path
              key={uf}
              d={caminho}
              role="button"
              tabIndex={0}
              aria-label={rotulo}
              aria-pressed={marcado}
              onClick={() => aoEscolher(marcado ? null : uf)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  aoEscolher(marcado ? null : uf);
                }
              }}
              className={`cursor-pointer outline-none transition-colors ${
                marcado ? "fill-emerald-400 stroke-slate-950" : "fill-slate-700 stroke-slate-950 hover:fill-slate-500 focus:fill-slate-500"
              }`}
              strokeWidth={600}
            >
              <title>{rotulo}</title>
            </path>
          );
        })}
      </g>
    </svg>
  );
}

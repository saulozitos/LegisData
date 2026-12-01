import React from "react";
import { Vote } from "lucide-react";
import type { ResultadoEleitoral } from "@/services/api";
import { fmtNum } from "@/lib/format";

const CARGO: Record<string, string> = {
  DEPUTADO_FEDERAL: "Deputado federal",
  SENADOR: "Senador",
  GOVERNADOR: "Governador",
};

function dataBR(iso: string | null): string {
  if (!iso) return "data a definir";
  const [ano, mes, dia] = iso.split("-");
  return `${dia}/${mes}/${ano}`;
}

/** Resultado da eleição mais recente: votos, se foi eleito e, se ainda não tomou posse, quando toma. */
export default function EleicaoRecente({ resultados }: { resultados?: ResultadoEleitoral[] }) {
  const r = resultados?.[0];
  if (!r) return null;
  const cargo = CARGO[r.cargo] ?? r.cargo;
  const titulo = r.aguardando_posse
    ? `Eleito em ${r.ano_eleicao} (${cargo}) · aguardando posse em ${dataBR(r.posse_prevista)}`
    : r.eleito
      ? `Eleito em ${r.ano_eleicao} (${cargo})`
      : `Candidato em ${r.ano_eleicao} (${cargo}): ${r.situacao.toLowerCase()}`;
  return (
    <div
      data-testid="eleicao-recente"
      className="inline-flex flex-wrap items-center gap-x-2 gap-y-1 text-xs px-3 py-1.5 rounded-xl border border-violet-500/30 bg-violet-500/10 text-violet-100"
    >
      <Vote className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span className="font-semibold">{titulo}</span>
      <span className="text-violet-200/80">
        {r.votos === null
          ? "· votação não publicada"
          : `· ${fmtNum(r.votos, 0)} votos${r.turno === 2 ? " no 2º turno" : ""} (${r.uf})`}
      </span>
    </div>
  );
}

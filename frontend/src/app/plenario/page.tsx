"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import { useApi } from "@/hooks/useApi";
import { getAgendaDoPlenario, type SessaoDoPlenario } from "@/services/api";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { safeExternalUrl } from "@/lib/safeUrl";
import ReportarErro from "@/components/ReportarErro";

type Casa = "ALL" | "CAMARA" | "SENADO";
const CASAS: Array<{ id: Casa; rotulo: string }> = [
  { id: "ALL", rotulo: "Câmara e Senado" },
  { id: "CAMARA", rotulo: "Câmara" },
  { id: "SENADO", rotulo: "Senado" },
];
const NOME_DA_CASA = { CAMARA: "Câmara", SENADO: "Senado" } as const;

function dataLonga(iso: string): string {
  const [ano, mes, dia] = iso.slice(0, 10).split("-").map(Number);
  const d = new Date(Date.UTC(ano, mes - 1, dia));
  return d.toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

function hora(iso: string): string {
  return iso.slice(11, 16);
}

function porDia(sessoes: SessaoDoPlenario[]): Array<[string, SessaoDoPlenario[]]> {
  const mapa = new Map<string, SessaoDoPlenario[]>();
  for (const s of sessoes) mapa.set(s.inicio.slice(0, 10), [...(mapa.get(s.inicio.slice(0, 10)) ?? []), s]);
  return [...mapa.entries()];
}

function Sessao({ s }: { s: SessaoDoPlenario }) {
  const video = safeExternalUrl(s.url_registro);
  return (
    <li className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-2">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="font-mono font-bold text-slate-100">{hora(s.inicio)}</span>
        <span className="px-2 py-0.5 rounded-full bg-slate-800 text-slate-200 font-semibold">{NOME_DA_CASA[s.casa]}</span>
        {s.situacao && <span className="px-2 py-0.5 rounded-full border border-slate-700 text-slate-300">{s.situacao}</span>}
        {s.pauta_confirmada === true && <span className="text-emerald-300">Pauta confirmada</span>}
        {s.pauta_confirmada === false && <span className="text-amber-300">Pauta ainda não confirmada</span>}
      </div>
      <p className="text-sm text-slate-200">{[s.tipo, s.descricao].filter(Boolean).join(" · ") || "Sessão do Plenário"}</p>
      {s.local && <p className="text-xs text-slate-400">{s.local}</p>}
      {video && (
        <a href={video} target="_blank" rel="noopener noreferrer" className="text-xs font-semibold text-cyan-300 hover:underline">
          Ver o registro da sessão (vídeo)
        </a>
      )}
      {s.itens.length === 0 ? (
        <p className="text-xs text-slate-400">Pauta ainda não publicada pela Casa.</p>
      ) : (
        <details className="text-sm">
          <summary className="cursor-pointer font-semibold text-slate-100">
            Pauta ({s.itens.length} {s.itens.length === 1 ? "item" : "itens"})
          </summary>
          <ol className="mt-2 space-y-2">
            {s.itens.map((i) => (
              <li key={`${s.id}-${i.ordem}`} className="rounded-xl bg-slate-950/60 border border-slate-800 p-3">
                {i.topico && <p className="text-[11px] uppercase tracking-wide text-slate-400">{i.topico}</p>}
                <p className="font-semibold text-slate-100">
                  {i.proposicao_id ? (
                    <Link href={`/?proposicao=${encodeURIComponent(i.proposicao_id)}`} className="text-cyan-300 hover:underline">
                      {i.titulo}
                    </Link>
                  ) : (
                    i.titulo
                  )}
                  {i.regime && <span className="ml-2 text-xs font-normal text-slate-400">({i.regime})</span>}
                </p>
                {i.ementa && <p className="text-xs text-slate-300 mt-1">{i.ementa}</p>}
              </li>
            ))}
          </ol>
        </details>
      )}
    </li>
  );
}

export default function PlenarioPage() {
  const [casa, setCasa] = useState<Casa>("ALL");
  const agenda = useApi(`agenda-plenario:${casa}`, (signal) => getAgendaDoPlenario({ casa }, signal));
  const dias = useMemo(() => porDia(agenda.data?.sessoes ?? []), [agenda.data]);
  const atualizado = agenda.data?.atualizado_em ? new Date(agenda.data.atualizado_em).toLocaleString("pt-BR") : null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Header />
      <main id="main-content" className="flex-1 max-w-4xl w-full mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-2xl font-extrabold text-white">Agenda e pauta do Plenário</h1>
          <p className="text-sm text-slate-300">
            O que a Câmara e o Senado têm marcado para votar, e o que votaram nos últimos dias, com a pauta de cada sessão.
          </p>
        </div>

        <div role="group" aria-label="Casa" className="flex flex-wrap gap-2">
          {CASAS.map((c) => (
            <button
              key={c.id}
              type="button"
              aria-pressed={casa === c.id}
              onClick={() => setCasa(c.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold ${
                casa === c.id ? "bg-emerald-500 text-slate-950" : "bg-slate-800 text-slate-300 hover:bg-slate-700"
              }`}
            >
              {c.rotulo}
            </button>
          ))}
        </div>

        {agenda.loading ? (
          <LoadingState label="Carregando a agenda..." />
        ) : agenda.error ? (
          <ErrorState onRetry={agenda.retry} />
        ) : dias.length === 0 ? (
          <EmptyState title="Sem sessões neste período" message="A base não tem sessões do Plenário entre uma semana atrás e quatro semanas à frente." />
        ) : (
          <div className="space-y-6">
            {dias.map(([dia, sessoes]) => (
              <section key={dia} aria-label={dataLonga(dia)} className="space-y-2">
                <h2 className="text-sm font-bold capitalize text-emerald-300">{dataLonga(dia)}</h2>
                <ul className="space-y-3">
                  {sessoes.map((s) => (
                    <Sessao key={s.id} s={s} />
                  ))}
                </ul>
              </section>
            ))}
          </div>
        )}

        <footer className="space-y-2 text-xs text-slate-400">
          {agenda.data && <p>{agenda.data.aviso}</p>}
          <p>
            Fonte: Câmara dos Deputados e Senado Federal (dados abertos){atualizado ? ` · atualizado em ${atualizado}` : ""}.
          </p>
          <ReportarErro alvoTipo="PAINEL" alvoId="agenda-plenario" alvoRotulo="Agenda do Plenário" />
        </footer>
      </main>
    </div>
  );
}

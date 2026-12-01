"use client";

import React from "react";
import Link from "next/link";
import Header from "@/components/Header";
import { useApi } from "@/hooks/useApi";
import { useMonitorando, type Monitorado } from "@/lib/monitorando";
import { getPoliticianDossier } from "@/services/api";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { fmtBRL, isNum } from "@/lib/format";
import { BellOff } from "lucide-react";

function Cartao({ item, aoRemover }: { item: Monitorado; aoRemover: () => void }) {
  const dossie = useApi(`monitorando:${item.id}`, (signal) => getPoliticianDossier(item.id, signal));
  const d = dossie.data;
  const presenca = d?.assiduidade && d.assiduidade.total_sessoes > 0 ? `${d.assiduidade.taxa_presenca_pct}%` : "indisponível";
  const salario = d?.remuneracao?.resumo?.salario_bruto_atual;
  return (
    <li className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-3">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="font-bold text-slate-100">{d?.perfil.nome_eleitoral ?? item.nome}</h2>
          <p className="text-xs text-slate-400">
            {d ? [d.perfil.cargo_atual, d.perfil.partido_atual, d.perfil.uf].filter(Boolean).join(" · ") : item.detalhe}
          </p>
        </div>
        <button
          type="button"
          onClick={aoRemover}
          aria-label={`Deixar de monitorar ${item.nome}`}
          className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-rose-300"
        >
          <BellOff className="w-3.5 h-3.5" aria-hidden="true" />
          Parar
        </button>
      </div>
      {dossie.loading ? (
        <LoadingState label="Carregando..." />
      ) : dossie.error || !d ? (
        <ErrorState onRetry={dossie.retry} />
      ) : (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
          <div>
            <dt className="text-slate-400">Presença nas sessões</dt>
            <dd className="font-semibold text-slate-100">{presenca}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Voto mais recente</dt>
            <dd className="font-semibold text-slate-100">{d.basometro?.ultimo_voto ?? "sem voto registrado"}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Salário mensal</dt>
            <dd className="font-semibold text-slate-100">{isNum(salario) ? fmtBRL(salario) : "indisponível"}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Proposições na base</dt>
            <dd className="font-semibold text-slate-100">
              {isNum(d.relevancia_legislativa?.total_proposicoes_registradas)
                ? d.relevancia_legislativa.total_proposicoes_registradas
                : "indisponível"}
            </dd>
          </div>
        </dl>
      )}
      <Link href={`/?aba=raiox&politico=${encodeURIComponent(item.id)}`} className="text-xs font-semibold text-cyan-300 hover:underline">
        Abrir o perfil completo
      </Link>
    </li>
  );
}

export default function MonitorandoPage() {
  const { lista, remover } = useMonitorando();
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Header />
      <main id="main-content" className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-2xl font-extrabold text-white">Monitorando</h1>
          <p className="text-sm text-slate-300">
            Os parlamentares que você acompanha, com os números de hoje. A lista fica só neste navegador: não pedimos cadastro e nada é
            enviado a ninguém.
          </p>
        </div>
        {lista.length === 0 ? (
          <EmptyState
            title="Você ainda não monitora ninguém"
            message="Abra o perfil de um parlamentar e use o botão “Monitorar” para acompanhá-lo aqui."
          />
        ) : (
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {lista.map((m) => (
              <Cartao key={m.id} item={m} aoRemover={() => remover(m.id)} />
            ))}
          </ul>
        )}
      </main>
    </div>
  );
}

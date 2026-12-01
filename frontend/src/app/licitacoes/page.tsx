"use client";

import React, { useState } from "react";
import Header from "@/components/Header";
import { useApi } from "@/hooks/useApi";
import { getLicitacoesAbertas, type LicitacaoAberta } from "@/services/api";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { fmtBRL } from "@/lib/format";
import { safeExternalUrl } from "@/lib/safeUrl";
import ReportarErro from "@/components/ReportarErro";

type Casa = "ALL" | "CAMARA" | "SENADO";
const CASAS: Array<{ id: Casa; rotulo: string }> = [
  { id: "ALL", rotulo: "Câmara e Senado" },
  { id: "CAMARA", rotulo: "Câmara" },
  { id: "SENADO", rotulo: "Senado" },
];

function data(iso: string | null): string {
  if (!iso) return "n/d";
  const [ano, mes, dia] = iso.slice(0, 10).split("-");
  return `${dia}/${mes}/${ano}`;
}

function Cartao({ l }: { l: LicitacaoAberta }) {
  const link = safeExternalUrl(l.url_origem);
  return (
    <li className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-2">
      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-300">
        <span className="px-2 py-0.5 rounded-full bg-slate-800 font-semibold">{l.casa === "CAMARA" ? "Câmara" : "Senado"}</span>
        {l.modalidade && <span>{l.modalidade}</span>}
        {l.situacao && <span className="text-slate-400">· {l.situacao}</span>}
      </div>
      <p className="text-sm text-slate-100">{l.objeto}</p>
      <dl className="grid grid-cols-2 sm:grid-cols-4 gap-x-4 gap-y-1 text-xs">
        <div>
          <dt className="text-slate-400">Valor estimado</dt>
          <dd className="font-semibold text-slate-100">{l.valor_estimado === null ? "não divulgado" : fmtBRL(l.valor_estimado)}</dd>
        </div>
        <div>
          <dt className="text-slate-400">Publicada em</dt>
          <dd className="font-semibold text-slate-100">{data(l.publicada_em)}</dd>
        </div>
        <div>
          <dt className="text-slate-400">Propostas desde</dt>
          <dd className="font-semibold text-slate-100">{data(l.abertura_propostas)}</dd>
        </div>
        <div>
          <dt className="text-slate-400">Propostas até</dt>
          <dd className="font-semibold text-slate-100">{data(l.encerramento_propostas)}</dd>
        </div>
      </dl>
      {link && (
        <a href={link} target="_blank" rel="noopener noreferrer" className="text-xs font-semibold text-cyan-300 hover:underline">
          Ver a compra na origem
        </a>
      )}
    </li>
  );
}

export default function LicitacoesPage() {
  const [casa, setCasa] = useState<Casa>("ALL");
  const consulta = useApi(`licitacoes-abertas:${casa}`, (signal) => getLicitacoesAbertas(casa, signal));
  const atualizado = consulta.data?.atualizado_em ? new Date(consulta.data.atualizado_em).toLocaleString("pt-BR") : null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Header />
      <main id="main-content" className="flex-1 max-w-4xl w-full mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-2xl font-extrabold text-white">Licitações do Legislativo</h1>
          <p className="text-sm text-slate-300">
            O que a Câmara dos Deputados e o Senado Federal estão comprando agora: as licitações com propostas abertas, as que
            encerram primeiro na frente.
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
        {consulta.loading ? (
          <LoadingState label="Carregando as licitações..." />
        ) : consulta.error ? (
          <ErrorState onRetry={consulta.retry} />
        ) : (consulta.data?.licitacoes ?? []).length === 0 ? (
          <EmptyState title="Nenhuma licitação aberta" message="Neste momento o PNCP não lista compras com propostas abertas para a Casa escolhida." />
        ) : (
          <ul className="space-y-3">
            {consulta.data!.licitacoes.map((l) => (
              <Cartao key={l.numero_controle_pncp} l={l} />
            ))}
          </ul>
        )}
        <footer className="space-y-2 text-xs text-slate-400">
          <p>
            Fonte: Portal Nacional de Contratações Públicas (PNCP){atualizado ? ` · atualizado em ${atualizado}` : ""}. Valor “não
            divulgado” é o que o órgão não publicou (registro de preços, por exemplo); não é zero.
          </p>
          <ReportarErro alvoTipo="PAINEL" alvoId="licitacoes" alvoRotulo="Licitações do Legislativo" />
        </footer>
      </main>
    </div>
  );
}

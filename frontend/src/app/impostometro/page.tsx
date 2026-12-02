"use client";

import React, { useState } from "react";
import Header from "@/components/Header";
import { useApi } from "@/hooks/useApi";
import { getArrecadacao } from "@/services/api";
import { ErrorState, LoadingState } from "@/components/StateViews";
import { fmtBRL } from "@/lib/format";
import ReportarErro from "@/components/ReportarErro";

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

function bilhoes(v: number): string {
  return `R$ ${(v / 1e9).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} bi`;
}

export default function ImpostometroPage() {
  const [ano, setAno] = useState<number | undefined>(undefined);
  const consulta = useApi(`arrecadacao:${ano ?? "recente"}`, (signal) => getArrecadacao(ano, signal));
  const d = consulta.data;
  const maiorMes = d ? Math.max(...d.por_mes.map((m) => m.arrecadacao), 1) : 1;
  const atualizado = d?.atualizado_em ? new Date(d.atualizado_em).toLocaleDateString("pt-BR") : null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Header />
      <main id="main-content" className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-2xl font-extrabold text-white">Impostômetro</h1>
          <p className="text-sm text-slate-300">Quanto a União arrecadou em tributos e contribuições, mês a mês e por origem.</p>
        </div>

        {consulta.loading && !d ? (
          <LoadingState label="Carregando a arrecadação..." />
        ) : consulta.error || !d ? (
          <ErrorState onRetry={consulta.retry} />
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-3">
              <label htmlFor="ano-arrecadacao" className="text-xs font-semibold text-slate-300">
                Ano
              </label>
              <select
                id="ano-arrecadacao"
                value={d.ano}
                onChange={(e) => setAno(Number(e.target.value))}
                className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm text-slate-100"
              >
                {d.anos_disponiveis.map((a) => (
                  <option key={a} value={a}>
                    {a}
                  </option>
                ))}
              </select>
            </div>

            <section aria-label="Total do ano" className="rounded-3xl border border-emerald-500/30 bg-slate-900/60 p-6 space-y-2">
              <p className="text-xs uppercase tracking-wide text-emerald-300">Arrecadado em {d.ano}</p>
              <p className="text-4xl sm:text-5xl font-black font-mono text-white">{fmtBRL(d.arrecadacao_total)}</p>
              {d.por_segundo !== null && (
                <p className="text-sm text-slate-300">
                  Em média, <strong>{fmtBRL(d.por_segundo)}</strong> por segundo
                  {d.ultimo_mes_com_dado ? ` (dados até ${MESES[d.ultimo_mes_com_dado - 1]}/${d.ano})` : ""}.
                </p>
              )}
            </section>

            <section aria-labelledby="por-mes" className="space-y-3">
              <h2 id="por-mes" className="text-lg font-bold text-emerald-300">
                Mês a mês
              </h2>
              <ul className="space-y-1.5">
                {d.por_mes.map((m) => (
                  <li key={m.mes} className="flex items-center gap-3 text-xs">
                    <span className="w-8 text-slate-400 uppercase">{MESES[m.mes - 1]}</span>
                    <div className="flex-1 h-5 rounded bg-slate-800 overflow-hidden">
                      <div className="h-full bg-emerald-500" style={{ width: `${(m.arrecadacao / maiorMes) * 100}%` }} />
                    </div>
                    <span className="w-28 text-right font-mono text-slate-100">{bilhoes(m.arrecadacao)}</span>
                  </li>
                ))}
              </ul>
            </section>

            <section aria-labelledby="por-origem" className="space-y-3">
              <h2 id="por-origem" className="text-lg font-bold text-emerald-300">
                De onde vem
              </h2>
              <div className="overflow-x-auto rounded-2xl border border-slate-800">
                <table className="w-full text-xs">
                  <thead className="bg-slate-900 text-left text-slate-300">
                    <tr>
                      <th scope="col" className="px-3 py-2">Origem</th>
                      <th scope="col" className="px-3 py-2">Tipo</th>
                      <th scope="col" className="px-3 py-2 text-right">Valor no ano</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {d.por_origem.map((o) => (
                      <tr key={o.origem}>
                        <th scope="row" className="px-3 py-2 text-left font-semibold text-slate-100">{o.origem}</th>
                        <td className="px-3 py-2 text-slate-300">
                          {o.grupo === "TRIBUTARIA" ? "Arrecadação" : o.grupo === "FINANCEIRA" ? "Operação financeira" : "Outras receitas"}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-100">{bilhoes(o.valor)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-xs text-slate-400">
                Operações de crédito (dívida nova) e amortizações de empréstimos não entram no total arrecadado.
              </p>
            </section>

            <footer className="space-y-2 text-xs text-slate-400">
              <p>{d.metodologia}</p>
              <p>Fonte: Portal da Transparência (SIAFI){atualizado ? ` · atualizado em ${atualizado}` : ""}.</p>
              <ReportarErro alvoTipo="PAINEL" alvoId="impostometro" alvoRotulo="Impostômetro" />
            </footer>
          </>
        )}
      </main>
    </div>
  );
}

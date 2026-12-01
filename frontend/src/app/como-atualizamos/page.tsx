"use client";

import React from "react";
import Header from "@/components/Header";
import { useApi } from "@/hooks/useApi";
import { fetchCobertura, type CoberturaPainel } from "@/services/api";
import { ErrorState, LoadingState, EmptyState } from "@/components/StateViews";

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

function data(iso: string | null): string {
  if (!iso) return "n/d";
  const [ano, mes, dia] = iso.slice(0, 10).split("-");
  return `${Number(dia)} ${MESES[Number(mes) - 1]} ${ano}`;
}

const SITUACAO: Record<CoberturaPainel["situacao"], string> = {
  COMPLETA: "Base completa",
  PARCIAL: "Base parcial",
  SEM_DADOS: "Sem dados",
};

// Horários de Brasília, como no timer do servidor (docs/DEPLOY_AUTOMATICO.md): 05:37 UTC e 06:23 UTC.
const ROTINAS: Array<{ quando: string; o_que: string }> = [
  { quando: "Todo dia, 02h37", o_que: "Cota parlamentar (Câmara e Senado) e emendas orçamentárias; passagens aéreas dos deputados lidas da API da Câmara." },
  { quando: "Todo dia, 03h23", o_que: "Cadastro dos parlamentares, proposições, votações, presença e filiações (Câmara e Senado), e a consulta pública do Participe." },
  { quando: "A cada 2 minutos", o_que: "O servidor confere se há versão nova do site e, havendo, publica depois de os testes passarem." },
  { quando: "Quando muda a lei ou há eleição", o_que: "Subsídio parlamentar (decreto legislativo) e dados do TSE: candidaturas, bens, doações e resultados." },
];

const NUNCA_FAZ = [
  "Inventar dado: se a fonte não publica, a tela mostra “indisponível”, nunca zero.",
  "Juntar duas pessoas só pelo nome: sem identificador oficial, o caso fica de fora para revisão.",
  "Guardar CPF, título de eleitor ou endereço: só o identificador cifrado entra na base.",
  "Trocar o dado bom por um parcial: se uma fonte falha ou chega truncada, a base continua com a carga anterior e com a data dela.",
];

export default function ComoAtualizamosPage() {
  const cobertura = useApi("como-atualizamos:cobertura", (signal) => fetchCobertura(signal));
  const paineis = cobertura.data ?? [];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Header />
      <main id="main-content" className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-8 space-y-8">
        <div className="space-y-2">
          <h1 className="text-2xl font-extrabold text-white">Como atualizamos os dados</h1>
          <p className="text-sm text-slate-300">
            Uma rotina automática busca os dados nas fontes oficiais, confere e grava. Cada bloco do site mostra, ao final, de onde veio e
            quando foi atualizado.
          </p>
        </div>

        <section aria-labelledby="de-quando" className="space-y-3">
          <h2 id="de-quando" className="text-lg font-bold text-emerald-300">
            De quando é cada dado
          </h2>
          {cobertura.loading ? (
            <LoadingState label="Carregando as fontes..." />
          ) : cobertura.error ? (
            <ErrorState onRetry={cobertura.retry} />
          ) : paineis.length === 0 ? (
            <EmptyState title="Sem informação de cobertura" message="A base ainda não registrou a cobertura dos painéis." />
          ) : (
            <div className="overflow-x-auto rounded-2xl border border-slate-800">
              <table className="w-full text-xs">
                <thead className="bg-slate-900 text-slate-300 text-left">
                  <tr>
                    <th scope="col" className="px-3 py-2">Painel</th>
                    <th scope="col" className="px-3 py-2">Fonte</th>
                    <th scope="col" className="px-3 py-2">Período na base</th>
                    <th scope="col" className="px-3 py-2">Última atualização</th>
                    <th scope="col" className="px-3 py-2">Situação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {paineis.map((p) => (
                    <tr key={p.painel} className="align-top">
                      <th scope="row" className="px-3 py-2 text-left font-semibold text-slate-100">{p.titulo}</th>
                      <td className="px-3 py-2 text-slate-300">{p.fonte}</td>
                      <td className="px-3 py-2 text-slate-300">
                        {p.periodo_inicio ? `${data(p.periodo_inicio)} a ${data(p.periodo_fim)}` : "n/d"}
                      </td>
                      <td className="px-3 py-2 text-slate-300">{data(p.atualizado_em)}</td>
                      <td className="px-3 py-2 text-slate-300">{SITUACAO[p.situacao]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section aria-labelledby="rotina" className="space-y-3">
          <h2 id="rotina" className="text-lg font-bold text-emerald-300">
            Como é a rotina
          </h2>
          <p className="text-xs text-slate-400">Horários de Brasília.</p>
          <ul className="space-y-2">
            {ROTINAS.map((r) => (
              <li key={r.quando} className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 text-sm">
                <span className="font-semibold text-slate-100">{r.quando}: </span>
                <span className="text-slate-300">{r.o_que}</span>
              </li>
            ))}
          </ul>
          <p className="text-sm text-slate-300">
            Quando uma fonte falha (fora do ar, formato novo), a etapa tenta de novo e, se continuar falhando, a base fica com a carga
            anterior, com a data dela, até a próxima leitura dar certo.
          </p>
        </section>

        <section aria-labelledby="nunca" className="space-y-3">
          <h2 id="nunca" className="text-lg font-bold text-emerald-300">
            O que a rotina nunca faz
          </h2>
          <ul className="list-disc pl-5 space-y-1.5 text-sm text-slate-200">
            {NUNCA_FAZ.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
          <p className="text-sm text-slate-300">
            Viu algo errado? Todo perfil tem os botões “Encontrou uma informação incorreta?” e “Direito de resposta”.
          </p>
        </section>
      </main>
    </div>
  );
}

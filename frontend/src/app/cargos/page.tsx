"use client";

import React from "react";
import Header from "@/components/Header";

interface Cargo {
  nome: string;
  oQueFaz: string;
  mandato: string;
  comoChega: string;
  base: string;
}

// Regras da Constituição Federal; não há valor monetário aqui (salários e verbas vêm da base, com fonte e data).
const CARGOS: Cargo[] = [
  {
    nome: "Presidente da República",
    oQueFaz: "Chefia o governo e a administração federal, sanciona ou veta leis, edita medidas provisórias e nomeia ministros.",
    mandato: "4 anos, com uma reeleição seguida",
    comoChega: "Eleição direta nacional, em dois turnos se ninguém passar de metade dos votos válidos.",
    base: "CF, arts. 76 a 83",
  },
  {
    nome: "Vice-presidente",
    oQueFaz: "Substitui o Presidente em caso de impedimento, o sucede se o cargo vagar e cumpre as missões especiais que ele lhe der.",
    mandato: "4 anos, na mesma chapa do Presidente",
    comoChega: "Eleito junto com o Presidente.",
    base: "CF, arts. 79 e 80",
  },
  {
    nome: "Senador",
    oQueFaz: "Vota as leis no Senado, aprova autoridades (como ministros do STF e embaixadores), julga o Presidente em crime de responsabilidade e fiscaliza o governo.",
    mandato: "8 anos; a cada 4 anos renova-se um terço ou dois terços do Senado",
    comoChega: "Eleição direta por estado, com 3 senadores por estado e pelo Distrito Federal (81 no total) e 2 suplentes cada.",
    base: "CF, arts. 46 e 52",
  },
  {
    nome: "Deputado federal",
    oQueFaz: "Vota as leis na Câmara, autoriza (por dois terços) a abertura de processo contra o Presidente, fiscaliza o governo e vota o orçamento junto com o Senado.",
    mandato: "4 anos",
    comoChega: "Eleição proporcional por estado: a distribuição das 513 cadeiras segue a população de cada estado (mínimo de 8 e máximo de 70).",
    base: "CF, arts. 44, 45 e 52",
  },
  {
    nome: "Ministro de Estado",
    oQueFaz: "Auxilia o Presidente e comanda um ministério (saúde, educação, fazenda...). Pode ser parlamentar licenciado.",
    mandato: "Sem prazo: é cargo de confiança e sai quando o Presidente decide",
    comoChega: "Nomeado pelo Presidente, sem votação.",
    base: "CF, arts. 87 e 84, I",
  },
  {
    nome: "Ministro do STF",
    oQueFaz: "Julga em última instância as questões constitucionais, ações contra autoridades com foro e a validade das leis.",
    mandato: "Até os 75 anos",
    comoChega: "Indicado pelo Presidente e aprovado por maioria absoluta do Senado (11 ministros).",
    base: "CF, arts. 101 e 93",
  },
];

export default function CargosPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Header />
      <main id="main-content" className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-2xl font-extrabold text-white">Cargos do poder público federal</h1>
          <p className="text-sm text-slate-300">
            O que faz cada um, por quanto tempo fica e como chega lá. As regras vêm da Constituição Federal; o que cada pessoa
            recebe e faz de fato está no perfil dela, com fonte e data.
          </p>
        </div>
        <ul className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {CARGOS.map((c) => (
            <li key={c.nome} className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-3">
              <h2 className="text-lg font-bold text-emerald-300">{c.nome}</h2>
              <p className="text-sm text-slate-200">{c.oQueFaz}</p>
              <dl className="text-xs text-slate-300 space-y-1.5">
                <div>
                  <dt className="inline font-semibold text-slate-100">Mandato: </dt>
                  <dd className="inline">{c.mandato}</dd>
                </div>
                <div>
                  <dt className="inline font-semibold text-slate-100">Como chega ao cargo: </dt>
                  <dd className="inline">{c.comoChega}</dd>
                </div>
                <div>
                  <dt className="inline font-semibold text-slate-100">Base legal: </dt>
                  <dd className="inline">{c.base}</dd>
                </div>
              </dl>
            </li>
          ))}
        </ul>
      </main>
    </div>
  );
}

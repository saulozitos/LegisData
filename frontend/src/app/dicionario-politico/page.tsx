"use client";

import React, { useMemo, useState } from "react";
import Header from "@/components/Header";
import { Search } from "lucide-react";

interface Termo {
  termo: string;
  significado: string;
}

const TERMOS: Termo[] = [
  { termo: "PEC", significado: "Proposta de Emenda à Constituição. Muda o texto da Constituição. Precisa de três quintos dos votos em cada Casa, em dois turnos, e não passa por sanção do Presidente." },
  { termo: "PL", significado: "Projeto de lei ordinária. Vale como lei depois de aprovado pela Câmara e pelo Senado e sancionado pelo Presidente." },
  { termo: "PLP", significado: "Projeto de lei complementar. Trata de temas que a Constituição reserva a esse tipo de lei e exige maioria absoluta: 257 deputados e 41 senadores." },
  { termo: "MPV", significado: "Medida provisória. O Presidente edita com força de lei em caso de relevância e urgência. Vale por 60 dias, prorrogáveis por mais 60, e perde a validade se o Congresso não a converter em lei." },
  { termo: "PDL", significado: "Projeto de decreto legislativo. Trata de assuntos só do Congresso, como aprovar tratados internacionais. Não passa por sanção." },
  { termo: "REQ", significado: "Requerimento. Pedido feito por parlamentar ou comissão, como urgência na votação, informações a um ministério ou convocação de uma autoridade." },
  { termo: "RIC", significado: "Requerimento de informação. Pedido de dados a um ministro ou a um órgão do governo." },
  { termo: "Emenda", significado: "Proposta de alteração do texto de um projeto." },
  { termo: "Substitutivo", significado: "Texto novo que o relator propõe no lugar do projeto original, aproveitando partes dele." },
  { termo: "Relator", significado: "Parlamentar escolhido para estudar uma proposta e dar o parecer que vai à votação." },
  { termo: "Plenário", significado: "Reunião de todos os deputados (na Câmara) ou de todos os senadores (no Senado), onde se vota." },
  { termo: "Comissão", significado: "Grupo menor de parlamentares que analisa as propostas de um tema (saúde, educação, constituição e justiça) antes do Plenário." },
  { termo: "Quórum", significado: "Número mínimo de parlamentares presentes ou de votos exigido para uma sessão ou uma votação valer." },
  { termo: "Votação nominal", significado: "Cada parlamentar vota e o voto fica registrado com o nome. É a votação que o LegisData usa para mostrar como cada um votou." },
  { termo: "Votação simbólica", significado: "O presidente da sessão conta quem está de acordo sem registrar o voto de cada um. Não há como saber o voto individual." },
  { termo: "Votação secreta", significado: "O voto não é revelado. O placar sai, mas não quem votou como." },
  { termo: "Obstrução", significado: "Estratégia de bancada para impedir ou atrasar uma votação, por exemplo registrando presença sem votar." },
  { termo: "Orientação da bancada", significado: "Posição que o líder do partido ou do Governo recomenda aos seus parlamentares: sim, não, liberado." },
  { termo: "Basômetro", significado: "No LegisData, a porcentagem das votações nominais em que o parlamentar votou como o Governo orientou. Só existe com ao menos 10 votações comparáveis." },
  { termo: "Sessão deliberativa", significado: "Sessão em que se pode votar. Há também sessões só de debate, onde nada é votado." },
  { termo: "Urgência", significado: "Pedido para uma proposta passar na frente das outras, saltando etapas." },
  { termo: "Sanção", significado: "Aprovação de um projeto de lei pelo Presidente, que o transforma em lei." },
  { termo: "Veto", significado: "Recusa do Presidente a sancionar um projeto, no todo ou em parte. O Congresso pode derrubar o veto por maioria absoluta." },
  { termo: "Promulgação", significado: "Ato que declara a lei ou a emenda constitucional existente e a manda cumprir." },
  { termo: "Bancada", significado: "Conjunto dos parlamentares de um partido, de um estado ou de um tema (bancada ruralista, por exemplo)." },
  { termo: "Líder", significado: "Parlamentar que fala em nome da bancada e orienta o voto dos colegas." },
  { termo: "Suplente", significado: "Quem assume a vaga quando o titular se licencia ou deixa o cargo." },
  { termo: "Licença", significado: "Afastamento temporário do mandato, por exemplo para assumir um ministério ou por saúde. O suplente entra no lugar." },
  { termo: "Cota parlamentar (CEAP)", significado: "Verba mensal que o parlamentar usa em despesas do mandato, como passagens, aluguel de escritório e combustível, com comprovante." },
  { termo: "Emenda parlamentar", significado: "Verba do orçamento da União que o parlamentar indica para uma obra ou serviço, por exemplo na cidade dele." },
  { termo: "Empenho", significado: "Primeira etapa da despesa pública: o governo reserva o dinheiro. Ainda não é dinheiro entregue." },
  { termo: "Pago", significado: "Etapa final da despesa: o dinheiro foi de fato entregue. A diferença entre o empenhado e o pago mostra o que ficou só reservado." },
  { termo: "IALP", significado: "Índice de atividade legislativa ponderada do LegisData: pontos por proposição, de acordo com o tipo, o papel do autor e o andamento." },
  { termo: "Orçamento", significado: "Previsão de quanto o governo arrecada e onde vai gastar em um ano. É votado pelo Congresso." },
  { termo: "Foro privilegiado", significado: "Regra pela qual certas autoridades são julgadas direto por tribunais superiores, como o STF, e não pela primeira instância." },
  { termo: "Impeachment", significado: "Processo para afastar o Presidente por crime de responsabilidade: a Câmara autoriza por dois terços e o Senado julga." },
];

function normaliza(texto: string): string {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

export default function DicionarioPoliticoPage() {
  const [busca, setBusca] = useState("");
  const termos = useMemo(() => {
    const q = normaliza(busca.trim());
    const lista = [...TERMOS].sort((a, b) => a.termo.localeCompare(b.termo, "pt-BR"));
    if (!q) return lista;
    return lista.filter((t) => normaliza(t.termo).includes(q) || normaliza(t.significado).includes(q));
  }, [busca]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Header />
      <main id="main-content" className="flex-1 max-w-4xl w-full mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-2xl font-extrabold text-white">Dicionário político</h1>
          <p className="text-sm text-slate-300">As siglas e os termos do Congresso, em português simples.</p>
        </div>
        <label className="relative block">
          <span className="sr-only">Buscar termo</span>
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" aria-hidden="true" />
          <input
            type="search"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar termo (PEC, quórum, veto...)"
            className="w-full rounded-xl bg-slate-900 border border-slate-700 pl-9 pr-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />
        </label>
        {termos.length === 0 ? (
          <p role="status" className="text-sm text-slate-400">
            Nenhum termo encontrado para “{busca}”.
          </p>
        ) : (
          <dl className="space-y-3">
            {termos.map((t) => (
              <div key={t.termo} className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                <dt className="text-sm font-bold text-emerald-300">{t.termo}</dt>
                <dd className="text-sm text-slate-200 mt-1">{t.significado}</dd>
              </div>
            ))}
          </dl>
        )}
      </main>
    </div>
  );
}

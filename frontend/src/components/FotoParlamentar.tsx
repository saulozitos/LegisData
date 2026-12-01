"use client";

import React, { useState } from "react";
import { safeExternalUrl } from "@/lib/safeUrl";
import { fotoNormalizadaUrl } from "@/lib/fotos";

/** Retrato em proporção 4:5 (a das fotos oficiais), em tamanhos fixos para a mesma pessoa ter o mesmo rosto em toda a tela. */
const TAMANHOS = {
  sm: { largura: 40, altura: 50, classe: "w-10 h-[50px] rounded-lg text-xs" },
  md: { largura: 64, altura: 80, classe: "w-16 h-20 rounded-xl text-sm" },
  lg: { largura: 96, altura: 120, classe: "w-24 h-[120px] rounded-2xl text-base" },
  xl: { largura: 168, altura: 210, classe: "w-[168px] h-[210px] rounded-2xl text-2xl" },
} as const;

export type TamanhoDaFoto = keyof typeof TAMANHOS;

interface FotoParlamentarProps {
  url?: string | null;
  /** Nome da pessoa: vira as iniciais quando não há foto ou ela não carrega. */
  nome?: string | null;
  tamanho?: TamanhoDaFoto;
  className?: string;
}

function iniciais(nome?: string | null): string {
  const partes = (nome ?? "").trim().split(/\s+/).filter(Boolean);
  if (partes.length === 0) return "";
  return (partes[0][0] + (partes.length > 1 ? partes[partes.length - 1][0] : "")).toUpperCase();
}

export default function FotoParlamentar({ url, nome, tamanho = "md", className = "" }: FotoParlamentarProps) {
  // falhas por endereço: a foto normalizada que a API não tem cai na oficial; se a oficial também falha, vão as iniciais
  const [falhas, setFalhas] = useState<string[]>([]);
  const t = TAMANHOS[tamanho];
  const oficial = safeExternalUrl(url);
  const normalizada = fotoNormalizadaUrl(oficial);
  const src = [normalizada, oficial].find((candidato): candidato is string => Boolean(candidato) && !falhas.includes(candidato as string));
  const mostraImagem = Boolean(src);
  return (
    <div
      className={`relative overflow-hidden bg-slate-800 border border-slate-700 flex items-center justify-center shrink-0 font-bold text-cyan-300 ${t.classe} ${className}`}
    >
      {mostraImagem ? (
        <img
          src={src}
          alt={nome ? `Foto de ${nome}` : ""}
          width={t.largura}
          height={t.altura}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          className="w-full h-full object-cover object-top"
          onError={() => setFalhas((atual) => (src ? [...atual, src] : atual))}
        />
      ) : (
        <span aria-hidden="true">{iniciais(nome)}</span>
      )}
    </div>
  );
}

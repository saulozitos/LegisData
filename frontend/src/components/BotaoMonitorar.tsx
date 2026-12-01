"use client";

import React from "react";
import { Bell, BellRing } from "lucide-react";
import { useMonitorando, type Monitorado } from "@/lib/monitorando";

/** Segue ou deixa de seguir um parlamentar. A lista fica só no navegador (ver `useMonitorando`). */
export default function BotaoMonitorar({ item }: { item: Monitorado }) {
  const { monitora, alternar, cheio } = useMonitorando();
  const seguindo = monitora(item.id);
  return (
    <button
      type="button"
      aria-pressed={seguindo}
      disabled={!seguindo && cheio}
      title={!seguindo && cheio ? "A lista de monitorados está cheia" : undefined}
      onClick={() => alternar(item)}
      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold border transition-all ${
        seguindo
          ? "bg-cyan-500/15 text-cyan-200 border-cyan-500/40"
          : "bg-slate-900 text-slate-200 border-slate-700 hover:border-cyan-500/40 disabled:opacity-50"
      }`}
    >
      {seguindo ? <BellRing className="w-3.5 h-3.5" aria-hidden="true" /> : <Bell className="w-3.5 h-3.5" aria-hidden="true" />}
      {seguindo ? "Monitorando" : "Monitorar"}
    </button>
  );
}

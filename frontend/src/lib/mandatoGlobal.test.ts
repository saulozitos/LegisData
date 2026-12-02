import { describe, expect, it } from "vitest";
import { SEM_MANDATO, chaveDoMandato, mandatoDoIntervalo, periodoDoMandato } from "@/lib/mandatoGlobal";

const lula3 = { id: "lula-2023", label: "Lula 3", start: 2023, end: 2026, electionYear: 2022 };

describe("mandatoGlobal", () => {
  it("sem mandato escolhido não há período nem chave própria", () => {
    expect(mandatoDoIntervalo(null)).toBe(SEM_MANDATO);
    expect(periodoDoMandato(SEM_MANDATO)).toEqual({});
    expect(chaveDoMandato(SEM_MANDATO)).toBe("todos");
  });

  it("converte o intervalo do mandato em período de anos", () => {
    const m = mandatoDoIntervalo(lula3);
    expect(m).toEqual({ id: "lula-2023", rotulo: "Lula 3", anoInicio: 2023, anoFim: 2026 });
    expect(periodoDoMandato(m)).toEqual({ anoInicio: 2023, anoFim: 2026 });
    expect(chaveDoMandato(m)).toBe("2023-2026");
  });
});

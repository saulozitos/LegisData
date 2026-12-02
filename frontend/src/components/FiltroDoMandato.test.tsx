import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import FiltroDoMandato from "@/components/FiltroDoMandato";
import { MandatoGlobalContext, SEM_MANDATO } from "@/lib/mandatoGlobal";

describe("FiltroDoMandato", () => {
  it("não aparece quando nenhum mandato está escolhido", () => {
    const { container } = render(
      <MandatoGlobalContext.Provider value={SEM_MANDATO}>
        <FiltroDoMandato />
      </MandatoGlobalContext.Provider>
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("mostra o governo e os anos do período escolhido", () => {
    render(
      <MandatoGlobalContext.Provider value={{ id: "lula-2023", rotulo: "Lula 3", anoInicio: 2023, anoFim: 2026 }}>
        <FiltroDoMandato />
      </MandatoGlobalContext.Provider>
    );
    expect(screen.getByRole("status")).toHaveTextContent("Período do governo Lula 3 (2023 a 2026)");
    expect(screen.getByRole("status")).toHaveTextContent("cobrem só esse período");
  });

  it("usa a nota do painel quando ele não aplica o período por inteiro", () => {
    render(
      <MandatoGlobalContext.Provider value={{ id: "fhc-1995", rotulo: "Cardoso 1", anoInicio: 1995, anoFim: 1998 }}>
        <FiltroDoMandato nota="Este painel mostra o retrato de hoje." />
      </MandatoGlobalContext.Provider>
    );
    expect(screen.getByRole("status")).toHaveTextContent("Este painel mostra o retrato de hoje.");
  });
});

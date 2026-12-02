import { describe, expect, it } from "vitest";
import { fotoNormalizadaUrl } from "@/lib/fotos";

describe("fotoNormalizadaUrl", () => {
  it("troca a foto oficial da Câmara e a do Senado (nas duas grafias) pelo endereço da API", () => {
    expect(fotoNormalizadaUrl("https://www.camara.leg.br/internet/deputado/bandep/209787.jpg")).toMatch(/\/fotos\/camara\/209787$/);
    expect(fotoNormalizadaUrl("https://legis.senado.leg.br/senadores/fotos-oficiais/5672")).toMatch(/\/fotos\/senado\/5672$/);
    expect(fotoNormalizadaUrl("https://www.senado.leg.br/senadores/img/fotos-oficiais/senador5672.jpg")).toMatch(/\/fotos\/senado\/5672$/);
  });

  it("qualquer outra URL, vazia ou fora das duas Casas fica sem endereço da API", () => {
    for (const url of ["https://exemplo.com/camara.leg.br/internet/deputado/bandep/1.jpg", "javascript:alert(1)", "", null, undefined]) {
      expect(fotoNormalizadaUrl(url)).toBeUndefined();
    }
  });
});

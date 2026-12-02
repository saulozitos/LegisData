import { API_BASE_URL } from "@/lib/apiBase";

const FOTO_DA_CAMARA = /^https?:\/\/www\.camara\.leg\.br\/internet\/deputado\/bandep\/(\d+)\.jpg$/i;
const FOTO_DO_SENADO =
  /^https?:\/\/(?:www|legis)\.senado\.leg\.br\/senadores\/(?:img\/fotos-oficiais\/senador|fotos-oficiais\/)(\d+)(?:\.jpg)?$/i;

/**
 * Endereço da foto normalizada (400x500, WebP) que a API serve para uma foto oficial da Câmara ou do Senado, ou `undefined`
 * quando a URL não é de nenhuma das duas. A tela tenta esta primeiro e volta à foto oficial se a API não tiver a imagem.
 */
export function fotoNormalizadaUrl(urlOficial: string | null | undefined): string | undefined {
  const url = (urlOficial ?? "").trim();
  const camara = url.match(FOTO_DA_CAMARA);
  if (camara) return `${API_BASE_URL}/fotos/camara/${camara[1]}`;
  const senado = url.match(FOTO_DO_SENADO);
  return senado ? `${API_BASE_URL}/fotos/senado/${senado[1]}` : undefined;
}

import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import EleicaoRecente from './EleicaoRecente';
import type { ResultadoEleitoral } from '@/services/api';

const r = (extra: Partial<ResultadoEleitoral> = {}): ResultadoEleitoral => ({
  ano_eleicao: 2026,
  cargo: 'DEPUTADO_FEDERAL',
  uf: 'MG',
  situacao: 'ELEITO POR QP',
  votos: 3119318,
  turno: 1,
  eleito: true,
  posse_prevista: '2027-02-01',
  aguardando_posse: true,
  ...extra,
});

describe('EleicaoRecente', () => {
  it('eleito que ainda não tomou posse mostra a data da posse e os votos', () => {
    render(<EleicaoRecente resultados={[r()]} />);
    const bloco = screen.getByTestId('eleicao-recente');
    expect(bloco).toHaveTextContent('Eleito em 2026 (Deputado federal) · aguardando posse em 01/02/2027');
    expect(bloco).toHaveTextContent('3.119.318 votos');
  });

  it('eleito que já tomou posse não fala em posse', () => {
    render(<EleicaoRecente resultados={[r({ aguardando_posse: false, ano_eleicao: 2022 })]} />);
    expect(screen.getByTestId('eleicao-recente')).not.toHaveTextContent('aguardando posse');
    expect(screen.getByTestId('eleicao-recente')).toHaveTextContent('Eleito em 2022');
  });

  it('candidato não eleito mostra a situação e o turno em que foi apurado', () => {
    render(<EleicaoRecente resultados={[r({ cargo: 'GOVERNADOR', uf: 'AC', situacao: 'NÃO ELEITO', eleito: false, aguardando_posse: false, turno: 2, votos: 139108 })]} />);
    const bloco = screen.getByTestId('eleicao-recente');
    expect(bloco).toHaveTextContent('Candidato em 2026 (Governador): não eleito');
    expect(bloco).toHaveTextContent('139.108 votos no 2º turno (AC)');
  });

  it('votação não publicada nunca vira zero e sem resultado não renderiza nada', () => {
    const { rerender, container } = render(<EleicaoRecente resultados={[r({ votos: null })]} />);
    expect(screen.getByTestId('eleicao-recente')).toHaveTextContent('votação não publicada');
    expect(screen.getByTestId('eleicao-recente')).not.toHaveTextContent('0 votos');
    rerender(<EleicaoRecente resultados={[]} />);
    expect(container).toBeEmptyDOMElement();
    rerender(<EleicaoRecente />);
    expect(container).toBeEmptyDOMElement();
  });
});

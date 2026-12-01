import React from 'react';
import { render, screen, within } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Page from './page';
import * as api from '@/services/api';

vi.mock('@/components/Header', () => ({ default: () => <div data-testid="mock-header" /> }));
vi.mock('@/services/api', () => ({ fetchCobertura: vi.fn() }));
const cobertura = api.fetchCobertura as unknown as ReturnType<typeof vi.fn>;

const painel = (extra: Partial<api.CoberturaPainel>): api.CoberturaPainel => ({
  painel: 'votacoes',
  titulo: 'Votações',
  fonte: 'Câmara e Senado',
  periodo_inicio: '2003-03-25',
  periodo_fim: '2026-10-14',
  registros: 100,
  unidade: 'votações',
  atualizado_em: '2026-11-12T06:49:00',
  situacao: 'COMPLETA',
  nota: 'ok',
  ...extra,
});

beforeEach(() => cobertura.mockReset());

describe('Como atualizamos', () => {
  it('mostra cada painel com fonte, período, última atualização e situação', async () => {
    cobertura.mockResolvedValue([painel({}), painel({ painel: 'gastos', titulo: 'Gastos', situacao: 'PARCIAL', periodo_inicio: null })]);
    render(<Page />);
    const linha = (await screen.findByRole('row', { name: /Votações/ }));
    expect(linha).toHaveTextContent('Câmara e Senado');
    expect(linha).toHaveTextContent('25 mar 2003 a 14 out 2026');
    expect(linha).toHaveTextContent('12 nov 2026');
    expect(linha).toHaveTextContent('Base completa');
    expect(screen.getByRole('row', { name: /Gastos/ })).toHaveTextContent('n/d');
    expect(screen.getByRole('row', { name: /Gastos/ })).toHaveTextContent('Base parcial');
  });

  it('descreve a rotina diária com os horários e o que ela nunca faz', async () => {
    cobertura.mockResolvedValue([painel({})]);
    render(<Page />);
    await screen.findByRole('row', { name: /Votações/ });
    const rotina = screen.getByRole('region', { name: 'Como é a rotina' });
    expect(within(rotina).getByText(/02h37/)).toBeInTheDocument();
    expect(within(rotina).getByText(/03h23/)).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'O que a rotina nunca faz' })).toHaveTextContent('nunca zero');
  });

  it('sem nenhum painel registrado não inventa tabela', async () => {
    cobertura.mockResolvedValue([]);
    render(<Page />);
    expect(await screen.findByText('Sem informação de cobertura')).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });
});

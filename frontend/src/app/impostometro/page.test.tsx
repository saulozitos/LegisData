import React from 'react';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Page from './page';
import * as api from '@/services/api';

vi.mock('@/components/Header', () => ({ default: () => <div data-testid="mock-header" /> }));
vi.mock('@/components/ReportarErro', () => ({ default: () => <div data-testid="reportar" /> }));
vi.mock('@/services/api', () => ({ getArrecadacao: vi.fn() }));
const consulta = api.getArrecadacao as unknown as ReturnType<typeof vi.fn>;

const dados = (extra: Partial<api.ArrecadacaoDoAno> = {}): api.ArrecadacaoDoAno => ({
  ano: 2026,
  anos_disponiveis: [2026, 2025],
  atualizado_em: '2026-11-12T10:00:00+00:00',
  arrecadacao_total: 2_300_000_000_000,
  por_segundo: 85000,
  ultimo_mes_com_dado: 10,
  por_grupo: [],
  por_mes: [
    { mes: 1, arrecadacao: 200_000_000_000, financeiras: 0, outras: 0 },
    { mes: 2, arrecadacao: 100_000_000_000, financeiras: 0, outras: 0 },
  ],
  por_origem: [
    { origem: 'Operações de Crédito', grupo: 'FINANCEIRA', valor: 2_000_000_000_000 },
    { origem: 'Contribuições', grupo: 'TRIBUTARIA', valor: 1_000_000_000_000 },
  ],
  metodologia: 'Receita realizada da União lançada no SIAFI.',
  ...extra,
});

beforeEach(() => consulta.mockReset());

describe('Impostômetro', () => {
  it('mostra o total do ano, a média por segundo, os meses e a origem de cada valor', async () => {
    consulta.mockResolvedValue(dados());
    render(<Page />);
    const total = await screen.findByRole('region', { name: 'Total do ano' });
    expect(total).toHaveTextContent('Arrecadado em 2026');
    expect(total).toHaveTextContent(/2\.300\.000\.000\.000/);
    expect(total).toHaveTextContent('por segundo');
    expect(total).toHaveTextContent('dados até out/2026');
    expect(screen.getByText('R$ 200 bi')).toBeInTheDocument();
    const linha = screen.getByRole('row', { name: /Operações de Crédito/ });
    expect(within(linha).getByText('Operação financeira')).toBeInTheDocument(); // dívida nova não é "arrecadação"
    expect(screen.getByRole('row', { name: /Contribuições/ })).toHaveTextContent('Arrecadação');
    expect(screen.getByText(/não entram no total arrecadado/)).toBeInTheDocument();
  });

  it('trocar o ano refaz a consulta com o ano escolhido', async () => {
    consulta.mockResolvedValue(dados());
    render(<Page />);
    await screen.findByRole('region', { name: 'Total do ano' });
    consulta.mockResolvedValue(dados({ ano: 2025, arrecadacao_total: 2_000_000_000_000, ultimo_mes_com_dado: 12 }));
    fireEvent.change(screen.getByLabelText('Ano'), { target: { value: '2025' } });
    await waitFor(() => expect(consulta).toHaveBeenLastCalledWith(2025, expect.anything()));
    expect(await screen.findByText('Arrecadado em 2025')).toBeInTheDocument();
  });

  it('sem média por segundo não inventa o número', async () => {
    consulta.mockResolvedValue(dados({ por_segundo: null, ultimo_mes_com_dado: null }));
    render(<Page />);
    const total = await screen.findByRole('region', { name: 'Total do ano' });
    expect(total).not.toHaveTextContent('por segundo');
  });
});

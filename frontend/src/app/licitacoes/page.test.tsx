import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Page from './page';
import * as api from '@/services/api';

vi.mock('@/components/Header', () => ({ default: () => <div data-testid="mock-header" /> }));
vi.mock('@/components/ReportarErro', () => ({ default: () => <div data-testid="reportar" /> }));
vi.mock('@/services/api', () => ({ getLicitacoesAbertas: vi.fn() }));
const consulta = api.getLicitacoesAbertas as unknown as ReturnType<typeof vi.fn>;

const lic = (extra: Partial<api.LicitacaoAberta> = {}): api.LicitacaoAberta => ({
  numero_controle_pncp: 'a-1',
  casa: 'CAMARA',
  orgao: 'CAMARA DOS DEPUTADOS',
  modalidade: 'Pregão - Eletrônico',
  objeto: 'Aquisição de tablets.',
  valor_estimado: 5771377.27,
  situacao: 'Divulgada no PNCP',
  publicada_em: '2026-10-22',
  abertura_propostas: '2026-11-05T08:00:00-03:00',
  encerramento_propostas: '2026-11-17T10:00:00-03:00',
  url_origem: 'https://comprasnet.example/x',
  ...extra,
});

beforeEach(() => consulta.mockReset());

describe('Licitações do Legislativo', () => {
  it('mostra objeto, valor, datas e o link da origem', async () => {
    consulta.mockResolvedValue({ casa: 'ALL', atualizado_em: '2026-11-12T10:00:00-03:00', licitacoes: [lic()] });
    render(<Page />);
    expect(await screen.findByText('Aquisição de tablets.')).toBeInTheDocument();
    expect(screen.getByText(/5\.771\.377/)).toBeInTheDocument();
    expect(screen.getByText('17/11/2026')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Ver a compra na origem' })).toHaveAttribute('href', 'https://comprasnet.example/x');
  });

  it('valor ausente aparece como "não divulgado", nunca como zero', async () => {
    consulta.mockResolvedValue({ casa: 'ALL', atualizado_em: null, licitacoes: [lic({ valor_estimado: null })] });
    render(<Page />);
    expect(await screen.findByText('não divulgado')).toBeInTheDocument();
    expect(screen.queryByText(/R\$\s*0,00/)).not.toBeInTheDocument();
  });

  it('trocar a Casa refaz a consulta e sem resultado mostra o estado vazio', async () => {
    consulta.mockResolvedValue({ casa: 'ALL', atualizado_em: null, licitacoes: [lic()] });
    render(<Page />);
    await screen.findByText('Aquisição de tablets.');
    consulta.mockResolvedValue({ casa: 'SENADO', atualizado_em: null, licitacoes: [] });
    fireEvent.click(screen.getByRole('button', { name: 'Senado' }));
    await waitFor(() => expect(consulta).toHaveBeenLastCalledWith('SENADO', expect.anything()));
    expect(await screen.findByText('Nenhuma licitação aberta')).toBeInTheDocument();
  });
});

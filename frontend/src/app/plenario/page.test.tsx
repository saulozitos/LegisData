import React from 'react';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Page from './page';
import * as api from '@/services/api';

vi.mock('@/components/Header', () => ({ default: () => <div data-testid="mock-header" /> }));
vi.mock('@/components/ReportarErro', () => ({ default: () => <div data-testid="reportar" /> }));
vi.mock('@/services/api', () => ({ getAgendaDoPlenario: vi.fn() }));
const agenda = api.getAgendaDoPlenario as unknown as ReturnType<typeof vi.fn>;

const sessao = (extra: Partial<api.SessaoDoPlenario> = {}): api.SessaoDoPlenario => ({
  id: 1,
  casa: 'CAMARA',
  inicio: '2026-11-12T14:00:00-03:00',
  fim: null,
  situacao: 'Agendada',
  tipo: 'Sessão Deliberativa',
  descricao: 'Extraordinária',
  local: 'Plenário da Câmara dos Deputados',
  url_registro: 'https://youtu.be/abc',
  pauta_confirmada: true,
  itens: [],
  ...extra,
});

const resposta = (sessoes: api.SessaoDoPlenario[]): api.AgendaDoPlenarioResponse => ({
  inicio: '2026-11-05',
  fim: '2026-12-10',
  casa: 'ALL',
  atualizado_em: '2026-11-12T10:00:00-03:00',
  sessoes,
  aviso: 'A agenda pode mudar até a hora da sessão.',
});

beforeEach(() => agenda.mockReset());

describe('Agenda e pauta do Plenário', () => {
  it('agrupa por dia, mostra a Casa, a situação, o vídeo e o aviso da fonte', async () => {
    agenda.mockResolvedValue(
      resposta([
        sessao(),
        sessao({ id: 2, casa: 'SENADO', inicio: '2026-11-12T16:00:00-03:00', pauta_confirmada: false, url_registro: null }),
        sessao({ id: 3, inicio: '2026-11-13T10:00:00-03:00' }),
      ])
    );
    render(<Page />);
    const quinta = await screen.findByRole('region', { name: /12 de novembro de 2026/ });
    expect(within(quinta).getAllByRole('listitem').length).toBeGreaterThanOrEqual(2);
    expect(within(quinta).getByText('Pauta ainda não confirmada')).toBeInTheDocument();
    expect(within(quinta).getByRole('link', { name: /Ver o registro da sessão/ })).toHaveAttribute('href', 'https://youtu.be/abc');
    expect(screen.getByRole('region', { name: /13 de novembro de 2026/ })).toBeInTheDocument();
    expect(screen.getByText(/pode mudar até a hora da sessão/)).toBeInTheDocument();
    expect(screen.getByText(/atualizado em/)).toBeInTheDocument();
  });

  it('sessão sem pauta diz que a pauta não foi publicada, sem inventar itens', async () => {
    agenda.mockResolvedValue(resposta([sessao()]));
    render(<Page />);
    expect(await screen.findByText('Pauta ainda não publicada pela Casa.')).toBeInTheDocument();
    expect(screen.queryByText(/Pauta \(/)).not.toBeInTheDocument();
  });

  it('a pauta lista os itens e liga ao voto quando a proposição está na base', async () => {
    agenda.mockResolvedValue(
      resposta([
        sessao({
          itens: [
            { ordem: 1, topico: 'Requerimentos', regime: 'Urgência', titulo: 'PL 4321/2025', ementa: 'Trata de algo.', proposicao_id: 'uid-1' },
            { ordem: 2, topico: null, regime: null, titulo: 'Matéria sem cadastro', ementa: null, proposicao_id: null },
          ],
        }),
      ])
    );
    render(<Page />);
    expect(await screen.findByText('Pauta (2 itens)')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'PL 4321/2025' })).toHaveAttribute('href', '/?proposicao=uid-1');
    expect(screen.queryByRole('link', { name: 'Matéria sem cadastro' })).not.toBeInTheDocument();
    expect(screen.getByText('(Urgência)')).toBeInTheDocument();
  });

  it('trocar a Casa refaz a consulta com o filtro', async () => {
    agenda.mockResolvedValue(resposta([sessao()]));
    render(<Page />);
    await screen.findByText('Pauta ainda não publicada pela Casa.');
    fireEvent.click(screen.getByRole('button', { name: 'Senado' }));
    await waitFor(() => expect(agenda).toHaveBeenLastCalledWith({ casa: 'SENADO' }, expect.anything()));
    expect(screen.getByRole('button', { name: 'Senado' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('sem sessões mostra o estado vazio', async () => {
    agenda.mockResolvedValue(resposta([]));
    render(<Page />);
    expect(await screen.findByText('Sem sessões neste período')).toBeInTheDocument();
  });
});

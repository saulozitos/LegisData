import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Page from './page';
import * as api from '@/services/api';
import { fullDossier } from '@/test/dossier';
import { CHAVE_MONITORANDO } from '@/lib/monitorando';

vi.mock('@/components/Header', () => ({ default: () => <div data-testid="mock-header" /> }));
vi.mock('@/services/api', () => ({ getPoliticianDossier: vi.fn() }));
const dossie = api.getPoliticianDossier as unknown as ReturnType<typeof vi.fn>;

beforeEach(() => {
  window.localStorage.clear();
  dossie.mockReset();
});

describe('Monitorando', () => {
  it('sem ninguém monitorado explica como seguir e não consulta a API', () => {
    render(<Page />);
    expect(screen.getByText('Você ainda não monitora ninguém')).toBeInTheDocument();
    expect(dossie).not.toHaveBeenCalled();
  });

  it('mostra os números de cada monitorado e deixa parar de seguir', async () => {
    window.localStorage.setItem(CHAVE_MONITORANDO, JSON.stringify([{ id: 'abc', nome: 'Fulano', detalhe: 'Deputado · PT' }]));
    dossie.mockResolvedValue(fullDossier());
    render(<Page />);
    expect(await screen.findByText('Presença nas sessões')).toBeInTheDocument();
    expect(dossie).toHaveBeenCalledWith('abc', expect.anything());
    expect(screen.getByRole('link', { name: 'Abrir o perfil completo' })).toHaveAttribute('href', '/?aba=raiox&politico=abc');
    fireEvent.click(screen.getByRole('button', { name: 'Deixar de monitorar Fulano' }));
    await waitFor(() => expect(screen.getByText('Você ainda não monitora ninguém')).toBeInTheDocument());
  });
});

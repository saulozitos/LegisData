import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Page from './page';

vi.mock('@/components/Header', () => ({ default: () => <div data-testid="mock-header" /> }));

describe('Dicionário político', () => {
  it('lista os termos em ordem alfabética', () => {
    render(<Page />);
    const termos = screen.getAllByRole('term').map((t) => t.textContent as string);
    expect(termos.length).toBeGreaterThan(20);
    expect(termos).toEqual([...termos].sort((a, b) => a.localeCompare(b, 'pt-BR')));
  });

  it('busca ignora acento e caixa e procura também no significado', () => {
    render(<Page />);
    fireEvent.change(screen.getByRole('searchbox', { name: /Buscar termo/ }), { target: { value: 'QUORUM' } });
    expect(screen.getAllByRole('term').map((t) => t.textContent)).toContain('Quórum');
    fireEvent.change(screen.getByRole('searchbox', { name: /Buscar termo/ }), { target: { value: 'três quintos' } });
    expect(screen.getAllByRole('term').map((t) => t.textContent)).toEqual(['PEC']);
  });

  it('avisa quando nada casa', () => {
    render(<Page />);
    fireEvent.change(screen.getByRole('searchbox', { name: /Buscar termo/ }), { target: { value: 'zzzz' } });
    expect(screen.getByRole('status')).toHaveTextContent('Nenhum termo encontrado');
    expect(screen.queryAllByRole('term')).toHaveLength(0);
  });
});

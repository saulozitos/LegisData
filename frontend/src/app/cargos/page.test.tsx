import React from 'react';
import { render, screen, within } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Page from './page';

vi.mock('@/components/Header', () => ({ default: () => <div data-testid="mock-header" /> }));

describe('Cargos do poder público federal', () => {
  it('lista cada cargo com mandato, forma de chegada e base legal', () => {
    render(<Page />);
    expect(screen.getByRole('heading', { level: 1, name: /Cargos do poder público federal/ })).toBeInTheDocument();
    const itens = screen.getAllByRole('listitem');
    expect(itens).toHaveLength(6);
    const senador = itens.find((i) => within(i).queryByRole('heading', { name: 'Senador' }))!;
    expect(senador).toHaveTextContent('8 anos');
    expect(senador).toHaveTextContent('81 no total');
    expect(senador).toHaveTextContent('CF, arts. 46 e 52');
    expect(screen.getByRole('heading', { name: 'Deputado federal' }).closest('li')).toHaveTextContent('513');
  });

  it('não escreve valor em reais: o que cada um recebe vem da base, com fonte', () => {
    render(<Page />);
    expect(document.body.textContent).not.toMatch(/R\$/);
  });
});

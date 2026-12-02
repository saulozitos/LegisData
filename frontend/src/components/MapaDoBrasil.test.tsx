import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import MapaDoBrasil from './MapaDoBrasil';
import { CAMINHOS_DOS_ESTADOS } from '@/lib/malhaBrasil';

describe('MapaDoBrasil', () => {
  it('desenha os 27 estados como botões acessíveis', () => {
    render(<MapaDoBrasil aoEscolher={() => {}} />);
    expect(Object.keys(CAMINHOS_DOS_ESTADOS)).toHaveLength(27);
    expect(screen.getAllByRole('button')).toHaveLength(27);
    expect(screen.getByRole('button', { name: 'SP' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('clicar escolhe o estado e clicar de novo no marcado limpa', () => {
    const escolher = vi.fn();
    const { rerender } = render(<MapaDoBrasil aoEscolher={escolher} />);
    fireEvent.click(screen.getByRole('button', { name: 'MG' }));
    expect(escolher).toHaveBeenLastCalledWith('MG');
    rerender(<MapaDoBrasil selecionada="MG" aoEscolher={escolher} />);
    expect(screen.getByRole('button', { name: 'MG' })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(screen.getByRole('button', { name: 'MG' }));
    expect(escolher).toHaveBeenLastCalledWith(null);
  });

  it('funciona pelo teclado (Enter e espaço)', () => {
    const escolher = vi.fn();
    render(<MapaDoBrasil aoEscolher={escolher} />);
    fireEvent.keyDown(screen.getByRole('button', { name: 'BA' }), { key: 'Enter' });
    fireEvent.keyDown(screen.getByRole('button', { name: 'RS' }), { key: ' ' });
    expect(escolher.mock.calls).toEqual([['BA'], ['RS']]);
  });

  it('usa a descrição de cada estado quando informada', () => {
    render(<MapaDoBrasil aoEscolher={() => {}} descricao={(uf) => `${uf}: teste`} />);
    expect(screen.getByRole('button', { name: 'AC: teste' })).toBeInTheDocument();
  });
});

import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';
import BotaoMonitorar from './BotaoMonitorar';
import { CHAVE_MONITORANDO, MAXIMO_MONITORADOS } from '@/lib/monitorando';

beforeEach(() => window.localStorage.clear());

describe('BotaoMonitorar', () => {
  it('alterna entre Monitorar e Monitorando e guarda no navegador', () => {
    render(<BotaoMonitorar item={{ id: 'p1', nome: 'Ana', detalhe: 'Deputada · PT' }} />);
    const botao = screen.getByRole('button', { name: 'Monitorar' });
    expect(botao).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(botao);
    expect(screen.getByRole('button', { name: 'Monitorando' })).toHaveAttribute('aria-pressed', 'true');
    expect(window.localStorage.getItem(CHAVE_MONITORANDO)).toContain('"p1"');
    fireEvent.click(screen.getByRole('button', { name: 'Monitorando' }));
    expect(screen.getByRole('button', { name: 'Monitorar' })).toBeInTheDocument();
  });

  it('com a lista cheia não deixa seguir mais um, mas deixa parar de seguir quem já está', () => {
    window.localStorage.setItem(
      CHAVE_MONITORANDO,
      JSON.stringify(Array.from({ length: MAXIMO_MONITORADOS }, (_, i) => ({ id: `x${i}`, nome: `X${i}` })))
    );
    const { unmount } = render(<BotaoMonitorar item={{ id: 'novo', nome: 'Novo' }} />);
    expect(screen.getByRole('button', { name: 'Monitorar' })).toBeDisabled();
    unmount();
    render(<BotaoMonitorar item={{ id: 'x0', nome: 'X0' }} />);
    expect(screen.getByRole('button', { name: 'Monitorando' })).toBeEnabled();
  });
});

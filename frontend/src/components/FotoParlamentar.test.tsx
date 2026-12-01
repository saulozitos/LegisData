import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import FotoParlamentar from './FotoParlamentar';

describe('FotoParlamentar', () => {
  it('prefere a foto normalizada da API e volta à oficial quando a API não tem a imagem', () => {
    render(<FotoParlamentar url="https://www.camara.leg.br/internet/deputado/bandep/209787.jpg" nome="Nikolas" />);
    const img = screen.getByRole('img');
    expect(img.getAttribute('src')).toMatch(/\/fotos\/camara\/209787$/);
    fireEvent.error(img);
    expect(screen.getByRole('img')).toHaveAttribute('src', 'https://www.camara.leg.br/internet/deputado/bandep/209787.jpg');
    fireEvent.error(screen.getByRole('img'));
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
    expect(screen.getByText('N')).toBeInTheDocument();
  });

  it('foto do Senado também passa pela API, com o código do senador', () => {
    render(<FotoParlamentar url="https://legis.senado.leg.br/senadores/fotos-oficiais/5672" nome="Alan Rick" />);
    expect(screen.getByRole('img').getAttribute('src')).toMatch(/\/fotos\/senado\/5672$/);
  });

  it('mostra a foto com texto alternativo, em proporção 4:5 e carregamento preguiçoso', () => {
    render(<FotoParlamentar url="https://www.camara.leg.br/internet/deputado/bandep/1.jpg" nome="Ana Souza" tamanho="xl" />);
    const img = screen.getByRole('img', { name: 'Foto de Ana Souza' });
    expect(img).toHaveAttribute('width', '168');
    expect(img).toHaveAttribute('height', '210');
    expect(img).toHaveAttribute('loading', 'lazy');
    expect(img).toHaveAttribute('referrerpolicy', 'no-referrer');
  });

  it('sem foto ou com foto que não carrega, mostra as iniciais', () => {
    const { unmount } = render(<FotoParlamentar url={null} nome="Ana Maria Souza" />);
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
    expect(screen.getByText('AS')).toBeInTheDocument();
    unmount();
    render(<FotoParlamentar url="https://www.camara.leg.br/internet/deputado/bandep/2.jpg" nome="Beto" />);
    fireEvent.error(screen.getByRole('img')); // a normalizada falha e cai na oficial
    fireEvent.error(screen.getByRole('img')); // a oficial também falha
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
    expect(screen.getByText('B')).toBeInTheDocument();
  });

  it('recusa endereço que não é http(s)', () => {
    render(<FotoParlamentar url="javascript:alert(1)" nome="Zé" />);
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it('volta a tentar quando a foto muda depois de uma falha', () => {
    const { rerender } = render(<FotoParlamentar url="https://exemplo.gov.br/a.jpg" nome="Ana" />);
    fireEvent.error(screen.getByRole('img'));
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
    rerender(<FotoParlamentar url="https://exemplo.gov.br/b.jpg" nome="Ana" />);
    expect(screen.getByRole('img')).toHaveAttribute('src', 'https://exemplo.gov.br/b.jpg');
  });
});

import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ReportarErro from './ReportarErro';

const enviar = vi.fn();
vi.mock('@/services/api', () => ({ enviarRelatoDeErro: (...a: unknown[]) => enviar(...a) }));

function abrir() {
  fireEvent.click(screen.getByRole('button', { name: 'Encontrou uma informação incorreta?' }));
}

describe('ReportarErro', () => {
  beforeEach(() => {
    enviar.mockReset();
  });

  it('envia o relato já ligado ao político e à seção consultados', async () => {
    enviar.mockResolvedValue({ mensagem: 'Recebemos o seu relato.' });
    render(<ReportarErro alvoTipo="POLITICO" alvoId="abc" alvoRotulo="Fulano" secao="Histórico partidário" />);
    abrir();
    fireEvent.change(screen.getByLabelText(/O que está errado/), { target: { value: 'O partido de 2018 está errado.' } });
    fireEvent.change(screen.getByLabelText(/E-mail/), { target: { value: 'a@b.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'Enviar relato' }));
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Recebemos o seu relato.'));
    expect(enviar).toHaveBeenCalledWith(
      expect.objectContaining({
        alvo_tipo: 'POLITICO',
        alvo_id: 'abc',
        alvo_rotulo: 'Fulano',
        secao: 'Histórico partidário',
        descricao: 'O partido de 2018 está errado.',
        contato: 'a@b.com',
        website: null,
      }),
    );
  });

  it('só habilita o envio com descrição de pelo menos 10 caracteres', () => {
    render(<ReportarErro alvoTipo="PAINEL" alvoId="votacoes" />);
    abrir();
    const botao = screen.getByRole('button', { name: 'Enviar relato' });
    expect(botao).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/O que está errado/), { target: { value: 'curto' } });
    expect(botao).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/O que está errado/), { target: { value: 'texto bem longo agora' } });
    expect(botao).toBeEnabled();
  });

  it('mostra o motivo quando a API recusa (ex.: CPF no texto) e mantém o que foi digitado', async () => {
    enviar.mockImplementation(async () => {
      throw new Error('O texto parece conter um CPF.');
    });
    render(<ReportarErro alvoTipo="VOTACAO" alvoId="v1" />);
    abrir();
    fireEvent.change(screen.getByLabelText(/O que está errado/), { target: { value: 'meu texto com problema' } });
    fireEvent.click(screen.getByRole('button', { name: 'Enviar relato' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('parece conter um CPF'));
    expect(screen.getByLabelText(/O que está errado/)).toHaveValue('meu texto com problema');
  });

  it('usa o rótulo pedido no botão e fecha o formulário', () => {
    render(<ReportarErro alvoTipo="CLASSIFICACAO" rotulo="Discorda desta classificação?" />);
    fireEvent.click(screen.getByRole('button', { name: 'Discorda desta classificação?' }));
    fireEvent.click(screen.getByRole('button', { name: 'Fechar' }));
    expect(screen.getByRole('button', { name: 'Discorda desta classificação?' })).toBeInTheDocument();
  });

  it('no direito de resposta o contato é obrigatório e o relato segue com a natureza própria', async () => {
    enviar.mockResolvedValue({ mensagem: 'Recebemos o seu pedido de direito de resposta.' });
    render(<ReportarErro alvoTipo="POLITICO" alvoId="abc" alvoRotulo="Fulano" natureza="DIREITO_DE_RESPOSTA" />);
    fireEvent.click(screen.getByRole('button', { name: 'Direito de resposta' }));
    expect(screen.getByLabelText(/E-mail para retorno \(obrigatório\)/)).toBeRequired();
    fireEvent.change(screen.getByLabelText(/Qual é a sua versão/), { target: { value: 'A minha versão dos fatos é esta.' } });
    fireEvent.change(screen.getByLabelText(/E-mail/), { target: { value: 'fulano@exemplo.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'Enviar pedido' }));
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('direito de resposta'));
    expect(enviar).toHaveBeenCalledWith(expect.objectContaining({ natureza: 'DIREITO_DE_RESPOSTA', contato: 'fulano@exemplo.com' }));
  });

  it('o relato comum segue como ERRO e com contato opcional', async () => {
    enviar.mockResolvedValue({ mensagem: 'ok' });
    render(<ReportarErro alvoTipo="PAINEL" alvoId="votacoes" />);
    abrir();
    expect(screen.getByLabelText(/E-mail para retorno \(opcional\)/)).not.toBeRequired();
    fireEvent.change(screen.getByLabelText(/O que está errado/), { target: { value: 'Esse número está errado mesmo.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Enviar relato' }));
    await waitFor(() => expect(enviar).toHaveBeenCalledWith(expect.objectContaining({ natureza: 'ERRO' })));
  });
});

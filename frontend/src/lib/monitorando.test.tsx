import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';
import { CHAVE_MONITORANDO, MAXIMO_MONITORADOS, useMonitorando } from '@/lib/monitorando';

beforeEach(() => window.localStorage.clear());

describe('useMonitorando', () => {
  it('segue e deixa de seguir, guardando só no navegador', () => {
    const { result } = renderHook(() => useMonitorando());
    expect(result.current.lista).toEqual([]);
    act(() => result.current.alternar({ id: 'a', nome: 'Ana', detalhe: 'Deputada · PT' }));
    expect(result.current.monitora('a')).toBe(true);
    expect(JSON.parse(window.localStorage.getItem(CHAVE_MONITORANDO) as string)).toEqual([
      { id: 'a', nome: 'Ana', detalhe: 'Deputada · PT' },
    ]);
    act(() => result.current.alternar({ id: 'a', nome: 'Ana' }));
    expect(result.current.monitora('a')).toBe(false);
    expect(result.current.lista).toEqual([]);
  });

  it('dois componentes veem a mesma lista', () => {
    const a = renderHook(() => useMonitorando());
    const b = renderHook(() => useMonitorando());
    act(() => a.result.current.alternar({ id: 'x', nome: 'X' }));
    expect(b.result.current.monitora('x')).toBe(true);
    act(() => b.result.current.remover('x'));
    expect(a.result.current.lista).toEqual([]);
  });

  it('ignora armazenamento corrompido ou com itens inválidos', () => {
    window.localStorage.setItem(CHAVE_MONITORANDO, '{não é json');
    expect(renderHook(() => useMonitorando()).result.current.lista).toEqual([]);
    window.localStorage.setItem(CHAVE_MONITORANDO, JSON.stringify([{ id: 1 }, null, { id: 'ok', nome: 'Ok' }]));
    expect(renderHook(() => useMonitorando()).result.current.lista).toEqual([{ id: 'ok', nome: 'Ok' }]);
  });

  it('não passa do limite de monitorados', () => {
    const { result } = renderHook(() => useMonitorando());
    for (let i = 0; i < MAXIMO_MONITORADOS + 5; i++) act(() => result.current.alternar({ id: `p${i}`, nome: `P${i}` }));
    expect(result.current.lista).toHaveLength(MAXIMO_MONITORADOS);
    expect(result.current.cheio).toBe(true);
  });

  it('funciona mesmo com o armazenamento bloqueado', () => {
    const original = Storage.prototype.setItem;
    Storage.prototype.setItem = () => {
      throw new Error('bloqueado');
    };
    try {
      const { result } = renderHook(() => useMonitorando());
      expect(() => act(() => result.current.alternar({ id: 'a', nome: 'A' }))).not.toThrow();
    } finally {
      Storage.prototype.setItem = original;
    }
  });
});

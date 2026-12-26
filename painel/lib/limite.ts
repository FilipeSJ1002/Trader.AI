// Freio de tentativas por instância. O bloqueio principal é a regra no firewall da Vercel.
const JANELA_MS = 15 * 60 * 1000;
const MAXIMO = 8;
const erros = new Map<string, number[]>();

const recentes = (ip: string, agora: number) => (erros.get(ip) ?? []).filter((t) => agora - t < JANELA_MS);

export const bloqueado = (ip: string, agora = Date.now()) => recentes(ip, agora).length >= MAXIMO;

export function anotarErro(ip: string, agora = Date.now()): void {
  if (erros.size > 5000) erros.clear();
  erros.set(ip, [...recentes(ip, agora), agora]);
}

export const limparErros = (ip: string) => void erros.delete(ip);

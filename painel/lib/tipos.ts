export type Serie = {
  id: string; retornos: number[]; retorno: number; queda: number; sharpe: number | null; t: number | null;
};
export type Execucao = {
  em_utc: string; dia: string; patrimonio: number; exposicao_ideal: number; exposicao_real: number;
  desvio: number; ordens: number; falhas: number; negociado: number; deslizamento: number | null;
};
export type Vivo = {
  gerado_em: string; inicio: string;
  freio: { limite: number; pico: number | null; disparado_em: string | null };
  patrimonio: [string, number][];
  execucoes: Execucao[];
  alvo: { dia: string | null; pesos: Record<string, number> };
  posicao: Record<string, number> | null;
  motores: Record<string, Record<string, number>>;
  comparacao: {
    dias: { dia: string; executado: number; ideal: number; atraso_h: number }[]; seguidos: number; limite: number;
  };
  registro: { dias: string[]; series: Serie[] };
};
export type Medida = { nome: string; valor: number; erro?: number };
export type Plano = {
  nome: string; classe: string; retorno: number; ao_ano: number | null; sharpe: number | null; queda: number;
  periodos: (number | null)[]; anos: Record<string, number | null>;
  como: string | null; risco: string | null; destino: string | null;
};
export type Historico = {
  gerado_em: string; periodo: [string, string];
  versoes: {
    id: string; quando: string; nome: string; situacao: string; ideia: string; numero: string; rotulo: string;
    fim: string | null;
  }[];
  mesmo_periodo: { nome: string; id: string; valor: number; nota: string }[];
  curvas: { dias: string[]; series: { id: string; nome: string; valores: number[] }[] };
  planos: Plano[];
  estresse: { cenario: string; retorno: number; sharpe: number; queda: number }[];
  escolha: { nome: string; ate_2024: number; depois: number }[];
  regras: { tipo: string; regra: string; antes: number; depois: number }[];
  modelos: {
    prazo: Medida[]; janela: Medida[]; confianca: Medida[];
    algoritmo: (Medida & { com_funding: number })[];
    rede: { nome: string; erro_validacao: number; retorno: number; operacoes: number }[];
    alavancagem: { nome: string; retorno: number; erro: number; queda: number; zeradas: number }[];
  };
  testnet_v9: { dias: string[]; saldo: number[] };
  roteiro: { etapa: string; pronto_quando: string; situacao: string }[];
};

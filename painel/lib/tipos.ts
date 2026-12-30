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
  patrimonio_btc?: (number | null)[];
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
  acoes?: {
    periodo: [string, string];
    planos: { nome: string; referencia: boolean; classe: string; ao_ano: number; sharpe: number; queda: number; periodos: number[] }[];
    com_v10: { nome: string; retorno: number; sharpe: number; queda: number }[];
  };
  roteiro: { etapa: string; pronto_quando: string; situacao: string }[];
};
export type Efeito = "positivo" | "negativo" | "neutro";
export type Noticia = {
  id: number; fonte: string; link: string; publicada: string; titulo: string; original: string;
  relevancia: "alta" | "media" | "baixa" | null; efeito: Efeito | null; ativos: string[];
  observacao: string | null; tambem: { fonte: string; link: string }[];
};
export type Noticias = {
  gerado_em: string;
  ia: { ok: boolean; login: boolean; modelo: string | null; desde: string | null };
  fontes: { nome: string; erro: boolean; em_24h: number }[];
  panorama: { em: string; texto: string } | null;
  hoje: { humor: number | null; lidas: number; positivas: number; negativas: number; neutras: number };
  itens: Noticia[];
  dias: { dia: string; humor: number | null; btc_seguinte: number | null; positivas: number; negativas: number; neutras: number }[];
  placar: { dias: number; acertos: number; sempre_igual: number };
};
export type Acoes = {
  gerado_em: string; capital: number; faixa: number; problema: string | null;
  custos: { taxa: number; taxa_minima: number; imposto_dividendo: number };
  contas: {
    id: string; valor: number; retorno: number; caixa: number; taxas: number; dividendos: number; ordens: number;
    posicao: Record<string, number>; meta: Record<string, number>; decisao: string | null;
  }[];
  quando: string[]; valores: Record<string, number[]>;
  lancamentos: {
    conta: string; em: string; pregao: string; tipo: "compra" | "venda" | "dividendo" | "desdobramento";
    ativo: string; qtd: number; caixa: number; preco: number; taxa: number;
  }[];
};

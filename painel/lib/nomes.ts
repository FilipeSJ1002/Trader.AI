// A cor acompanha a estratégia em todas as páginas.
export const NOMES: Record<string, string> = {
  carteira: "V10 (as três peças)", classificador: "Classificador", tendencia: "Tendência do BTC",
  carry: "Carry de funding", v9: "V9", btc100: "Regime BTC 100", carry7: "Carry (7 dias)",
  segurar6: "Segurar 6 moedas", segurar11: "Segurar 11 moedas", v10: "V10", segurar: "Segurar 6 moedas",
  cdi: "CDI (em R$)", freio: "SPY com freio", momentum: "Momentum, 3 melhores", segurar_spy: "Segurar SPY",
};
export const CORES: Record<string, string> = {
  carteira: "var(--s1)", v10: "var(--s1)", classificador: "var(--s2)", v9: "var(--s2)",
  tendencia: "var(--s3)", btc100: "var(--s3)", carry: "var(--s4)", carry7: "var(--s4)",
  cdi: "var(--s5)", segurar: "var(--ref)", segurar6: "var(--ref)", segurar11: "var(--ref)", btc: "var(--ref)",
  freio: "var(--s1)", momentum: "var(--s2)", segurar_spy: "var(--ref)",
};
export const cor = (id: string) => CORES[id] ?? "var(--s1)";

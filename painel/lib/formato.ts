const nf = (casas: number, extra: Intl.NumberFormatOptions = {}) =>
  new Intl.NumberFormat("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas, ...extra });
const menos = (s: string) => s.replace("-", "−");

export const usd = (v: number) => `US$ ${menos(nf(2).format(v))}`;
export const pct = (v: number, casas = 1) => `${menos(nf(casas).format(v * 100))}%`;
export const pctSinal = (v: number, casas = 1) =>
  `${menos(nf(casas, { signDisplay: "exceptZero" }).format(v * 100))}%`;
export const numero = (v: number, casas = 2) => menos(nf(casas).format(v));

export const humorEmPalavras = (h: number | null) =>
  h === null ? "–" : Math.abs(h) < 0.1 ? "Neutro" : `${Math.abs(h) < 0.4 ? "Pouco " : ""}${h > 0 ? "positivo" : "negativo"}`.replace(/^./, (l) => l.toUpperCase());

export type Formato = "usd" | "pct" | "pctSinal" | "numero" | "capital";
export const FORMATOS: Record<Formato, (v: number) => string> = {
  usd, pct: (v) => pct(v), pctSinal: (v) => pctSinal(v), numero: (v) => numero(v),
  capital: (v) => `US$ ${menos(nf(0).format(v * 100))}`,
};

/** Rótulo de eixo: só as casas que o passo entre as marcas pede. */
export function rotuloDeEixo(formato: Formato, marcas: number[]): (v: number) => string {
  const passo = marcas.length > 1 ? Math.min(...marcas.slice(1).map((m, i) => m - marcas[i])) : 1;
  const casas = (p: number) => Math.min(3, Math.max(0, -Math.floor(Math.log10(p) + 1e-9)));
  if (formato === "usd") return (v) => menos(nf(passo < 1 ? 2 : 0).format(v));
  if (formato === "pct" || formato === "pctSinal") {
    const f = formato === "pct" ? pct : pctSinal;
    return (v) => f(v, casas(passo * 100));
  }
  return FORMATOS[formato];
}

const BRT = "America/Sao_Paulo";
export const dataHora = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", { timeZone: BRT, day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
export const dia = (d: string) => d.slice(0, 10).split("-").reverse().join("/");

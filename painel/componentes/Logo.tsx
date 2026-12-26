// Três linhas que viram uma: as três peças da V10, nas cores que cada uma tem nos gráficos.
export const Logo = ({ tamanho }: { tamanho: number }) => (
  <svg width={tamanho} height={tamanho} viewBox="4 6 56 52" fill="none" strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
    <path d="M9 19H17L32 34" stroke="var(--s2)" />
    <path d="M9 51H17L32 36" stroke="var(--s3)" />
    <path d="M9 35H30" stroke="var(--s4)" />
    <path d="M32 35L54 13" stroke="var(--s1)" />
  </svg>
);

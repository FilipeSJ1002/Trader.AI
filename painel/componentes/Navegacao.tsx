"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

const PAGINAS = [["/", "Ao vivo"], ["/noticias", "Notícias"], ["/acoes", "Ações"], ["/registro", "Registro"], ["/versoes", "Versões"], ["/modelos", "Modelos"], ["/testes", "Testes"]] as const;

export function Navegacao() {
  const atual = usePathname(), router = useRouter();
  useEffect(() => {                       // o computador envia de hora em hora; 15 min basta
    const id = setInterval(() => { if (document.visibilityState === "visible") router.refresh(); }, 15 * 60 * 1000);
    return () => clearInterval(id);
  }, [router]);
  return (
    <nav aria-label="Páginas">{PAGINAS.map(([para, nome]) => (
      <Link key={para} href={para} prefetch={false} aria-current={atual === para ? "page" : undefined}>{nome}</Link>))}</nav>
  );
}

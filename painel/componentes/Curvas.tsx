"use client";
import { useState } from "react";
import { cor } from "@/lib/nomes";
import { Linhas } from "./Linhas";

const PERIODOS = [["Tudo", ""], ["2025–26", "2025-01-01"], ["2026", "2026-01-01"], ["Últimos 6 meses", "2026-06-24"]] as const;

export function Curvas({ dias, series }: { dias: string[]; series: { id: string; nome: string; valores: number[] }[] }) {
  const [desde, setDesde] = useState("");
  const i = Math.max(0, dias.findIndex((d) => d >= desde));
  return (
    <>
      <div className="filtros" role="group" aria-label="Período">{PERIODOS.map(([n, d]) => (
        <button key={n} type="button" aria-pressed={desde === d} onClick={() => setDesde(d)}>{n}</button>))}</div>
      <Linhas titulo="Quanto virariam US$ 100" descricao="Teste com dados do passado, já descontados taxas e funding. Escala logarítmica: a mesma distância é o mesmo ganho em porcentagem."
        x={dias.slice(i)} formato="capital" log altura={360}
        series={series.map((s) => ({ id: s.id, nome: s.id === "v10" ? "V10 (três peças)" : s.id === "v9" ? "V9" : s.nome, cor: cor(s.id), valores: s.valores.slice(i).map((v) => v / s.valores[i]) }))} />
    </>
  );
}

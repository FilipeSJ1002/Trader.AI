"use client";
import { type KeyboardEvent, type PointerEvent, useEffect, useMemo, useRef, useState } from "react";
import { type Formato, FORMATOS, rotuloDeEixo } from "@/lib/formato";

export type SerieLinha = { id: string; nome: string; cor: string; valores: (number | null)[]; tracejada?: boolean };
type Props = {
  titulo: string; descricao?: string; x: string[]; series: SerieLinha[]; formato: Formato;
  altura?: number; log?: boolean; referencia?: { valor: number; nome: string }; hora?: boolean;
  /** Uma linha a mais, que só aparece quando a pessoa liga. */
  comparar?: { botao: string; explicacao: string; serie: SerieLinha };
};

const RESPIRO = { cima: 12, baixo: 26 };
const DIA = 86_400_000;

export function useLargura<T extends HTMLElement>(inicial: number) {
  const ref = useRef<T>(null);
  const [largura, setLargura] = useState(inicial);
  useEffect(() => {
    if (!ref.current) return;
    const o = new ResizeObserver(([e]) => setLargura(Math.max(260, e.contentRect.width)));
    o.observe(ref.current);
    return () => o.disconnect();
  }, []);
  return [ref, largura] as const;
}

export function marcas(min: number, max: number, n = 5): number[] {
  const bruto = (max - min) / n, base = 10 ** Math.floor(Math.log10(bruto));
  const passo = [1, 2, 2.5, 5, 10].map((m) => m * base).find((p) => p >= bruto)!;
  const saida: number[] = [];
  for (let v = Math.ceil(min / passo - 1e-9) * passo; v <= max + passo * 1e-6; v += passo) saida.push(Math.abs(v) < passo / 1e6 ? 0 : v);
  return saida;
}

function marcasDeTempo(ini: number, fim: number, largura: number, hora?: boolean) {
  const vagas = Math.max(2, Math.floor(largura / 90)), dias = (fim - ini) / DIA;
  const f = (o: Intl.DateTimeFormatOptions) => (t: number) =>
    new Date(t).toLocaleString("pt-BR", { timeZone: hora ? "America/Sao_Paulo" : "UTC", ...o }).replace(" de ", "/").replace(".", "");
  if (dias > 700) {
    const a0 = new Date(ini).getUTCFullYear() + 1, a1 = new Date(fim).getUTCFullYear();
    return Array.from({ length: a1 - a0 + 1 }, (_, i) => ({ t: Date.UTC(a0 + i, 0, 1), r: String(a0 + i) }));
  }
  const rotulo = dias < 2 ? f({ hour: "2-digit", minute: "2-digit" }) : dias > 150 ? f({ month: "short", year: "2-digit" }) : f({ day: "2-digit", month: "2-digit" });
  if (fim === ini) return [{ t: ini, r: rotulo(ini) }];
  const passo = dias < 2 ? (fim - ini) / vagas : Math.max(1, Math.ceil(dias / vagas)) * DIA;
  const inicio = dias < 2 ? ini : Math.ceil(ini / DIA) * DIA;
  const s = [];
  for (let t = inicio; t <= fim; t += passo) s.push({ t, r: rotulo(t) });
  return s;
}

export function Linhas({ titulo, descricao, x, series: fixas, formato, altura = 280, log, referencia, hora, comparar }: Props) {
  const [caixa, largura] = useLargura<HTMLDivElement>(760);
  const [i, setI] = useState<number | null>(null);
  const [tabela, setTabela] = useState(false);
  const [comparando, setComparando] = useState(false);
  const series = comparar && comparando ? [...fixas, comparar.serie] : fixas;
  const f = FORMATOS[formato];
  const t = useMemo(() => x.map((d) => Date.parse(d.length === 10 ? `${d}T00:00:00Z` : d)), [x]);
  const nomear = series.length > 1 && series.length <= 6;

  const todos = series.flatMap((s) => s.valores).filter((v): v is number => v !== null).concat(referencia ? [referencia.valor] : []);
  let min = Math.min(...todos), max = Math.max(...todos);
  if (!log) {
    const folga = (max - min) * 0.08 || Math.abs(max) * 0.01 || 0.01;
    min -= folga; max += folga;
  }
  const ticks = log ? [0.25, 0.5, 1, 2, 3, 4, 6, 8].filter((v) => v >= min && v <= max) : marcas(min, max);
  const eixo = rotuloDeEixo(formato, ticks);
  const MARGEM = { ...RESPIRO, esquerda: 14 + 7 * Math.max(...ticks.map((v) => eixo(v).length)) };
  const direita = largura < 560 ? 12 : nomear ? 28 + 7.4 * Math.max(...series.map((s) => s.nome.length)) : 24;
  const L = largura - MARGEM.esquerda - direita, A = altura - MARGEM.cima - MARGEM.baixo;
  const g = (v: number) => (log ? Math.log(v) : v);
  const px = (k: number) => MARGEM.esquerda + (t.length > 1 ? ((t[k] - t[0]) / (t[t.length - 1] - t[0])) * L : L / 2);
  const pt = (v: number) => MARGEM.esquerda + ((v - t[0]) / (t[t.length - 1] - t[0] || 1)) * L;
  const py = (v: number) => MARGEM.cima + A - ((g(v) - g(min)) / (g(max) - g(min) || 1)) * A;

  const caminho = (v: (number | null)[]) => {
    let d = "", solto = true;
    v.forEach((y, k) => { if (y === null) { solto = true; return; } d += `${solto ? "M" : "L"}${px(k).toFixed(1)},${py(y).toFixed(1)}`; solto = false; });
    return d;
  };
  const ultimo = (v: (number | null)[]) => v.findLastIndex((y) => y !== null);

  // Nomes na ponta das linhas, afastados o bastante para não encostar um no outro.
  const pontas = series.filter((s) => ultimo(s.valores) >= 0)
    .map((s) => ({ s, k: ultimo(s.valores), y: py(s.valores[ultimo(s.valores)]!) }))
    .sort((a, b) => a.y - b.y).map((p) => ({ ...p, r: p.y }));
  for (let k = 1; k < pontas.length; k++) pontas[k].r = Math.max(pontas[k].r, pontas[k - 1].r + 16);
  const sobra = pontas.length ? pontas[pontas.length - 1].r - (MARGEM.cima + A) : 0;
  if (sobra > 0) for (let k = pontas.length - 1, teto = MARGEM.cima + A; k >= 0; k--, teto -= 16) pontas[k].r = Math.min(pontas[k].r, teto);

  const mover = (e: PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect(), alvo = ((e.clientX - r.left) / r.width) * largura;
    let melhor = 0;
    for (let k = 1; k < t.length; k++) if (Math.abs(px(k) - alvo) < Math.abs(px(melhor) - alvo)) melhor = k;
    setI(melhor);
  };
  const tecla = (e: KeyboardEvent) => {
    const passo = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!passo) return;
    e.preventDefault();
    setI((v) => Math.min(t.length - 1, Math.max(0, (v ?? (passo > 0 ? -1 : t.length)) + passo)));
  };
  const quando = (k: number) => new Date(t[k]).toLocaleString("pt-BR", hora
    ? { timeZone: "America/Sao_Paulo", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }
    : { timeZone: "UTC", day: "2-digit", month: "short", year: "numeric" });

  return (
    <figure className="cartao">
      <figcaption><h3>{titulo}</h3>{descricao && <p>{descricao}</p>}{comparar && comparando && <p>{comparar.explicacao}</p>}</figcaption>
      {comparar && (
        <div className="filtros" style={{ marginBottom: 12 }}>
          <button type="button" aria-pressed={comparando} onClick={() => setComparando((v) => !v)}>{comparar.botao}</button></div>)}
      {series.length > 1 && (
        <ul className="legenda">{series.map((s) => (
          <li key={s.id}><i className="traco" style={{ background: s.cor }} />{s.nome}</li>))}</ul>)}
      <div ref={caixa} className="grafico">
        <svg width={largura} height={altura} viewBox={`0 0 ${largura} ${altura}`} role="img" aria-label={titulo} tabIndex={0}
          onPointerMove={mover} onPointerDown={mover} onPointerLeave={() => setI(null)} onKeyDown={tecla} onBlur={() => setI(null)}>
          {ticks.map((v) => (
            <g key={v}>
              <line x1={MARGEM.esquerda} x2={MARGEM.esquerda + L} y1={py(v)} y2={py(v)} className="grade" />
              <text x={MARGEM.esquerda - 8} y={py(v) + 4} textAnchor="end" className="eixo">{eixo(v)}</text>
            </g>))}
          {marcasDeTempo(t[0], t[t.length - 1], L, hora).map((m) => (
            <text key={m.t} x={t.length > 1 ? pt(m.t) : px(0)} y={altura - 6} textAnchor="middle" className="eixo">{m.r}</text>))}
          {referencia && (
            <g>
              <line x1={MARGEM.esquerda} x2={MARGEM.esquerda + L} y1={py(referencia.valor)} y2={py(referencia.valor)} className="referencia" />
              <text x={MARGEM.esquerda + 4} y={py(referencia.valor) - 6} className="eixo">{referencia.nome}</text>
            </g>)}
          {i !== null && <line x1={px(i)} x2={px(i)} y1={MARGEM.cima} y2={MARGEM.cima + A} className="mira" />}
          {series.map((s) => (
            <path key={s.id} d={caminho(s.valores)} fill="none" stroke={s.cor} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />))}
          {pontas.map(({ s, k, y, r }) => (
            <g key={s.id}>
              <circle cx={px(k)} cy={y} r={4} fill={s.cor} className="anel" />
              {nomear && largura >= 560 && (
                <>
                  {Math.abs(r - y) > 3 && <line x1={px(k) + 6} y1={y} x2={px(k) + 16} y2={r} className="grade" />}
                  <text x={px(k) + (Math.abs(r - y) > 3 ? 19 : 10)} y={r + 4} className="ponta">{s.nome}</text>
                </>)}
            </g>))}
          {i !== null && series.map((s) => s.valores[i] !== null && (
            <circle key={s.id} cx={px(i)} cy={py(s.valores[i]!)} r={4} fill={s.cor} className="anel" />))}
        </svg>
        {i !== null && (
          <div className="dica" style={px(i) > largura / 2 ? { right: largura - px(i) + 12 } : { left: px(i) + 12 }}>
            <b className="titulo-dica">{quando(i)}</b>
            {series.map((s) => (
              <div key={s.id}><i className="traco" style={{ background: s.cor }} /><strong>{s.valores[i] === null ? "–" : f(s.valores[i]!)}</strong> {s.nome}</div>))}
            {referencia && <div><i className="traco" /><strong>{f(referencia.valor)}</strong> {referencia.nome}</div>}
          </div>)}
      </div>
      <details onToggle={(e) => setTabela(e.currentTarget.open)}>
        <summary>Ver em tabela</summary>
        {tabela && (
          <div className="rolagem baixa"><table>
            <thead><tr><th>{hora ? "Horário" : "Dia"}</th>{series.map((s) => <th key={s.id}>{s.nome}</th>)}</tr></thead>
            <tbody>{x.map((_, k) => x.length - 1 - k).map((k) => (
              <tr key={k}><td>{quando(k)}</td>{series.map((s) => <td key={s.id}>{s.valores[k] === null ? "–" : f(s.valores[k]!)}</td>)}</tr>))}</tbody>
          </table></div>)}
      </details>
    </figure>
  );
}

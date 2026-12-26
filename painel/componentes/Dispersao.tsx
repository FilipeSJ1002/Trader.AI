"use client";
import { type PointerEvent, useState } from "react";
import { numero } from "@/lib/formato";
import { marcas, useLargura } from "./Linhas";

type Ponto = { tipo: string; regra: string; antes: number; depois: number };
const M = { cima: 10, baixo: 42, esquerda: 44, direita: 14 }, ALTURA = 400, PISO = -3;

export function Dispersao({ titulo, descricao, pontos, cores }: { titulo: string; descricao: string; pontos: Ponto[]; cores: Record<string, string> }) {
  const [caixa, largura] = useLargura<HTMLDivElement>(760);
  const [ativo, setAtivo] = useState<number | null>(null);
  const dentro = pontos.filter((p) => p.antes >= PISO && p.depois >= PISO);
  const fora = pontos.length - dentro.length;
  const maxX = Math.max(...dentro.map((p) => p.antes)) + 0.2, maxY = Math.max(...dentro.map((p) => p.depois)) + 0.2;
  const L = largura - M.esquerda - M.direita, A = ALTURA - M.cima - M.baixo;
  const px = (v: number) => M.esquerda + ((v - PISO) / (maxX - PISO)) * L, py = (v: number) => M.cima + A - ((v - PISO) / (maxY - PISO)) * A;
  const mover = (e: PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect(), mx = ((e.clientX - r.left) / r.width) * largura, my = e.clientY - r.top;
    const d = dentro.map((p) => Math.hypot(px(p.antes) - mx, py(p.depois) - my)), k = d.indexOf(Math.min(...d));
    setAtivo(d[k] < 40 ? k : null);
  };
  const p = ativo === null ? null : dentro[ativo];
  return (
    <figure className="cartao">
      <figcaption><h3>{titulo}</h3><p>{descricao}</p></figcaption>
      <ul className="legenda">{Object.entries(cores).map(([n, c]) => <li key={n}><i className="bola" style={{ background: c }} />{n} ({pontos.filter((q) => q.tipo === n).length})</li>)}</ul>
      <div ref={caixa} className="grafico">
        <svg width={largura} height={ALTURA} viewBox={`0 0 ${largura} ${ALTURA}`} role="img" aria-label={titulo} onPointerMove={mover} onPointerLeave={() => setAtivo(null)}>
          <rect x={px(0)} y={M.cima} width={px(maxX) - px(0)} height={py(0) - M.cima} className="zona" />
          <text x={px(maxX) - 6} y={M.cima + 16} textAnchor="end" className="eixo">boa nos dois períodos</text>
          {marcas(PISO, maxX, 6).map((v) => <text key={v} x={px(v)} y={ALTURA - 24} textAnchor="middle" className="eixo">{numero(v, 1)}</text>)}
          {marcas(PISO, maxY, 6).map((v) => (
            <g key={v}><line x1={M.esquerda} x2={M.esquerda + L} y1={py(v)} y2={py(v)} className="grade" />
              <text x={M.esquerda - 8} y={py(v) + 4} textAnchor="end" className="eixo">{numero(v, 1)}</text></g>))}
          <line x1={px(0)} x2={px(0)} y1={M.cima} y2={M.cima + A} className="mira" />
          <line x1={M.esquerda} x2={M.esquerda + L} y1={py(0)} y2={py(0)} className="mira" />
          <text x={M.esquerda + L / 2} y={ALTURA - 5} textAnchor="middle" className="eixo">Sharpe até 2024 → · ↑ Sharpe em 2025–26</text>
          {dentro.map((q, k) => <circle key={k} cx={px(q.antes)} cy={py(q.depois)} r={ativo === k ? 6 : 4} fill={cores[q.tipo]} className="anel fino" />)}
        </svg>
        {p && (
          <div className="dica" style={{ top: Math.min(py(p.depois), ALTURA - 110), ...(px(p.antes) > largura / 2 ? { right: largura - px(p.antes) + 14 } : { left: px(p.antes) + 14 }) }}>
            <b className="titulo-dica">{p.regra}</b><div><strong>{numero(p.antes)}</strong> até 2024</div><div><strong>{numero(p.depois)}</strong> em 2025–26</div>
          </div>)}
      </div>
      {fora > 0 && <p className="nota">{fora} regras com Sharpe abaixo de {numero(PISO, 0)} ficaram fora do desenho; todas estão na tabela.</p>}
      <details><summary>Ver em tabela</summary><div className="rolagem baixa"><table>
        <thead><tr><th>Regra</th><th>Tipo</th><th>Até 2024</th><th>2025–26</th></tr></thead>
        <tbody>{pontos.map((q, k) => <tr key={k}><td>{q.regra}</td><td>{q.tipo}</td><td>{numero(q.antes)}</td><td>{numero(q.depois)}</td></tr>)}</tbody>
      </table></div></details>
    </figure>
  );
}

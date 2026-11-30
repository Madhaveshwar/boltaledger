import { useState } from "react";
import { inr, inrCompact } from "../lib/format";

interface Series { key: string; label: string; color: string }
const niceMax = (v: number) => { if (v <= 0) return 100000; const p = 10 ** Math.floor(Math.log10(v)); const n = v / p; return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p; };

/** Grouped bar chart drawn from real rows. Values are in paise. */
export function BarChart({ data, series, xKey, xLabel, height = 220 }: { data: any[]; series: Series[]; xKey: string; xLabel: (v: any) => string; height?: number }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 640, H = height, pl = 46, pr = 8, pt = 10, pb = 26;
  const max = niceMax(Math.max(0, ...data.flatMap((d) => series.map((s) => d[s.key] || 0))));
  const iw = W - pl - pr, ih = H - pt - pb, band = iw / Math.max(1, data.length);
  const bw = Math.min(22, (band * 0.72) / series.length);
  const y = (v: number) => pt + ih - (v / max) * ih;
  const every = Math.ceil(data.length / 8);
  const empty = data.every((d) => series.every((s) => !d[s.key]));
  return (
    <div className="chart" onMouseLeave={() => setHover(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Bar chart of ${series.map((s) => s.label).join(" and ")}`}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}><line x1={pl} x2={W - pr} y1={y(max * t)} y2={y(max * t)} className="grid" /><text x={pl - 6} y={y(max * t) + 4} textAnchor="end" className="axis">{inrCompact(max * t)}</text></g>
        ))}
        {data.map((d, i) => {
          const cx0 = pl + band * i + band / 2;
          return (
            <g key={i} onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)} tabIndex={0} aria-label={`${xLabel(d[xKey])}: ${series.map((s) => `${s.label} ${inr(d[s.key] || 0)}`).join(", ")}`}>
              <rect x={pl + band * i} y={pt} width={band} height={ih} fill="transparent" />
              {hover === i && <rect x={pl + band * i} y={pt} width={band} height={ih} className="hover-band" />}
              {series.map((s, j) => {
                const h = ((d[s.key] || 0) / max) * ih;
                return <rect key={s.key} x={cx0 - (bw * series.length) / 2 + j * bw + 1} y={pt + ih - h} width={Math.max(2, bw - 2)} height={h} rx={3} fill={s.color} className="bar" />;
              })}
              {i % every === 0 && <text x={cx0} y={H - 8} textAnchor="middle" className="axis">{xLabel(d[xKey])}</text>}
            </g>
          );
        })}
      </svg>
      {hover !== null && data[hover] && (
        <div className="tip" style={{ left: `${((pl + band * hover + band / 2) / W) * 100}%` }}>
          <b>{xLabel(data[hover][xKey])}</b>
          {series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.label} {inr(data[hover][s.key] || 0)}</span>)}
        </div>
      )}
      {empty && <div className="chart-empty">No activity in this period yet</div>}
      <div className="legend">{series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>)}</div>
    </div>
  );
}

/** Smooth-ish line/area chart for trends. */
export function AreaChart({ data, series, xKey, xLabel, height = 220 }: { data: any[]; series: Series[]; xKey: string; xLabel: (v: any) => string; height?: number }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 640, H = height, pl = 46, pr = 10, pt = 10, pb = 26;
  const max = niceMax(Math.max(0, ...data.flatMap((d) => series.map((s) => d[s.key] || 0))));
  const iw = W - pl - pr, ih = H - pt - pb;
  const x = (i: number) => pl + (data.length <= 1 ? iw / 2 : (i / (data.length - 1)) * iw);
  const y = (v: number) => pt + ih - (v / max) * ih;
  const path = (k: string) => data.map((d, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(d[k] || 0).toFixed(1)}`).join(" ");
  const every = Math.ceil(data.length / 7);
  const empty = data.every((d) => series.every((s) => !d[s.key]));
  return (
    <div className="chart" onMouseLeave={() => setHover(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Trend of ${series.map((s) => s.label).join(" and ")}`}
        onMouseMove={(e) => { const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect(); const px = ((e.clientX - r.left) / r.width) * W; setHover(Math.max(0, Math.min(data.length - 1, Math.round(((px - pl) / iw) * (data.length - 1))))); }}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (<g key={t}><line x1={pl} x2={W - pr} y1={y(max * t)} y2={y(max * t)} className="grid" /><text x={pl - 6} y={y(max * t) + 4} textAnchor="end" className="axis">{inrCompact(max * t)}</text></g>))}
        {series.map((s, si) => (
          <g key={s.key}>
            {si === 0 && <path d={`${path(s.key)} L${x(data.length - 1)},${y(0)} L${x(0)},${y(0)}Z`} fill={s.color} opacity={0.12} />}
            <path d={path(s.key)} fill="none" stroke={s.color} strokeWidth={2.4} strokeLinejoin="round" strokeLinecap="round" />
          </g>
        ))}
        {data.map((d, i) => i % every === 0 && <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="axis">{xLabel(d[xKey])}</text>)}
        {hover !== null && <g><line x1={x(hover)} x2={x(hover)} y1={pt} y2={pt + ih} className="grid strong" />{series.map((s) => <circle key={s.key} cx={x(hover)} cy={y(data[hover][s.key] || 0)} r={4} fill="#fff" stroke={s.color} strokeWidth={2.4} />)}</g>}
      </svg>
      {hover !== null && data[hover] && (
        <div className="tip" style={{ left: `${(x(hover) / W) * 100}%` }}>
          <b>{xLabel(data[hover][xKey])}</b>
          {series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.label} {inr(data[hover][s.key] || 0)}</span>)}
        </div>
      )}
      {empty && <div className="chart-empty">No activity in this period yet</div>}
      <div className="legend">{series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>)}</div>
    </div>
  );
}

/** Horizontal bars (e.g. top customers by outstanding balance). */
export function HBars({ rows, color = "#E0A02C" }: { rows: { label: string; value: number; sub?: string }[]; color?: string }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul className="hbars">
      {rows.map((r) => (
        <li key={r.label}>
          <div className="hb-top"><span>{r.label}</span><b>{inr(r.value)}</b></div>
          <div className="hb-track"><span style={{ width: `${(r.value / max) * 100}%`, background: color }} /></div>
        </li>
      ))}
    </ul>
  );
}

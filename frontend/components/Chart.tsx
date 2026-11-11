"use client";

// Chart.tsx
// Job of this file: one chart component, drawn with plain SVG (no chart
// library), that can show grouped BARS (udhaar given next to payments
// received) or a LINE (total outstanding). It follows these rules:
//   - thin bars (24px at most) with rounded tops and a flat base
//   - hairline grid, a legend whenever there are two or more series
//   - hover or arrow keys show the exact numbers for a day
//   - "Show as table" gives the same numbers without any colour
//   - only the biggest value gets a label, the axis and tooltip carry the rest
// Values are rupees by default. With valueKind="count" they are plain numbers (for
// example orders per day), and `extra` adds a second number in rupees to the
// tooltip and the table (for example the value of those orders).

import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { formatCompact, formatNumber, formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { ChartIcon, TableIcon } from "./Icons";

export interface ChartSeries {
  key: string;
  name: string;
  color: string;
  /** An outline colour for bars. The yellow orders bars use a darker yellow, so they stay readable on white. */
  outline?: string;
}

export interface ChartPoint {
  key: string;
  /** Short text under the bar, e.g. "11 Nov". */
  label: string;
  /** Longer text for the tooltip, e.g. "Wed, 11 Nov". */
  longLabel: string;
  values: Record<string, number>;
}

const MARGIN = { top: 20, right: 12, bottom: 28, left: 46 };
const MAX_BAR_WIDTH = 24;
const BAR_GAP = 2;
const MIN_LABEL_SPACE = 58; // pixels one x label needs

/** Measures how wide an element is, and keeps the number up to date when it resizes. */
function useElementWidth(): [React.RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}

/** Rounds a top value up to a clean number and gives 4 evenly spaced steps. */
function niceScale(max: number): { top: number; ticks: number[] } {
  if (max <= 0) return { top: 100, ticks: [0, 25, 50, 75, 100] };
  const rawStep = max / 4;
  const magnitude = 10 ** Math.floor(Math.log10(rawStep));
  const residual = rawStep / magnitude;
  const step = (residual <= 1 ? 1 : residual <= 2 ? 2 : residual <= 5 ? 5 : 10) * magnitude;
  return { top: step * 4, ticks: [0, 1, 2, 3, 4].map((n) => n * step) };
}

/** Axis numbers: written in full below 10,000 and short (10K, 1.2L) above. */
function axisLabel(value: number): string {
  return value >= 10000 ? formatCompact(value) : formatNumber(value);
}

/** The path of a bar with a rounded top and a flat bottom. */
function barPath(x: number, y: number, width: number, height: number): string {
  const r = Math.min(4, width / 2, height);
  return `M${x},${y + height} L${x},${y + r} Q${x},${y} ${x + r},${y} L${x + width - r},${y} Q${x + width},${y} ${x + width},${y + r} L${x + width},${y + height} Z`;
}

export default function Chart({
  kind,
  title,
  series,
  points,
  height = 240,
  showNet = false,
  valueKind = "money",
  extra,
}: {
  kind: "bars" | "line";
  title: string;
  series: ChartSeries[];
  points: ChartPoint[];
  height?: number;
  /** Adds "Net change" (first series minus second) to the tooltip and the table. */
  showNet?: boolean;
  /** "money" shows rupees (default). "count" shows plain whole numbers, like orders per day. */
  valueKind?: "money" | "count";
  /** A second number in rupees for every day, shown in the tooltip and the table. */
  extra?: { name: string; value: (point: ChartPoint) => number };
}) {
  const { t } = useI18n();
  const [wrapRef, width] = useElementWidth();
  const [active, setActive] = useState<number | null>(null);
  const [asTable, setAsTable] = useState(false);

  const innerW = Math.max(width - MARGIN.left - MARGIN.right, 0);
  const innerH = height - MARGIN.top - MARGIN.bottom;
  const count = points.length;
  const band = count > 0 ? innerW / count : 0;
  const allValues = points.flatMap((point) => series.map((s) => point.values[s.key] ?? 0));
  const maxValue = Math.max(0, ...allValues);
  // Counts must stay whole numbers on the axis, so the axis is never shorter than 4
  const scale = niceScale(valueKind === "count" ? Math.max(maxValue, 4) : maxValue);
  const showValue = (value: number) => (valueKind === "count" ? formatNumber(value) : formatRupees(value));

  const xCenter = (index: number) => MARGIN.left + band * (index + 0.5);
  const yOf = (value: number) => MARGIN.top + innerH - (value / scale.top) * innerH;
  const net = (point: ChartPoint) =>
    (point.values[series[0].key] ?? 0) - (series[1] ? (point.values[series[1].key] ?? 0) : 0);

  // The biggest value gets the only direct label
  let peak = { index: -1, key: "", value: 0 };
  points.forEach((point, index) =>
    series.forEach((s) => {
      const value = point.values[s.key] ?? 0;
      if (value > peak.value) peak = { index, key: s.key, value };
    }),
  );

  /** Finds which day the pointer is over. */
  function onPointerMove(event: PointerEvent<HTMLDivElement>) {
    if (!band) return;
    const box = event.currentTarget.getBoundingClientRect();
    const index = Math.floor((event.clientX - box.left - MARGIN.left) / band);
    setActive(index >= 0 && index < count ? index : null);
  }

  /** Arrow keys move through the days, Escape leaves. */
  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (count === 0) return;
    const last = count - 1;
    const keys: Record<string, number> = {
      ArrowLeft: Math.max((active ?? last) - 1, 0),
      ArrowRight: Math.min((active ?? last) + 1, last),
      Home: 0,
      End: last,
    };
    if (event.key in keys) {
      event.preventDefault();
      setActive(keys[event.key]);
    } else if (event.key === "Escape") {
      setActive(null);
    }
  }

  const stride = Math.max(1, Math.ceil(MIN_LABEL_SPACE / (band || MIN_LABEL_SPACE)));
  const activePoint = active !== null ? points[active] : null;
  const allZero = maxValue === 0;

  // Bars: size of one bar and of a group of bars
  const barWidth = Math.min(MAX_BAR_WIDTH, (band * 0.7 - BAR_GAP * (series.length - 1)) / series.length);
  const groupWidth = barWidth * series.length + BAR_GAP * (series.length - 1);

  // Line: the path through all points
  const linePoints = points.map((point, index) => `${xCenter(index)},${yOf(point.values[series[0].key] ?? 0)}`);
  const baseline = yOf(0);

  return (
    <div>
      <div className="mb-2 flex items-start justify-between gap-3">
        <h3 className="min-w-0 flex-1 font-semibold">{title}</h3>
        <button
          type="button"
          onClick={() => setAsTable((value) => !value)}
          aria-pressed={asTable}
          className="inline-flex min-h-10 shrink-0 items-center gap-2 rounded-md border border-line-strong px-3 text-sm font-medium hover:bg-subtle"
        >
          {asTable ? <ChartIcon width={16} height={16} /> : <TableIcon width={16} height={16} />}
          {asTable ? t("chart.showChart") : t("chart.showTable")}
        </button>
      </div>

      {/* A legend is shown whenever there are two or more series */}
      {series.length > 1 && !asTable && (
        <ul aria-label={t("chart.legend")} className="mb-2 flex flex-wrap gap-x-5 gap-y-1">
          {series.map((s) => (
            <li key={s.key} className="flex items-center gap-2 text-sm text-muted">
              <span className="size-3 rounded-sm" style={{ background: s.color, border: s.outline ? `1.5px solid ${s.outline}` : undefined }} aria-hidden="true" />
              {s.name}
            </li>
          ))}
        </ul>
      )}

      {asTable ? (
        <div className="max-h-80 overflow-auto rounded-md border border-line">
          <table className="w-full min-w-[320px] border-collapse">
            <thead className="sticky top-0">
              <tr>
                <th className="th">{t("chart.date")}</th>
                {series.map((s) => (
                  <th key={s.key} className="th text-right">
                    {s.name}
                  </th>
                ))}
                {showNet && <th className="th text-right">{t("chart.net")}</th>}
                {extra && <th className="th text-right">{extra.name}</th>}
              </tr>
            </thead>
            <tbody>
              {points.map((point) => (
                <tr key={point.key}>
                  <td className="td">{point.longLabel}</td>
                  {series.map((s) => (
                    <td key={s.key} className="td text-right tabular-nums">
                      {showValue(point.values[s.key] ?? 0)}
                    </td>
                  ))}
                  {showNet && <td className="td text-right tabular-nums">{formatRupees(net(point))}</td>}
                  {extra && <td className="td text-right tabular-nums">{formatRupees(extra.value(point))}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div
          ref={wrapRef}
          className="relative touch-pan-y select-none outline-offset-4"
          style={{ height }}
          tabIndex={0}
          role="group"
          aria-label={`${title}. ${t("chart.summary", { count })}`}
          onPointerMove={onPointerMove}
          onPointerDown={onPointerMove}
          onPointerLeave={() => setActive(null)}
          onKeyDown={onKeyDown}
          onFocus={() => setActive((value) => value ?? count - 1)}
          onBlur={() => setActive(null)}
        >
          {width > 0 && (
            <svg width={width} height={height} aria-hidden="true">
              {/* Grid lines and y axis numbers */}
              {scale.ticks.map((tick) => (
                <g key={tick}>
                  <line x1={MARGIN.left} x2={width - MARGIN.right} y1={yOf(tick)} y2={yOf(tick)} stroke="var(--color-chart-grid)" strokeWidth={1} />
                  <text x={MARGIN.left - 8} y={yOf(tick) + 4} textAnchor="end" fontSize={12} fill="var(--color-muted)">
                    {axisLabel(tick)}
                  </text>
                </g>
              ))}
              <line x1={MARGIN.left} x2={width - MARGIN.right} y1={baseline} y2={baseline} stroke="var(--color-line-strong)" strokeWidth={1} />

              {/* The day under the pointer */}
              {active !== null && kind === "bars" && (
                <rect x={MARGIN.left + band * active} y={MARGIN.top} width={band} height={innerH} fill="var(--color-canvas)" />
              )}
              {active !== null && kind === "line" && (
                <line x1={xCenter(active)} x2={xCenter(active)} y1={MARGIN.top} y2={baseline} stroke="var(--color-line-strong)" strokeWidth={1} />
              )}

              {/* Bars */}
              {kind === "bars" &&
                points.map((point, index) =>
                  series.map((s, seriesIndex) => {
                    const value = point.values[s.key] ?? 0;
                    if (value <= 0) return null;
                    const barHeight = Math.max((value / scale.top) * innerH, 2);
                    const x = xCenter(index) - groupWidth / 2 + seriesIndex * (barWidth + BAR_GAP);
                    return (
                      <path
                        key={`${point.key}-${s.key}`}
                        d={barPath(x, baseline - barHeight, barWidth, barHeight)}
                        fill={s.color}
                        stroke={s.outline}
                        strokeWidth={s.outline ? 1.5 : 0}
                        opacity={active === null || active === index ? 1 : 0.55}
                      />
                    );
                  }),
                )}

              {/* Line, area wash and end dot */}
              {kind === "line" && count > 1 && (
                <>
                  <path d={`M${xCenter(0)},${baseline} L${linePoints.join(" L")} L${xCenter(count - 1)},${baseline} Z`} fill={series[0].color} opacity={0.1} />
                  <polyline points={linePoints.join(" ")} fill="none" stroke={series[0].color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
                </>
              )}
              {kind === "line" && count > 0 &&
                [count - 1, ...(active !== null && active !== count - 1 ? [active] : [])].map((index) => (
                  <circle
                    key={index}
                    cx={xCenter(index)}
                    cy={yOf(points[index].values[series[0].key] ?? 0)}
                    r={4}
                    fill={series[0].color}
                    stroke="var(--color-surface)"
                    strokeWidth={2}
                  />
                ))}

              {/* The one direct label: the biggest value (bars) or the latest value (line) */}
              {kind === "bars" && peak.index >= 0 && (
                <text x={xCenter(peak.index)} y={yOf(peak.value) - 6} textAnchor="middle" fontSize={12} fontWeight={600} fill="var(--color-ink)">
                  {axisLabel(peak.value)}
                </text>
              )}
              {kind === "line" && count > 0 && !allZero && (
                <text x={xCenter(count - 1)} y={yOf(points[count - 1].values[series[0].key] ?? 0) - 10} textAnchor="end" fontSize={12} fontWeight={600} fill="var(--color-ink)">
                  {showValue(points[count - 1].values[series[0].key] ?? 0)}
                </text>
              )}

              {/* x axis labels */}
              {points.map((point, index) =>
                (count - 1 - index) % stride === 0 ? (
                  <text key={point.key} x={xCenter(index)} y={height - 8} textAnchor="middle" fontSize={12} fill="var(--color-muted)">
                    {point.label}
                  </text>
                ) : null,
              )}
            </svg>
          )}

          {allZero && width > 0 && (
            <p className="pointer-events-none absolute inset-x-0 top-1/3 text-center text-muted">{t("chart.noData")}</p>
          )}

          {/* Tooltip: the value comes first, the name second */}
          {activePoint && (
            <div
              className="pointer-events-none absolute z-10 min-w-44 rounded-md border border-line-strong bg-surface px-3 py-2 text-sm"
              style={{
                top: MARGIN.top,
                ...(xCenter(active ?? 0) > width / 2
                  ? { right: width - xCenter(active ?? 0) + 12 }
                  : { left: xCenter(active ?? 0) + 12 }),
              }}
            >
              <p className="mb-1 text-muted">{activePoint.longLabel}</p>
              {series.map((s) => (
                <p key={s.key} className="flex items-center gap-2">
                  <span className="h-[3px] w-3 rounded" style={{ background: s.color }} aria-hidden="true" />
                  <strong className="tabular-nums">{showValue(activePoint.values[s.key] ?? 0)}</strong>
                  <span className="text-muted">{s.name}</span>
                </p>
              ))}
              {extra && (
                <p className="mt-1 border-t border-line pt-1">
                  <strong className="tabular-nums">{formatRupees(extra.value(activePoint))}</strong> <span className="text-muted">{extra.name}</span>
                </p>
              )}
              {showNet && (
                <p className="mt-1 border-t border-line pt-1">
                  <strong className="tabular-nums">{formatRupees(net(activePoint))}</strong> <span className="text-muted">{t("chart.net")}</span>
                </p>
              )}
            </div>
          )}

          {/* Read out by screen readers when arrow keys change the day */}
          <p className="sr-only" aria-live="polite">
            {activePoint
              ? `${activePoint.longLabel}. ${series.map((s) => `${s.name} ${showValue(activePoint.values[s.key] ?? 0)}`).join(". ")}${extra ? `. ${extra.name} ${formatRupees(extra.value(activePoint))}` : ""}`
              : ""}
          </p>
        </div>
      )}
    </div>
  );
}

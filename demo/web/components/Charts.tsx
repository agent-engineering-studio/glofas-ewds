"use client";

// The two charts, written by hand: an SVG that stretches to the width of the card for the
// marks, and plain text around it for the labels, so they stay readable on a phone and in
// both themes. The only arithmetic here is where a value falls on the drawing.

import { number, shortDay } from "@/lib/format";
import { useText } from "@/lib/i18n";
import type { ForecastDay, HistoryDay, Thresholds } from "@/lib/types";

type Mark = { value: number; label: string; kind: "reference" | "threshold" };

const known = (value: number | null | undefined): value is number =>
  typeof value === "number" && Number.isFinite(value);

/** The largest value drawn: the top of the scale. */
const topOf = (values: (number | null)[]) => values.filter(known).reduce((a, b) => (b > a ? b : a), 0);

const x = (index: number, count: number) => (count > 1 ? (index / (count - 1)) * 100 : 50);
const y = (value: number, top: number) => (top > 0 ? 100 - (value / top) * 100 : 100);
const at = (value: number) => value.toFixed(2);

/** A line through the days that have a value; a day without one breaks it. */
function line(values: (number | null)[], top: number): string {
  let path = "";
  let pen = false;
  values.forEach((value, index) => {
    if (!known(value)) {
      pen = false;
      return;
    }
    path += `${pen ? "L" : "M"}${at(x(index, values.length))} ${at(y(value, top))}`;
    pen = true;
  });
  return path;
}

/** The band between two series, one piece for each stretch of days where both are known. */
function band(low: (number | null)[], high: (number | null)[], top: number): string {
  let path = "";
  let piece: number[] = [];
  const close = () => {
    if (piece.length > 1) {
      const there = piece.map((i) => `${at(x(i, low.length))} ${at(y(high[i] as number, top))}`);
      const back = [...piece].reverse().map((i) => `${at(x(i, low.length))} ${at(y(low[i] as number, top))}`);
      path += `M${there.join("L")}L${back.join("L")}Z`;
    }
    piece = [];
  };
  low.forEach((value, index) => (known(value) && known(high[index]) ? piece.push(index) : close()));
  close();
  return path;
}

type FrameProps = {
  caption: string;
  aria: string;
  top: number;
  marks: Mark[];
  first: string;
  last: string;
  legend: { kind: string; label: string }[];
  dot?: { left: number; top: number; label: string } | null;
  children: React.ReactNode;
};

/** The frame of a chart: the scale, the lines of reference that fit it, and the ones that do not. */
function Frame({ caption, aria, top, marks, first, last, legend, dot, children }: FrameProps) {
  const t = useText();
  const inside = marks.filter((mark) => mark.value <= top);
  const outside = marks.filter((mark) => mark.value > top);
  return (
    <figure className="chart">
      <figcaption>{caption}</figcaption>
      <div className="chart-grid">
        <div className="chart-scale" aria-hidden>
          <span>{number(top, t.locale)}</span>
          <span className="chart-unit">{t.unit}</span>
          <span>0</span>
        </div>
        <div className="chart-plot">
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label={aria}>
            <title>{aria}</title>
            <line className="chart-edge" x1="0" x2="100" y1="0" y2="0" />
            <line className="chart-edge" x1="0" x2="100" y1="100" y2="100" />
            {children}
            {inside.map((mark) => (
              <line
                key={mark.label}
                className={`chart-mark ${mark.kind}`}
                x1="0"
                x2="100"
                y1={at(y(mark.value, top))}
                y2={at(y(mark.value, top))}
              />
            ))}
          </svg>
          {inside.map((mark) => (
            <span key={mark.label} className="chart-label" style={{ top: `${at(y(mark.value, top))}%` }}>
              {mark.label} · {number(mark.value, t.locale)}
            </span>
          ))}
          {dot && (
            <span
              className="chart-dot"
              style={{ left: `${at(dot.left)}%`, top: `${at(dot.top)}%` }}
              title={dot.label}
              aria-hidden
            />
          )}
        </div>
        <div className="chart-days" aria-hidden>
          <span>{first}</span>
          <span>{last}</span>
        </div>
      </div>
      <ul className="chart-legend">
        {legend
          .filter((item) => !["reference", "threshold"].includes(item.kind) || inside.some((mark) => mark.kind === item.kind))
          .map((item) => (
            <li key={item.kind}>
              <span className={`key ${item.kind}`} aria-hidden />
              {item.label}
            </li>
          ))}
      </ul>
      {outside.length > 0 && (
        <p className="chart-outside">
          {t.aboveScale}:{" "}
          {outside.map((mark) => `${mark.label} (${number(mark.value, t.locale)} ${t.unit})`).join(", ")}.
        </p>
      )}
    </figure>
  );
}

/** The marks of the official flows: 2, 5 and 20 years, the ones the API gave. */
function thresholdMarks(thresholds: Thresholds, label: (years: string) => string): Mark[] {
  return ["2", "5", "20"].flatMap((years) => {
    const value = thresholds?.[years];
    return known(value) ? [{ value, label: label(years), kind: "threshold" as const }] : [];
  });
}

export function HistoryChart({
  days,
  q90,
  twoYear,
}: {
  days: HistoryDay[];
  q90: number | null;
  twoYear: number | null;
}) {
  const t = useText();
  if (!days.length) return <p className="quiet">{t.noChart}</p>;
  const values = days.map((one) => one.m3s);
  const top = topOf(values);
  const first = shortDay(days[0].day, t.locale);
  const last = shortDay(days[days.length - 1].day, t.locale);
  const marks: Mark[] = [];
  if (known(q90)) marks.push({ value: q90, label: t.q90, kind: "reference" });
  if (known(twoYear)) marks.push({ value: twoYear, label: t.twoYear, kind: "threshold" });
  return (
    <Frame
      caption={t.historyChart(first, last)}
      aria={t.historyChartAria(first, last, number(top, t.locale))}
      top={top}
      marks={marks}
      first={first}
      last={last}
      legend={[
        { kind: "daily", label: t.legendDaily },
        ...(known(q90) ? [{ kind: "reference", label: t.q90 }] : []),
        ...(known(twoYear) ? [{ kind: "threshold", label: t.twoYear }] : []),
      ]}
    >
      <path className="chart-line" d={line(values, top)} />
    </Frame>
  );
}

export function ForecastChart({
  days,
  thresholds,
  peakDay,
}: {
  days: ForecastDay[];
  thresholds: Thresholds;
  peakDay: string | null;
}) {
  const t = useText();
  if (!days.length) return <p className="quiet">{t.noChart}</p>;
  const control = days.map((one) => one.control_m3s);
  const low = days.map((one) => one.min_m3s);
  const high = days.map((one) => one.max_m3s);
  const top = topOf([...control, ...high]);
  const first = shortDay(days[0].day, t.locale);
  const last = shortDay(days[days.length - 1].day, t.locale);
  const marks = thresholdMarks(thresholds, (years) => t.years(years));
  const peakAt = days.findIndex((one) => one.day === peakDay);
  const peak = peakAt >= 0 ? control[peakAt] : null;
  return (
    <Frame
      caption={t.forecastChart(first, last)}
      aria={t.forecastChartAria(first, last, number(top, t.locale))}
      top={top}
      marks={marks}
      first={first}
      last={last}
      dot={known(peak) ? { left: x(peakAt, days.length), top: y(peak, top), label: t.legendPeak } : null}
      legend={[
        { kind: "daily", label: t.legendControl },
        { kind: "band", label: t.legendBand },
        ...(known(peak) ? [{ kind: "dot", label: t.legendPeak }] : []),
        ...(marks.length ? [{ kind: "threshold", label: t.returnPeriod }] : []),
      ]}
    >
      <path className="chart-band" d={band(low, high, top)} />
      <path className="chart-line" d={line(control, top)} />
    </Frame>
  );
}

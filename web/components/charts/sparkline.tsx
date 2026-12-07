interface SparklineProps {
  values: readonly number[];
  width?: number;
  height?: number;
  stroke?: string;
  fill?: boolean;
}

/** A shape, not a value: the number beside it carries the precision. */
export function Sparkline({
  values,
  width = 74,
  height = 26,
  stroke = "#a9ef4a",
  fill = true,
}: SparklineProps) {
  if (values.length < 2) {
    return <div style={{ width, height }} aria-hidden />;
  }

  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const step = width / (values.length - 1);
  const y = (value: number) => height - 2 - ((value - min) / span) * (height - 4);

  const line = values
    .map((value, index) => `${index === 0 ? "M" : "L"}${(index * step).toFixed(2)} ${y(value).toFixed(2)}`)
    .join(" ");

  const id = `spark-${Math.round(min * 1000)}-${values.length}-${width}`;

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden className="overflow-visible">
      {fill ? (
        <>
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={stroke} stopOpacity="0.3" />
              <stop offset="100%" stopColor={stroke} stopOpacity="0" />
            </linearGradient>
          </defs>
          <path d={`${line} L${width} ${height} L0 ${height} Z`} fill={`url(#${id})`} />
        </>
      ) : null}
      <path d={line} fill="none" stroke={stroke} strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  );
}

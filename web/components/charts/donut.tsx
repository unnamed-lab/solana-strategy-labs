interface DonutProps {
  /** Fractions summing to 1, in draw order. */
  segments: readonly { value: number; colour: string; label: string }[];
  label: string;
  caption: string;
  size?: number;
}

/** A ring with a gap between segments, drawn as arcs so it stays crisp. */
export function Donut({ segments, label, caption, size = 132 }: DonutProps) {
  const stroke = 14;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const gap = 3.2;

  const positive = segments.filter((segment) => segment.value > 0);
  const arcs = positive.map((segment, index) => {
    const before = positive
      .slice(0, index)
      .reduce((sum, previous) => sum + previous.value, 0);
    return {
      ...segment,
      dash: Math.max(0, segment.value * circumference - gap),
      offset: -before * circumference,
    };
  });

  return (
    <div className="flex items-center justify-center">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label}>
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="#132a1e"
            strokeWidth={stroke}
          />
          <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
            {arcs.map((arc) => (
              <circle
                key={arc.label}
                cx={size / 2}
                cy={size / 2}
                r={radius}
                fill="none"
                stroke={arc.colour}
                strokeWidth={stroke}
                strokeDasharray={`${arc.dash} ${circumference - arc.dash}`}
                strokeDashoffset={arc.offset}
                strokeLinecap="round"
              />
            ))}
          </g>
        </svg>
        <div className="absolute inset-0 grid place-content-center text-center">
          <p className="tnum text-[20px] font-semibold leading-tight text-accent">{label}</p>
          <p className="text-[10px] leading-tight text-faint">{caption}</p>
        </div>
      </div>
    </div>
  );
}

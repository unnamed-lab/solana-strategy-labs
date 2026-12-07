interface HistogramProps {
  buckets: readonly { label: string; value: number }[];
  height?: number;
  formatCount: (value: number) => string;
}

/**
 * Positive buckets are lime, negative are red, and the zero bucket is split.
 * Bars are proportional to the tallest bucket so a quiet distribution still
 * reads as a shape rather than a flat line.
 */
export function Histogram({ buckets, height = 150, formatCount }: HistogramProps) {
  const peak = Math.max(1, ...buckets.map((bucket) => bucket.value));

  return (
    <div>
      <div className="flex items-end gap-1.5" style={{ height }}>
        <div className="flex h-full flex-col justify-between pr-1 text-right text-[10px] text-faint tnum">
          <span>{formatCount(peak)}</span>
          <span>{formatCount(0)}</span>
        </div>
        <div className="flex h-full flex-1 items-end gap-[4%] border-b border-line/70">
          {buckets.map((bucket) => {
            const negative = bucket.label.trim().startsWith("-") || bucket.label.trim().startsWith("\u2212");
            const ratio = bucket.value / peak;
            return (
              <div key={bucket.label} className="group relative flex-1">
                <div
                  className={[
                    "w-full rounded-t-[3px] transition-opacity",
                    negative ? "bg-[#ff6172]/75" : "bg-[#4fdc7f]/80",
                    bucket.value === 0 ? "opacity-25" : "group-hover:opacity-100",
                  ].join(" ")}
                  style={{ height: Math.max(3, ratio * (height - 4)) }}
                  title={`${bucket.label}: ${formatCount(bucket.value)}`}
                />
              </div>
            );
          })}
        </div>
      </div>
      <div className="mt-1.5 flex gap-[4%] pl-7">
        {buckets.map((bucket, index) => (
          <span
            key={bucket.label}
            className="flex-1 text-center text-[9.5px] text-faint tnum"
            style={{ visibility: index % 2 === 0 ? "visible" : "hidden" }}
          >
            {bucket.label}
          </span>
        ))}
      </div>
    </div>
  );
}

export type PipPose = "wave" | "rest" | "react" | "lean";

const BODY = "#a7f04b";
const SPROUT = "#12c98b";
const ARM = "#1ff07c";
const INK = "#06130f";

function Lobes(): React.JSX.Element {
  return (
    <>
      <g className="pip-sprout">
        <rect x="112" y="4" width="27" height="62" rx="13.5" fill={SPROUT} transform="rotate(-27 125.5 64)" />
      </g>
      <rect x="61" y="34" width="78" height="132" rx="39" fill={BODY} />
      <rect x="39" y="122" width="18" height="36" rx="9" fill={ARM} transform="rotate(40 48 140)" />
    </>
  );
}

function OpenEyes({ look = false }: { look?: boolean }): React.JSX.Element {
  const dy = look ? -2.5 : 0;
  return (
    <g className="pip-eyes">
      <rect x="72.8" y={103.8 + dy} width="12.4" height="16.4" rx="6.2" fill={INK} />
      <rect x="114.8" y={103.8 + dy} width="12.4" height="16.4" rx="6.2" fill={INK} />
    </g>
  );
}

function Smile(): React.JSX.Element {
  return <path className="pip-smile" d="M100 124 q7 6 14 0" stroke={INK} strokeWidth="3.4" fill="none" strokeLinecap="round" />;
}

function PipArt({ pose }: { pose: PipPose }): React.JSX.Element {
  switch (pose) {
    case "wave":
      return (
        <>
          <g className="pip-sprout">
            <rect x="112" y="4" width="27" height="62" rx="13.5" fill={SPROUT} transform="rotate(-27 125.5 64)" />
          </g>
          <rect x="61" y="34" width="78" height="132" rx="39" fill={BODY} />
          <g className="pip-arm">
            <rect x="136" y="14" width="19" height="54" rx="9.5" fill={ARM} transform="rotate(-40 145.5 41)" />
          </g>
          <OpenEyes />
          <Smile />
          <path d="M160 14 q12 12 14 28" stroke="#a9ef4a" strokeWidth="4" fill="none" strokeLinecap="round" opacity=".85" />
          <path d="M178 22 q10 15 10 32" stroke="#a9ef4a" strokeWidth="4" fill="none" strokeLinecap="round" opacity=".5" />
        </>
      );
    case "react":
      return (
        <>
          <Lobes />
          <g className="pip-eyes">
            <rect x="73.1" y="107.7" width="13.8" height="8.6" rx="4.3" fill={INK} />
            <rect x="113.1" y="107.7" width="13.8" height="8.6" rx="4.3" fill={INK} />
          </g>
          <ellipse className="pip-mouth" cx="100" cy="131" rx="5.4" ry="6.8" fill={INK} />
        </>
      );
    case "lean":
      return (
        <g transform="rotate(12 100 166)">
          <Lobes />
          <OpenEyes look />
          <Smile />
        </g>
      );
    case "rest":
      return (
        <>
          <Lobes />
          <OpenEyes />
          <Smile />
        </>
      );
  }
}

export function Pip({
  pose = "rest",
  size = 120,
  bob = false,
  className,
}: {
  pose?: PipPose;
  size?: number;
  bob?: boolean;
  className?: string;
}): React.JSX.Element {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 200 200"
      role="img"
      aria-hidden="true"
      focusable="false"
      className={bob ? `pip-bob ${className ?? ""}`.trim() : className}
    >
      <g className={pose === "react" ? "pip-laugh-body" : undefined}>
        <PipArt pose={pose} />
      </g>
    </svg>
  );
}

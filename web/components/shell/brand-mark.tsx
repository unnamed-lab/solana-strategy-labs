/**
 * The brand mark: three rounded bars leaning the same way, lime to deep green.
 * Drawn rather than shipped as a raster so it stays sharp at 32px in the rail
 * and at any size on a retina screen.
 */
export function BrandMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={className}>
      <rect
        x="5.4"
        y="5"
        width="8.2"
        height="22"
        rx="4.1"
        fill="#a7f04b"
        transform="rotate(45 9.5 16)"
      />
      <rect
        x="17.9"
        y="6"
        width="8.2"
        height="22"
        rx="4.1"
        fill="#12c98b"
        transform="rotate(45 22 17)"
      />
      <rect
        x="11.9"
        y="11.5"
        width="8.2"
        height="18"
        rx="4.1"
        fill="#1ff07c"
        transform="rotate(45 16 20.5)"
      />
    </svg>
  );
}

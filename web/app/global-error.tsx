"use client";

import Link from "next/link";

// global-error replaces the root layout, so it owns its html and body and
// cannot use global.css or the Pip component. Styles and artwork are inline.
export default function GlobalError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}): React.JSX.Element {
  return (
    <html lang="en-GB">
      <head>
        <title>Something went wrong | Strategy Labs</title>
        <style>{`@media (prefers-reduced-motion: no-preference) { .pip-bob-global { animation: pip-bob-global 2.2s ease-in-out infinite alternate; } .pip-eyes-global { transform-box: view-box; transform-origin: 100px 112px; animation: pip-blink-global 4.4s ease-in-out infinite; } } @keyframes pip-bob-global { from { transform: translateY(0); } to { transform: translateY(-4px); } } @keyframes pip-blink-global { 0%, 91%, 100% { transform: scaleY(1); } 94% { transform: scaleY(0.08); } }`}</style>
      </head>
      <body
        style={{
          margin: 0,
          background: "#04120d",
          color: "#eaf2ec",
          fontFamily: "Onest, Geist, Arial, sans-serif",
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "2rem 1rem",
          boxSizing: "border-box",
        }}
      >
        <main
          style={{
            maxWidth: "36rem",
            width: "100%",
            textAlign: "center",
            background: "#0a2117",
            border: "1px solid #12301f",
            borderRadius: "24px",
            padding: "2.5rem 1.5rem",
            boxSizing: "border-box",
          }}
        >
          <svg className="pip-bob-global" width="160" height="160" viewBox="0 0 200 200" aria-hidden="true" focusable="false" style={{ display: "block", margin: "0 auto" }}>
            <rect x="112" y="4" width="27" height="62" rx="13.5" fill="#12c98b" transform="rotate(-27 125.5 64)" />
            <rect x="61" y="34" width="78" height="132" rx="39" fill="#a7f04b" />
            <rect x="39" y="122" width="18" height="36" rx="9" fill="#1ff07c" transform="rotate(40 48 140)" />
            <g className="pip-eyes-global">
              <rect x="73.1" y="107.7" width="13.8" height="8.6" rx="4.3" fill="#06130f" />
              <rect x="113.1" y="107.7" width="13.8" height="8.6" rx="4.3" fill="#06130f" />
            </g>
            <ellipse cx="100" cy="131" rx="5.4" ry="6.8" fill="#06130f" />
          </svg>
          <h1 style={{ fontSize: "1.5rem", margin: "1.5rem 0 0" }}>Something went wrong</h1>
          <p role="alert" style={{ color: "#93a89b", fontSize: "0.875rem", lineHeight: 1.6, marginTop: "0.75rem" }}>
            Stored strategies and runs are unchanged. Try again, or go back to the start of the Lab.
          </p>
          <div style={{ marginTop: "1.5rem", display: "flex", gap: "1rem", justifyContent: "center", flexWrap: "wrap" }}>
            <button
              type="button"
              onClick={reset}
              style={{
                minHeight: "2.75rem",
                padding: "0 1rem",
                borderRadius: "0.75rem",
                border: "none",
                background: "#a9ef4a",
                color: "#08150a",
                fontSize: "0.875rem",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              Try again
            </button>
            <Link
              href="/"
              style={{
                display: "inline-flex",
                alignItems: "center",
                minHeight: "2.75rem",
                color: "#a9ef4a",
                fontSize: "0.875rem",
                textDecoration: "none",
              }}
            >
              Back to home
            </Link>
          </div>
        </main>
      </body>
    </html>
  );
}

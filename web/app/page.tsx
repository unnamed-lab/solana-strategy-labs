export default function Page() {
  return (
    <main style={{ padding: "48px", maxWidth: "640px" }}>
      <p
        style={{
          display: "inline-block",
          border: "1px solid var(--border)",
          borderRadius: "999px",
          padding: "4px 12px",
          fontSize: "12px",
          letterSpacing: "0.08em",
          color: "var(--muted)",
        }}
      >
        SIMULATION
      </p>
      <h1 style={{ fontSize: "32px", lineHeight: 1.2, marginTop: "24px" }}>
        Strategy Lab
      </h1>
      <p style={{ color: "var(--muted)", lineHeight: 1.6 }}>
        The shell lands in the next slice. This build exists so the contract, the
        fixtures and the API client are checked by the same pipeline that will
        check the screens. No order is ever placed.
      </p>
    </main>
  );
}

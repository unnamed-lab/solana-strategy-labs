import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Unmatched URLs render app/global-not-found.tsx without the root layout,
  // so a mistyped address does not frame the app sidebar around the 404.
  experimental: { globalNotFound: true },
  reactStrictMode: true,
  poweredByHeader: false,
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  // The repo root holds another lockfile, so pin the workspace to this app.
  turbopack: { root: process.cwd() },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};

export default nextConfig;

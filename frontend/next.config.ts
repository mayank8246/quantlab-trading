import type { NextConfig } from "next";

const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:8001";

const nextConfig: NextConfig = {
  // Same-origin API: the browser only talks to Next; Next forwards /api/* to FastAPI (cookies stay first-party).
  async rewrites() {
    return [
      { source: "/api/v1/:path*", destination: `${BACKEND}/api/v1/:path*` },
      { source: "/api/docs", destination: `${BACKEND}/api/docs` },
      { source: "/api/openapi.json", destination: `${BACKEND}/api/openapi.json` },
    ];
  },
  turbopack: {
    rules: { "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" } },
  },
};

export default nextConfig;

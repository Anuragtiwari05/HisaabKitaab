// next.config.ts
// Job of this file: tell Next.js to build a STATIC website (plain HTML, CSS
// and JS files in the "out" folder). The FastAPI backend serves that folder,
// so the website and the API run together as one service.

import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // "export" makes `next build` write the finished site into frontend/out
  output: "export",
  // /khata becomes /khata/index.html, which a simple file server can serve
  trailingSlash: true,
  // The image optimizer needs a server, and we do not use next/image anyway
  images: { unoptimized: true },
  // Tailwind CSS is processed by this loader (set up by create-next-app)
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;

import type { NextConfig } from "next";

const isStaticExport = process.env.STATIC_EXPORT === "true";
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";

const nextConfig: NextConfig = isStaticExport
  ? {
      reactStrictMode: true,
      poweredByHeader: false,
      output: "export",
      trailingSlash: true,
      ...(basePath ? { basePath, assetPrefix: basePath } : {}),
      images: { unoptimized: true },
    }
  : {
      output: "standalone",
      reactStrictMode: true,
      poweredByHeader: false,
    };

export default nextConfig;

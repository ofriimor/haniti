/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  async headers() {
    return [{
      source: "/(.*)",
      headers: [
        { key: "X-Frame-Options", value: "DENY" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "no-referrer" },
        { key: "Content-Security-Policy", value: [
          "default-src 'self'",
          "style-src 'self' 'unsafe-inline'",
          // 'wasm-unsafe-eval' is required to run the on-device OCR engine (WebAssembly).
          "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'",
          "worker-src 'self' blob:",
          "img-src 'self' blob: data:",
          "connect-src 'self'",
          "frame-src https://www.openstreetmap.org",
        ].join("; ") },
        { key: "Permissions-Policy", value: "geolocation=(self), camera=(self), accelerometer=(self), gyroscope=(self), magnetometer=(self)" },
      ],
    }];
  },
};
export default nextConfig;

import "@fontsource-variable/assistant";
import "./globals.css";
import "./app.css";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "חניתי",
  description: "איפה חניתי? כאן. שומרים את מקום החניה בלחיצה אחת וקוראים את שלט הקומה מתמונה.",
  manifest: "/manifest.webmanifest",
  appleWebApp: { capable: true, title: "חניתי", statusBarStyle: "default" },
  icons: { icon: "/icons/icon-192.png", apple: "/icons/apple-touch-icon.png" },
};

export const viewport: Viewport = {
  width: "device-width", initialScale: 1, viewportFit: "cover",
  themeColor: [{ media: "(prefers-color-scheme: light)", color: "#EBD3A2" }, { media: "(prefers-color-scheme: dark)", color: "#111314" }],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="he" dir="rtl">
      <body>{children}</body>
    </html>
  );
}

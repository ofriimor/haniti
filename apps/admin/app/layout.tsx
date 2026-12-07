import "./globals.css";
import type { ReactNode } from "react";

export const metadata = { title: "ParkTrace Admin", robots: { index: false, follow: false } };

// Language/direction are applied per page (dir="rtl" Hebrew default, ?lang=en for LTR English).
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="he" dir="rtl">
      <body>{children}</body>
    </html>
  );
}

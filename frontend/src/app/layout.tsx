import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Ops Control Center — Панель управления AI-агентами",
  description:
    "Квалификация и маршрутизация входящих обращений: FastAPI, FastMCP, n8n, guardrails и eval-харнес.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru" className="dark">
      <body className="min-h-screen font-sans">{children}</body>
    </html>
  );
}

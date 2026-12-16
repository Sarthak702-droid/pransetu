import type { Metadata } from "next";
import "./globals.css";
import { AccessGate } from "@/components/AccessGate";
import { PortalNav } from "@/components/PortalNav";

export const metadata: Metadata = {
  title: "PranaSetu (प्राणसेतु) — Odisha Golden-Hour Orchestration Grid",
  description:
    "Odisha's machine-first, zero-dependency Golden-Hour emergency orchestration grid.",
  manifest: "/manifest.json",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#0B1221] text-slate-100 antialiased">
        <PortalNav />
        <AccessGate>{children}</AccessGate>
      </body>
    </html>
  );
}
